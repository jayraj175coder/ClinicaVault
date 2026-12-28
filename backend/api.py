"""Local-only API. Bind to 127.0.0.1; do not expose to a network."""
import json
import threading
import time
from pathlib import Path
from typing import Literal
from decimal import Decimal
from pydantic import field_validator
import duckdb
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from .core import REQUIRED, MIN_COHORT, RULE_VERSION, safe_count, VOCABULARY
from .pipeline import ingest
from .research import run_query
from .lab import run_lab
from .disclosure import approve_release
from .sandbox import ScenarioId, run_sandbox_step

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / 'data' / 'state'
DEFAULT_FOLDER = ROOT / 'data' / 'source' / 'coherent-clinical-data-csv'
app = FastAPI(title='ClinicaVault', docs_url='/api/docs', redoc_url=None)
job = {'running': False, 'stage': 'Ready to import', 'processed': 0, 'error': None}
lock = threading.Lock()


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # FastAPI's default validation response echoes rejected input, which may be identifying.
    return JSONResponse(status_code=422, content={'detail': 'Invalid request fields. Use the documented schema and allowed clinical criteria.'})


def connect():
    if not (STATE / 'clinical.duckdb').exists():
        raise HTTPException(409, 'Import a dataset first.')
    return duckdb.connect(str(STATE / 'clinical.duckdb'), read_only=True)


def metadata():
    with connect() as db:
        return json.loads(db.execute('SELECT document FROM metadata').fetchone()[0])


def safe_report(report):
    # Accounting is about rows, not distinct patients; small cell counts still withheld.
    result = {k: report[k] for k in ['rule_version', 'dataset_version', 'elapsed_seconds', 'reference_matches', 'published']}
    result['date_shifted'] = bool(report.get('date_shifted', False))
    result['dry_run'] = bool(report.get('dry_run', False))
    result['tables'] = {name: {**{k: safe_count(v) for k, v in table.items() if k != 'reasons'},
                               'reasons': {reason: safe_count(n) for reason, n in table['reasons'].items()}} for name, table in report['tables'].items()}
    for name, table in report['tables'].items():
        cells = result['tables'][name]
        if any(0 < table[k] < MIN_COHORT for k in ('accepted', 'rejected', 'duplicates')):
            cells['input'] = safe_count(0)
            cells['accepted'] = safe_count(0)
        if any(0 < n < MIN_COHORT for n in table['reasons'].values()):
            cells['rejected'] = safe_count(0)
    result['mapping_count'] = safe_count(len(report['mapping']))['count']
    result['stages'] = [{k: v for k, v in stage.items() if k in ('name', 'elapsed_seconds')} for stage in report['stages']]
    return result


class ImportRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    folder: str = Field(default='', max_length=1024)
    dry_run: bool = False
    shift_dates: bool = False


class Query(BaseModel):
    model_config = ConfigDict(extra='forbid')
    mode: Literal['official', 'diagnosis', 'drug', 'lab'] = 'official'
    diagnosis: str = Field(default='44054006', pattern=r'^\d{1,18}$')
    drug: str = Field(default='metformin', pattern=r'^[a-z][a-z -]{0,70}$')
    lab: Literal['4548-4'] = '4548-4'
    threshold: Decimal = Field(default=Decimal("5.7"), ge=0, le=30, allow_inf_nan=False, max_digits=22, decimal_places=20)
    min_age: int = Field(default=18, ge=0, le=120)


