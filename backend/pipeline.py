"""Folder ingestion with atomic publication and per-row rejection accounting."""
import csv
import hashlib
import json
import os
import secrets
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

from .core import (
    REQUIRED, RULE_VERSION, InvalidRow, calendar, finite_number,
    generic_name, patient_shift_days, pseudonym, shift_iso_date, VOCABULARY,
)

DDL = {
    'patients': 'subject VARCHAR PRIMARY KEY, birth DATE',
    'conditions': 'subject VARCHAR, start_date DATE, stop_date DATE, code VARCHAR',
    'medications': 'subject VARCHAR, start_date DATE, stop_date DATE, code VARCHAR, generic VARCHAR',
    'observations': 'subject VARCHAR, event_date DATE, code VARCHAR, numeric_value DECIMAL(38,20), unit VARCHAR, kind VARCHAR, value_digest VARCHAR',
}


def ingest(folder, state_dir, progress=lambda event: None, *, shift_dates=False, dry_run=False):
    start = time.perf_counter()
    folder, state = Path(folder), Path(state_dir)
    state.mkdir(parents=True, exist_ok=True)
    for table, columns in REQUIRED.items():
        path = folder / f'{table}.csv'
        if not path.is_file():
            raise ValueError(f'Missing required file: {table}.csv')
        with path.open(encoding='utf-8-sig', newline='') as f:
            headers = csv.DictReader(f).fieldnames or []
        missing = set(columns) - set(headers)
        if missing:
            raise ValueError(f'{table}: missing required columns: {", ".join(sorted(missing))}')
    key_path = state / 'pseudonym.key'
    if not key_path.exists():
        with key_path.open('xb') as f:
            f.write(secrets.token_bytes(32))
    key = key_path.read_bytes()
    if len(key) < 32:
        raise ValueError('Pseudonym key must contain at least 32 bytes')
    report = {
        'rule_version': RULE_VERSION,
        'date_shifted': bool(shift_dates),
        'dry_run': bool(dry_run),
        'tables': {},
        'stages': [],
        'mapping': [],
        'units': {},
        'reference_count': None,
    }
    subjects, births, shifts = {}, {}, {}
    candidates = defaultdict(set)
    with (folder / 'patients.csv').open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            if row.get('Id') and row.get('BIRTHDATE'):
                try:
                    candidates[row['Id'].strip()].add(calendar(row['BIRTHDATE']))
                except InvalidRow:
                    pass
    conflicts = {p for p, dates in candidates.items() if len(dates) > 1}
    # A preflight establishes one canonical observed unit per code. Explicit HbA1c override.
    progress({'stage': 'Inspecting units', 'processed': 0})
    unit_inventory = defaultdict(Counter)
    with (folder / 'observations.csv').open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            if None not in row and row.get('CODE') and row.get('PATIENT','').strip() in candidates and row.get('PATIENT','').strip() not in conflicts:
                unit = (row.get('UNITS') or '').strip()
                if unit in VOCABULARY['observations'].get(row['CODE'].strip(), []):
                    unit_inventory[row['CODE'].strip()][unit] += 1
    canonical = {code: sorted(counts, key=lambda u: (-counts[u], u))[0] for code, counts in unit_inventory.items()}
    canonical['4548-4'] = '%'
    report['units'] = canonical
    fingerprint = hashlib.sha256()
    for table in REQUIRED:
        with (folder / f'{table}.csv').open('rb') as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b''):
                fingerprint.update(chunk)
    report['dataset_version'] = fingerprint.hexdigest()[:16]
    # Reference implementation reads source values independently of the normalized store.
    from .reference import official_reference
    expected = official_reference(folder)
    with tempfile.TemporaryDirectory(dir=state, prefix='ingest-') as tmp:
        tmp = Path(tmp)
        db = duckdb.connect(str(tmp / 'clinical.duckdb'))
        db.execute('CREATE TABLE rejections (source_table VARCHAR, source_line BIGINT, reason VARCHAR)')
        try:
            for table in REQUIRED:
                progress({'stage': f'Normalizing {table}', 'processed': 0})
                counts = Counter(input=0, accepted=0, rejected=0, duplicates=0)
                reasons, seen = Counter(), set()
                mappings = {}
                reject_rows = []
                normalized = tmp / f'{table}.csv'
                with normalized.open('w', newline='', encoding='utf-8') as out:
                    writer = csv.writer(out)
                    with (folder / f'{table}.csv').open(encoding='utf-8-sig', newline='') as f:
                        for line, row in enumerate(csv.DictReader(f), 2):
                            counts['input'] += 1
                            try:
                                if None in row or any(v is None for v in row.values()):
                                    raise InvalidRow('malformed_csv')
                                row = {k: v.strip() for k, v in row.items()}
                                identity = row.get('Id' if table == 'patients' else 'PATIENT')
                                if not identity:
                                    raise InvalidRow('missing_patient_reference')
                                if table == 'patients':
                                    if identity in conflicts:
                                        raise InvalidRow('conflicting_patient_birth')
                                    birth = calendar(row['BIRTHDATE'])
                                    if identity in births and births[identity] != birth:
                                        raise InvalidRow('conflicting_patient_birth')
                                    subject = pseudonym(identity, key)
                                    shift = patient_shift_days(identity, key, min_year=int(birth[:4]), max_year=2030) if shift_dates else 0
                                    values = (subject, shift_iso_date(birth, shift))
                                else:
                                    if identity not in subjects:
                                        raise InvalidRow('unknown_patient')
                                    subject = subjects[identity]
                                    shift = shifts.get(identity, 0)
                                    if not row['CODE']:
                                        raise InvalidRow('missing_code')
                                    if row['CODE'] not in VOCABULARY[table]:
                                        raise InvalidRow('unknown_clinical_code')
                                    event = calendar(row['DATE' if table == 'observations' else 'START'])
                                    if event < births[identity]:
                                        raise InvalidRow('event_before_birth')
                                    shifted_event = shift_iso_date(event, shift)
                                    if table in ('conditions', 'medications'):
                                        stop = calendar(row.get('STOP', ''), optional=True)
                                        if stop and stop < event:
                                            raise InvalidRow('stop_before_start')
                                        values = (subject, shifted_event, shift_iso_date(stop, shift), row['CODE'])
                                        if table == 'medications':
                                            generic = 'metformin hydrochloride' if row['CODE'] == '860975' else VOCABULARY['medications'][row['CODE']][0]
                                            mappings[(row['CODE'], generic)] = generic
                                            values += (generic,)
                                    else:
                                        unit, kind = row['UNITS'], row['TYPE'].lower()
                                        if kind not in ('numeric', 'text'):
                                            raise InvalidRow('unsupported_observation_type')
                                        if unit not in VOCABULARY['observations'][row['CODE']] or unit != canonical.get(row['CODE']):
                                            raise InvalidRow('incompatible_unit')
                                        if kind == 'numeric' and unit in ('', 'null'):
                                            raise InvalidRow('missing_numeric_unit')
                                        if not row['VALUE']:
                                            raise InvalidRow('missing_observation_value')
                                        number = finite_number(row['VALUE']) if kind == 'numeric' else None
                                        # Text payloads are intentionally not published (could contain identifiers).
                                        value_key = str(number) if kind == 'numeric' else row['VALUE']
                                        values = (subject, shifted_event, row['CODE'], number, unit, kind, pseudonym(value_key, key))
                                digest = hashlib.sha256(repr(values).encode()).digest()
                                if digest in seen:
                                    raise InvalidRow('normalized_duplicate')
                                seen.add(digest)
                                if table == 'patients':
                                    subjects[identity], births[identity], shifts[identity] = subject, birth, shift
                                writer.writerow(values)
                                counts['accepted'] += 1
                            except InvalidRow as exc:
                                reason = str(exc)
                                counts['duplicates' if reason == 'normalized_duplicate' else 'rejected'] += 1
                                reasons[reason] += 1
                                reject_rows.append((table, line, reason))
                            if counts['input'] % 50000 == 0:
                                progress({'stage': f'Normalizing {table}', 'processed': counts['input']})
                db.execute(f'CREATE TABLE {table} ({DDL[table]})')
                if counts['accepted']:
                    db.execute(f"COPY {table} FROM ? (FORMAT CSV, HEADER FALSE, NULL '')", [str(normalized)])
                if reject_rows:
                    reject_path = tmp / 'rejected.csv'
                    with reject_path.open('w', newline='', encoding='utf-8') as f:
                        csv.writer(f).writerows(reject_rows)
                    db.execute("COPY rejections FROM ? (FORMAT CSV, HEADER FALSE)", [str(reject_path)])
                assert counts['input'] == counts['accepted'] + counts['rejected'] + counts['duplicates']
                report['tables'][table] = {**dict(counts), 'reasons': dict(reasons)}
                if table == 'medications':
                    report['mapping'] = [{'code': code, 'generic': name, 'provenance': 'explicit description parser v1; not terminology-service validated'} for (code, desc), name in sorted(mappings.items())]
                report['stages'].append({'name': table, 'elapsed_seconds': round(time.perf_counter() - start, 3), **dict(counts)})
            from .research import run_query
            actual = run_query(db, {})['raw_count']
            report['reference_matches'] = actual == expected
            if actual != expected:
                with (state / 'failed-rejections.json').open('w', encoding='utf-8') as ledger:
                    json.dump(db.execute('SELECT * FROM rejections').fetchall(), ledger)
                raise ValueError('Independent reference disagrees; publication refused')
            report['elapsed_seconds'] = round(time.perf_counter() - start, 3)
            report['published'] = not dry_run
            db.execute('CREATE TABLE metadata (document JSON)')
            db.execute('INSERT INTO metadata VALUES (?)', [json.dumps(report)])
        finally:
            db.close()
        if not dry_run:
            # Atomic replacement leaves the previous published database intact on failure.
            os.replace(tmp / 'clinical.duckdb', state / 'clinical.duckdb')
    progress({
        'stage': 'Dry-run verified (not published)' if dry_run else 'Published',
        'processed': sum(t['input'] for t in report['tables'].values()),
    })
    return report
