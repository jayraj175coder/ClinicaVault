"""Folder ingestion with atomic staging, verified publication gates and accounting."""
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
    InvalidRow,
    REQUIRED,
    RULE_VERSION,
    UNIT_CONVERSIONS,
    VOCABULARY,
    calendar,
    convert_unit,
    finite_number,
    patient_shift_days,
    pseudonym,
    shift_iso_date,
)

DDL = {
    'patients': 'subject VARCHAR PRIMARY KEY, birth DATE',
    'conditions': 'subject VARCHAR, start_date DATE, stop_date DATE, code VARCHAR',
    'medications': 'subject VARCHAR, start_date DATE, stop_date DATE, code VARCHAR, generic VARCHAR',
    'observations': 'subject VARCHAR, event_date DATE, code VARCHAR, numeric_value DECIMAL(38,20), unit VARCHAR, kind VARCHAR, value_digest VARCHAR',
}


def _header_index(header, required):
    if not header:
        raise ValueError('Missing CSV header row')
    idx = {col: i for i, col in enumerate(header)}
    missing = set(required) - set(idx.keys())
    if missing:
        raise ValueError(f'Missing required columns: {", ".join(sorted(missing))}')
    return idx


def ingest(folder, state_dir, progress=lambda event: None, *, shift_dates=False, dry_run=False):
    start = time.perf_counter()
    folder, state = Path(folder), Path(state_dir)
    state.mkdir(parents=True, exist_ok=True)
    header_maps = {}
    for table, columns in REQUIRED.items():
        path = folder / f'{table}.csv'
        if not path.is_file():
            raise ValueError(f'Missing required file: {table}.csv')
        with path.open(encoding='utf-8-sig', newline='') as f:
            header = next(csv.reader(f), None)
        missing = set(columns) - set(header or [])
        if missing:
            raise ValueError(f'{table}: missing required columns: {", ".join(sorted(missing))}')
        header_maps[table] = (_header_index(header, columns), len(header))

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
        'unit_conversions': 0,
        'unit_conversion_rules': [
            {'code': c, 'from': src, 'to': dst, 'factor': str(f), 'basis': basis}
            for (c, src, dst), (f, basis) in sorted(UNIT_CONVERSIONS.items())
        ],
        'gates': [],
        'reference_count': None,
    }
    subjects, births, shifts = {}, {}, {}
    candidates = defaultdict(set)
    p_idx, p_len = header_maps['patients']
    p_id_col, p_birth_col = p_idx['Id'], p_idx['BIRTHDATE']
    with (folder / 'patients.csv').open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f)
        next(reader, None)
        for row in reader:
            if len(row) != p_len:
                continue
            pid, bval = row[p_id_col].strip(), row[p_birth_col].strip()
            if pid and bval:
                try:
                    candidates[pid].add(calendar(bval))
                except InvalidRow:
                    pass
    conflicts = {p for p, dates in candidates.items() if len(dates) > 1}

    # Preflight establishes one canonical observed unit per code. Explicit HbA1c override.
    progress({'stage': 'Inspecting units', 'processed': 0})
    unit_inventory = defaultdict(Counter)
    o_idx, o_len = header_maps['observations']
    o_pat_col, o_code_col, o_unit_col = o_idx['PATIENT'], o_idx['CODE'], o_idx['UNITS']
    with (folder / 'observations.csv').open(encoding='utf-8-sig', newline='') as f:
        reader = csv.reader(f)
        next(reader, None)
        for row in reader:
            if len(row) != o_len:
                continue
            code = row[o_code_col].strip()
            pid = row[o_pat_col].strip()
            if code and pid in candidates and pid not in conflicts:
                unit = row[o_unit_col].strip()
                if unit in VOCABULARY['observations'].get(code, []):
                    unit_inventory[code][unit] += 1
    canonical = {code: sorted(counts, key=lambda u: (-counts[u], u))[0] for code, counts in unit_inventory.items()}
    canonical['4548-4'] = '%'
    report['units'] = canonical

    fingerprint = hashlib.sha256()
    for table in REQUIRED:
        with (folder / f'{table}.csv').open('rb') as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b''):
                fingerprint.update(chunk)
    report['dataset_version'] = fingerprint.hexdigest()[:16]

    # Layer 1 independent raw-CSV reference with exact member sets & first dates.
    from .reference import official_reference_members
    ref_start = time.perf_counter()
    expected = official_reference_members(folder, key=key, shift_dates=shift_dates)
    layer1_raw_ms = round((time.perf_counter() - ref_start) * 1000, 3)

    total_conversions = 0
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
                idx, expected_len = header_maps[table]
                normalized = tmp / f'{table}.csv'
                with normalized.open('w', newline='', encoding='utf-8') as out:
                    writer = csv.writer(out)
                    with (folder / f'{table}.csv').open(encoding='utf-8-sig', newline='') as f:
                        reader = csv.reader(f)
                        next(reader, None)
                        for line, row in enumerate(reader, 2):
                            counts['input'] += 1
                            try:
                                if len(row) != expected_len:
                                    raise InvalidRow('malformed_csv')
                                if table == 'patients':
                                    identity = row[idx['Id']].strip()
                                    if not identity:
                                        raise InvalidRow('missing_patient_reference')
                                    if identity in conflicts:
                                        raise InvalidRow('conflicting_patient_birth')
                                    birth = calendar(row[idx['BIRTHDATE']])
                                    if identity in births and births[identity] != birth:
                                        raise InvalidRow('conflicting_patient_birth')
                                    subject = pseudonym(identity, key)
                                    shift = patient_shift_days(identity, key, min_year=int(birth[:4]), max_year=2030) if shift_dates else 0
                                    values = (subject, shift_iso_date(birth, shift))
                                else:
                                    identity = row[idx['PATIENT']].strip()
                                    if not identity:
                                        raise InvalidRow('missing_patient_reference')
                                    if identity not in subjects:
                                        raise InvalidRow('unknown_patient')
                                    subject = subjects[identity]
                                    shift = shifts.get(identity, 0)
                                    code = row[idx['CODE']].strip()
                                    if not code:
                                        raise InvalidRow('missing_code')
                                    if code not in VOCABULARY[table]:
                                        raise InvalidRow('unknown_clinical_code')
                                    event = calendar(row[idx['DATE' if table == 'observations' else 'START']])
                                    if event < births[identity]:
                                        raise InvalidRow('event_before_birth')
                                    shifted_event = shift_iso_date(event, shift)
                                    if table in ('conditions', 'medications'):
                                        stop_raw = row[idx['STOP']].strip() if 'STOP' in idx else ''
                                        stop = calendar(stop_raw, optional=True)
                                        if stop and stop < event:
                                            raise InvalidRow('stop_before_start')
                                        values = (subject, shifted_event, shift_iso_date(stop, shift), code)
                                        if table == 'medications':
                                            generic = 'metformin hydrochloride' if code == '860975' else VOCABULARY['medications'][code][0]
                                            mappings[(code, generic)] = generic
                                            values += (generic,)
                                    else:
                                        unit = row[idx['UNITS']].strip()
                                        kind = row[idx['TYPE']].strip().lower()
                                        raw_val = row[idx['VALUE']].strip()
                                        if kind not in ('numeric', 'text'):
                                            raise InvalidRow('unsupported_observation_type')
                                        if unit not in VOCABULARY['observations'][code]:
                                            raise InvalidRow('incompatible_unit')
                                        if kind == 'numeric' and unit in ('', 'null'):
                                            raise InvalidRow('missing_numeric_unit')
                                        if not raw_val:
                                            raise InvalidRow('missing_observation_value')
                                        number = finite_number(raw_val) if kind == 'numeric' else None
                                        canon_unit = canonical.get(code)
                                        if unit != canon_unit:
                                            if kind == 'numeric' and code != '4548-4':
                                                number, unit, converted = convert_unit(code, number, unit, canon_unit)
                                                if converted:
                                                    total_conversions += 1
                                            else:
                                                raise InvalidRow('incompatible_unit')
                                        # Text payloads are intentionally not published (could contain identifiers).
                                        value_key = str(number) if kind == 'numeric' else raw_val
                                        values = (subject, shifted_event, code, number, unit, kind, pseudonym(value_key, key))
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
                    report['mapping'] = [
                        {
                            'code': code,
                            'generic': name,
                            'provenance': 'explicit description parser v1; not terminology-service validated',
                        }
                        for (code, _), name in sorted(mappings.items())
                    ]
                report['stages'].append({'name': table, 'elapsed_seconds': round(time.perf_counter() - start, 3), **dict(counts)})

            report['unit_conversions'] = total_conversions

            # Referential integrity gate (zero orphans inside staged DuckDB).
            orphans = 0
            for child in ('conditions', 'medications', 'observations'):
                orphans += db.execute(
                    f'SELECT count(*) FROM {child} c WHERE NOT EXISTS (SELECT 1 FROM patients p WHERE p.subject = c.subject)'
                ).fetchone()[0]
            if orphans:
                raise ValueError('Referential integrity check failed inside staging store')

            # Layer 1 membership & first-date verification (exact sets, private).
            from .research import run_query
            v_start = time.perf_counter()
            actual = run_query(db, {}, return_members=True)
            layer1_sql_ms = round((time.perf_counter() - v_start) * 1000, 3)
            members_match = actual['members'] == expected['members']
            first_dates_match = actual['first_dates'] == expected['first_dates']
            report['reference_matches'] = bool(members_match and first_dates_match)
            report['layer1_verification'] = {
                'exact_membership_match': bool(members_match),
                'first_metformin_date_match': bool(first_dates_match),
                'raw_csv_ms': layer1_raw_ms,
                'sql_check_ms': layer1_sql_ms,
            }
            if not report['reference_matches']:
                with (state / 'failed-rejections.json').open('w', encoding='utf-8') as ledger:
                    json.dump(db.execute('SELECT * FROM rejections').fetchall(), ledger)
                raise ValueError('Independent membership reference disagrees; publication refused')

            report['gates'] = [
                {'id': 'schema_validation', 'label': 'Schema & required columns', 'status': 'passed'},
                {'id': 'row_accounting', 'label': 'Balanced row accounting', 'status': 'passed'},
                {'id': 'referential_integrity', 'label': 'Zero orphan references', 'status': 'passed'},
                {'id': 'privacy_key_check', 'label': 'HMAC key ≥ 32 bytes & minimization', 'status': 'passed'},
                {'id': 'layer1_membership_verification', 'label': 'Layer 1 raw-CSV membership & first-date match', 'status': 'passed'},
                {'id': 'atomic_promotion', 'label': 'Atomic promotion to clinical.duckdb', 'status': 'skipped_dry_run' if dry_run else 'passed'},
            ]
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