@app.get('/api/status')
def status():
    with lock:
        snapshot = dict(job)
    snapshot['processed'] = (snapshot['processed'] // 50000) * 50000
    snapshot['available'] = (STATE / 'clinical.duckdb').exists()
    if snapshot['available'] and snapshot['stage'] == 'Ready to import':
        snapshot['stage'] = 'Published dataset available'
    snapshot['minimum_cohort'] = MIN_COHORT
    snapshot['rule_version'] = RULE_VERSION
    return snapshot


@app.get('/api/dataset')
def dataset():
    return safe_report(metadata())


@app.get('/api/schemas')
def schemas():
    return {'tables': [{'name': k, 'required': v, 'relationship': 'PATIENT → patients.Id' if k != 'patients' else 'Parent table'} for k, v in REQUIRED.items()],
            'preview': 'Schema names only. Source patient values are never previewed.'}


@app.get('/api/rules')
def rules():
    """Read-only non-identifying normalization rule and ontology registry."""
    published_units = {}
    published_mapping = []
    if (STATE / 'clinical.duckdb').exists():
        report = metadata()
        published_units = report.get('units', {})
        published_mapping = report.get('mapping', [])
    units = [
        {
            'code': code,
            'canonical_unit': published_units.get(code, allowed[0] if allowed else ''),
            'allowed_units': allowed,
            'override': code == '4548-4',
        }
        for code, allowed in sorted(VOCABULARY['observations'].items())
    ]
    meds = published_mapping or [
        {
            'code': code,
            'generic': 'metformin hydrochloride' if code == '860975' else labels[0],
            'provenance': 'explicit description parser v1; not terminology-service validated',
        }
        for code, labels in sorted(VOCABULARY['medications'].items())
    ]
    conditions = sorted(VOCABULARY['conditions'])
    return {
        'rule_version': RULE_VERSION,
        'units': units,
        'medications': meds,
        'conditions': conditions,
        'counts': {
            'observations': len(units),
            'medications': len(meds),
            'conditions': len(conditions),
        },
        'note': 'Pure non-identifying rule ontology. Zero patient counts or values.',
    }


@app.post('/api/import', status_code=202)
def import_folder(request: ImportRequest):
    folder = Path(request.folder) if request.folder else DEFAULT_FOLDER
    with lock:
        if job['running']:
            raise HTTPException(409, 'An import is already running.')
        job.update(running=True, stage='Dry-run preflight' if request.dry_run else 'Validating folder', processed=0, error=None, dry_run_result=None)
    def progress(event):
        with lock:
            job.update(event)
    def work():
        try:
            report = ingest(folder, STATE, progress, shift_dates=request.shift_dates, dry_run=request.dry_run)
            if request.dry_run:
                progress({'dry_run_result': safe_report(report)})
        except Exception:
            # No source values, paths or exception payloads leave the trust boundary.
            progress({'stage': 'Import failed', 'error': 'Import failed validation or verification. Confirm all four required files, headers, dates and units. The previous publication is preserved.'})
        finally:
            with lock:
                job['running'] = False
    threading.Thread(target=work, daemon=True).start()
    return {'accepted': True, 'dry_run': request.dry_run, 'shift_dates': request.shift_dates}


@app.post('/api/research')
def research(query: Query):
    allowed_drugs = {ingredient for labels in VOCABULARY['medications'].values() for label in labels for ingredient in label.split(' + ')} | {'metformin'}
    if query.drug not in allowed_drugs:
        raise HTTPException(422, 'Choose a recognized generic medication.')
    if query.diagnosis not in VOCABULARY['conditions']:
        raise HTTPException(422, 'Choose a recognized diagnosis code.')
    with connect() as db:
        if query.mode == 'official':
            result = run_query(db, query.model_dump(mode='json'))
            result.pop('raw_count')
        else:
            start = time.perf_counter()
            if query.mode == 'diagnosis':
                sql, params = 'SELECT count(DISTINCT subject) FROM conditions WHERE code=?', [query.diagnosis]
            elif query.mode == 'drug':
                sql, params = "SELECT count(DISTINCT subject) FROM medications WHERE regexp_matches(generic, '(^| \\+ )' || ? || '( |$)')", [query.drug]
            else:
                sql, params = "SELECT count(DISTINCT subject) FROM observations WHERE code=? AND numeric_value>CAST(? AS DECIMAL(38,20)) AND unit='%'", [query.lab, str(query.threshold)]
            result = {**safe_count(db.execute(sql, params).fetchone()[0]), 'elapsed_ms': round((time.perf_counter() - start) * 1000, 3), 'definition': query.model_dump(mode='json'), 'sql': sql, 'parameters': params}
        report = json.loads(db.execute('SELECT document FROM metadata').fetchone()[0])
        if not result['suppressed']:
            sql_members = result['sql'].replace('count(DISTINCT c.subject)', 'DISTINCT c.subject').replace('count(DISTINCT subject)', 'DISTINCT subject')
            cohort = {row[0] for row in db.execute(sql_members, result['parameters']).fetchall()}
            population = {row[0] for row in db.execute('SELECT subject FROM patients').fetchall()}
            version = report['dataset_version'] + ':' + report['rule_version']
            if not approve_release(STATE / 'disclosure.sqlite', version, population, cohort):
                result.update(safe_count(0))
                result['withheld_reason'] = 'privacy_policy'
    if result['suppressed']:
        result['withheld_reason'] = 'privacy_policy'
    return {**result, 'dataset_version': report['dataset_version'], 'rule_version': report['rule_version'],
            'evidence': 'Computed from published normalized tables. No patient-level or intermediate cohort counts returned.',
            'software_version': app.version,
            'privacy_policy': {'minimum_cohort': MIN_COHORT, 'aggregate_only': True, 'identifier_fields': 'discarded or keyed pseudonyms', 'overlap_risk': 'Persistent cohort partition guard spans reimports under the stable key and refuses releases creating a nonempty group below ten.'},
            'limitations': ['Local prototype without authentication', 'Conservative drug and unit normalization', 'Guard requires preserved local ledger and subject key; denial, timing and external linkage risks remain; no differential privacy', 'Independent raw-source comparison applies to the official preset'],
            'reference_matches': report['reference_matches'] if query.mode == 'official' and query == Query() else None}


class SandboxRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    history: list[ScenarioId] = Field(default_factory=list, max_length=20)
    action: ScenarioId


@app.post('/api/tests')
def tests():
    return run_lab()


@app.post('/api/guard-sandbox')
def guard_sandbox(request: SandboxRequest):
    return run_sandbox_step(request.history, request.action)


if (ROOT / 'frontend' / 'dist').exists():
    app.mount('/assets', StaticFiles(directory=ROOT / 'frontend' / 'dist' / 'assets'), name='assets')
    @app.get('/')
    def index():
        return FileResponse(ROOT / 'frontend' / 'dist' / 'index.html')
