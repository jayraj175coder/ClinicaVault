"""Executable synthetic demonstrations. Expected and observed values are explicit."""
import tempfile
from pathlib import Path
import csv
import duckdb
from .core import InvalidRow, calendar, pseudonym, safe_count
from .pipeline import ingest
from .research import run_query


def fixture(folder, count=12):
    rows = {
        'patients': [['Id', 'BIRTHDATE'], *[[f'synthetic-{i}', '1980-01-01'] for i in range(count)]],
        'conditions': [['PATIENT', 'START', 'STOP', 'CODE'], *[[f'synthetic-{i}', '2021-01-01', '', '44054006'] for i in range(count)]],
        'medications': [['PATIENT', 'START', 'STOP', 'CODE', 'DESCRIPTION'], *[[f'synthetic-{i}', '2020-01-01T23:00:00-05:00', '', '860975', '24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet'] for i in range(count)]],
        'observations': [['PATIENT', 'DATE', 'CODE', 'VALUE', 'UNITS', 'TYPE'], *[[f'synthetic-{i}', '2020-01-02T00:00:00+05:30', '4548-4', '6.0', '%', 'numeric'] for i in range(count)]],
    }
    folder.mkdir(parents=True, exist_ok=True)
    for table, content in rows.items():
        with (folder / (table + '.csv')).open('w', newline='', encoding='utf-8') as f:
            csv.writer(f).writerows(content)


def run_lab():
    results = []
    def record(name, input_value, expected, observed):
        results.append({'name': name, 'input': input_value, 'expected': expected, 'observed': observed, 'passed': expected == observed})
    try:
        calendar('2024-02-30')
        observed = 'accepted'
    except InvalidRow as e:
        observed = str(e)
    record('Impossible clinical date', '2024-02-30 (synthetic)', 'invalid_date', observed)
    record('Written calendar date', '2020-01-01T23:00:00-05:00', '2020-01-01', calendar('2020-01-01T23:00:00-05:00'))
    for n in [0, 1, 9, 10]:
        record(f'Suppression boundary: {n}', f'{n} synthetic patients', n < 10, safe_count(n)['suppressed'])
    record('Stable keyed pseudonym', 'synthetic token, repeated under same key', True, pseudonym('synthetic', b'a' * 32) == pseudonym('synthetic', b'a' * 32))
    record('Key separation', 'same synthetic token, distinct keys', True, pseudonym('synthetic', b'a' * 32) != pseudonym('synthetic', b'b' * 32))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        fixture(root / 'source')
        with (root / 'source' / 'observations.csv').open('a', newline='', encoding='utf-8') as f:
            csv.writer(f).writerows([
                ['not-a-patient', '2020-01-02', '4548-4', '6', '%', 'numeric'],
                ['synthetic-0', '2020-01-02', '4548-4', '6', 'mmol/mol', 'numeric'],
                ['synthetic-0', '2024-02-30', '4548-4', '6', '%', 'numeric'],
                ['synthetic-0', '2020-01-02T00:00:00+05:30', '4548-4', '6.0', '%', 'numeric'],
            ])
        report = ingest(root / 'source', root / 'state')
        reasons = report['tables']['observations']['reasons']
        for name, reason in [('Unknown patient reference', 'unknown_patient'), ('Incompatible HbA1c unit', 'incompatible_unit'), ('Invalid date quarantined', 'invalid_date'), ('Duplicate removed', 'normalized_duplicate')]:
            record(name, 'synthetic fixture only: ' + reason, 1, reasons.get(reason, 0))
        db = duckdb.connect(str(root / 'state' / 'clinical.duckdb'), read_only=True)
        record('Independent official query', '12 synthetic adults; next-day HbA1c 6%; later diabetes diagnosis', 12, run_query(db, {})['raw_count'])
        db.close()
        record('All input rows accounted', '12 valid + 4 injected observation rows', 16, sum(report['tables']['observations'][k] for k in ['accepted', 'rejected', 'duplicates']))
    from .disclosure import approve_release
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / 'guard.sqlite'
        people = {str(i) for i in range(24)}
        first = {str(i) for i in range(12)}
        record('First safe cohort release', '12 of 24 synthetic people', True, approve_release(ledger, 'fixture', people, first))
        record('Overlapping singleton blocked', '11 of the prior 12 synthetic people', False, approve_release(ledger, 'fixture', people, first - {'0'}))
        record('Complement singleton blocked', '23 of 24 synthetic people', False, approve_release(ledger, 'fixture', people, people - {'0'}))
        record('Identical release allowed', 'repeat same 12 synthetic people', True, approve_release(ledger, 'fixture', people, first))
        record('Cross-version singleton blocked', 'same cohort minus one after reimport', False, approve_release(ledger, 'fixture-v2', people, first - {'0'}))
        record('Cross-version stable release', 'same cohort after reimport', True, approve_release(ledger, 'fixture-v2', people, first))
    return {'cases': results, 'passed': sum(r['passed'] for r in results), 'total': len(results),
            'differencing': {'example': 'Synthetic example: two released counts of 12 and 11 reveal a one-person difference.',
                            'implemented': 'Minimum 10; persistent membership partition checks; allowlisted aggregate criteria.',
                            'remaining': 'Key or ledger loss, denial signals, external information and timing remain risks.',
                            'proposed': 'Authentication, audit review, overlap-aware query budgets, approved cohort releases and calibrated differential privacy.'}}
