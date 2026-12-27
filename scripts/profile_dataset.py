"""Profile the supplied archive without writing patient rows or identifiers.

Usage: python scripts/profile_dataset.py --archive PATH --output docs/dataset-profile.json
Uses standard-library modules only. No archive extraction is necessary.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import time
import zipfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path


def date_kind(value):
    if not value:
        return "blank"
    try:
        if len(value) == 10:
            date.fromisoformat(value)
            return "ISO date"
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return "ISO timestamp"
    except ValueError:
        return "invalid"


def profile(archive):
    started = time.perf_counter()
    result = {"source": Path(archive).name, "tables": {}, "policy": "No patient rows or identifiers emitted; duplicate counts use SHA-256 row fingerprints."}
    with zipfile.ZipFile(archive) as z:
        members = {Path(n).name: n for n in z.namelist() if n.endswith('.csv')}
        patients = set()
        for name in ['patients.csv', 'conditions.csv', 'medications.csv', 'observations.csv']:
            seen = set()
            blanks, formats, units, codes = Counter(), {}, Counter(), Counter()
            metformin = Counter()
            metformin_codes = Counter()
            lab_units = {}
            row_count = duplicates = unknown = malformed = 0
            hba1c_values = Counter()
            minimums, maximums = {}, {}
            with z.open(members[name]) as raw:
                reader = csv.DictReader(io.TextIOWrapper(raw, encoding='utf-8-sig', newline=''))
                headers = reader.fieldnames
                for row in reader:
                    row_count += 1
                    if None in row or any(v is None for v in row.values()):
                        malformed += 1
                        continue
                    fingerprint = hashlib.sha256(json.dumps(list(row.values()), ensure_ascii=False, separators=(',', ':')).encode()).digest()
                    duplicates += fingerprint in seen
                    seen.add(fingerprint)
                    if name == 'patients.csv':
                        patients.add(row['Id'])
                    elif row['PATIENT'] not in patients:
                        unknown += 1
                    for key, value in row.items():
                        if not value.strip():
                            blanks[key] += 1
                        if key in ['BIRTHDATE', 'DEATHDATE', 'START', 'STOP', 'DATE']:
                            formats.setdefault(key, Counter())[date_kind(value)] += 1
                            if value:
                                minimums[key] = min(minimums.get(key, value[:10]), value[:10])
                                maximums[key] = max(maximums.get(key, value[:10]), value[:10])
                    code = row.get('CODE', '')
                    if code:
                        codes[(code, row.get('DESCRIPTION', ''))] += 1
                    if 'UNITS' in row:
                        units[row['UNITS']] += 1
                        lab_units.setdefault(code, Counter())[row['UNITS']] += 1
                    if name == 'medications.csv' and re.search(r'\bmetformin\b', row['DESCRIPTION'], re.I):
                        metformin[row['DESCRIPTION']] += 1
                        metformin_codes[code] += 1
                    if name == 'observations.csv' and code == '4548-4':
                        hba1c_values['rows'] += 1
                        hba1c_values['unit:' + row['UNITS']] += 1
                        try:
                            value = float(row['VALUE'])
                            hba1c_values['numeric'] += 1
                            hba1c_values['above_5.7'] += value > 5.7
                        except ValueError:
                            hba1c_values['nonnumeric'] += 1
            table = {"headers": headers, "rows": row_count, "exact_duplicate_rows": duplicates,
                     "unique_rows": len(seen), "malformed_rows": malformed, "unknown_patient_rows": unknown,
                     "blank_fields": dict(blanks), "date_formats": formats,
                     "distinct_code_description_pairs": len(codes),
                     "common_codes": [{"code": k[0], "description": k[1], "rows": v} for k, v in codes.most_common(15)]}
            if metformin:
                table['metformin_descriptions'] = dict(metformin)
                table['metformin_codes'] = dict(metformin_codes)
            if name == 'conditions.csv':
                table['official_diabetes_code'] = [{"code": k[0], "description": k[1], "rows": v} for k, v in codes.items() if k[0] == '44054006']
            if units:
                table['units'] = dict(units)
                table['codes_with_multiple_units'] = {k: dict(v) for k, v in lab_units.items() if len(v) > 1}
                table['hba1c_profile'] = dict(hba1c_values)
            result['tables'][name] = table
            print(f'{name}: {row_count:,} rows; {duplicates:,} exact duplicates; {unknown:,} unknown references', flush=True)
    result['elapsed_seconds'] = round(time.perf_counter() - started, 3)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(profile(args.archive), indent=2), encoding='utf-8')
