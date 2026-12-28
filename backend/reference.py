"""Two independent verification layers using pure Python sets, not SQL.

Layer 1: Raw CSV reference calculation vs staged DuckDB before publication
         (checks exact eligible membership sets, first metformin dates, and
         completed age at exposure when a key is supplied).
Layer 2: Independent Python evaluation over accepted DuckDB rows vs SQL for
         all supported query modes (official, diagnosis, drug, lab).

Private membership sets are strictly internal and never returned via APIs.
"""
import csv
import re
import time
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .core import matches_ingredient, patient_shift_days, pseudonym, shift_iso_date


def _parse_day(value):
    value = value.strip()
    if len(value) != 10:
        datetime.fromisoformat(value.replace('Z', '+00:00'))
    return date.fromisoformat(value[:10])


def _completed_age(birth: date, on_date: date) -> int:
    return on_date.year - birth.year - ((on_date.month, on_date.day) < (birth.month, birth.day))


def official_reference_members(folder, key=None, *, shift_dates=False):
    """Independent raw-CSV computation returning exact private sets & first dates."""
    def read(name):
        with (folder / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                if None not in row and all(value is not None for value in row.values()):
                    yield row

    births, shifts, first, diabetes, qualifies = {}, {}, {}, set(), set()
    for r in read('patients'):
        try:
            pid = r['Id'].strip()
            b = _parse_day(r['BIRTHDATE'])
            if pid in births and births[pid] != b:
                births[pid] = None  # conflicting birth sentinel
            else:
                births[pid] = b
        except (ValueError, AttributeError, InvalidOperation):
            pass
    births = {p: b for p, b in births.items() if b is not None}

    if shift_dates and key is not None:
        for pid, b in births.items():
            shifts[pid] = patient_shift_days(pid, key, min_year=b.year, max_year=2030)

    for r in read('conditions'):
        if (r.get('CODE') or '').strip() == '44054006':
            try:
                d, p = _parse_day(r['START']), r['PATIENT'].strip()
                stop = _parse_day(r['STOP']) if r.get('STOP', '').strip() else None
                if p in births and d >= births[p] and (stop is None or stop >= d):
                    diabetes.add(p)
            except (ValueError, AttributeError, InvalidOperation):
                pass

    for r in read('medications'):
        if r.get('CODE', '').strip() == '860975' or re.search(r'\bmetformin\b', r.get('DESCRIPTION') or '', re.I):
            try:
                d, p = _parse_day(r['START']), r['PATIENT'].strip()
                stop = _parse_day(r['STOP']) if r.get('STOP', '').strip() else None
                if p in births and d >= births[p] and (stop is None or stop >= d):
                    first[p] = min(first.get(p, d), d)
            except (ValueError, AttributeError, InvalidOperation):
                pass

    adults = {p for p, d in first.items() if p in births and _completed_age(births[p], d) >= 18}
    for r in read('observations'):
        p = (r.get('PATIENT') or '').strip()
        if (
            (r.get('TYPE') or '').strip().lower() == 'numeric'
            and p in adults
            and p in diabetes
            and (r.get('CODE') or '').strip() == '4548-4'
            and (r.get('UNITS') or '').strip() == '%'
        ):
            try:
                value = Decimal(r['VALUE'])
                if value.is_finite() and value > Decimal('5.7') and _parse_day(r['DATE']) > first[p]:
                    qualifies.add(p)
            except (ValueError, AttributeError, InvalidOperation):
                pass

    if key is None:
        return {'count': len(qualifies), 'members': qualifies, 'first_dates': {p: first[p].isoformat() for p in qualifies}}

    tok_members = {pseudonym(p, key) for p in qualifies}
    tok_first = {
        pseudonym(p, key): shift_iso_date(first[p].isoformat(), shifts.get(p, 0))
        for p in qualifies
    }
    return {'count': len(tok_members), 'members': tok_members, 'first_dates': tok_first}


def official_reference(folder):
    """Backward-compatible count-only wrapper over raw-CSV reference calculation."""
    return official_reference_members(folder)['count']


def verify_query_members(db, mode: str, criteria: dict, sql_members: set[str]) -> tuple[bool, float]:
    """Layer 2: Independent Python set evaluation on accepted DuckDB tables."""
    started = time.perf_counter()
    py_members: set[str] = set()

    if mode == 'diagnosis':
        code = criteria['diagnosis']
        for subj, c in db.execute('SELECT subject, code FROM conditions').fetchall():
            if c == code:
                py_members.add(subj)
    elif mode == 'drug':
        drug = criteria['drug']
        for subj, generic in db.execute('SELECT subject, generic FROM medications').fetchall():
            if matches_ingredient(generic, drug):
                py_members.add(subj)
    elif mode == 'lab':
        lab = criteria['lab']
        threshold = Decimal(str(criteria['threshold']))
        for subj, code, val, unit in db.execute(
            'SELECT subject, code, numeric_value, unit FROM observations WHERE numeric_value IS NOT NULL'
        ).fetchall():
            if code == lab and unit == '%' and Decimal(str(val)) > threshold:
                py_members.add(subj)
    else:
        diagnosis = criteria.get('diagnosis', '44054006')
        drug = criteria.get('drug', 'metformin')
        lab = criteria.get('lab', '4548-4')
        threshold = Decimal(str(criteria.get('threshold', '5.7')))
        min_age = int(criteria.get('min_age', 18))

        births = {s: b for s, b in db.execute('SELECT subject, birth FROM patients').fetchall()}
        first_dates: dict[str, date] = {}
        for subj, start_d, generic in db.execute('SELECT subject, start_date, generic FROM medications').fetchall():
            if matches_ingredient(generic, drug):
                if subj not in first_dates or start_d < first_dates[subj]:
                    first_dates[subj] = start_d

        has_diag = {
            subj for (subj,) in db.execute('SELECT DISTINCT subject FROM conditions WHERE code = ?', [diagnosis]).fetchall()
        }
        eligible = {
            subj
            for subj, fdate in first_dates.items()
            if subj in births and subj in has_diag and _completed_age(births[subj], fdate) >= min_age
        }
        for subj, ev_date, val in db.execute(
            "SELECT subject, event_date, numeric_value FROM observations WHERE code = ? AND unit = '%' AND numeric_value IS NOT NULL",
            [lab],
        ).fetchall():
            if subj in eligible and ev_date > first_dates[subj] and Decimal(str(val)) > threshold:
                py_members.add(subj)

    elapsed = round((time.perf_counter() - started) * 1000, 3)
    return py_members == sql_members, elapsed
