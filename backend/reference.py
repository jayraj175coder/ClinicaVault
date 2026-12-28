"""Independent official query using raw CSV and Python sets, not SQL/helpers.

This intentionally does not reuse pipeline mapping/date/query code. Malformed
source rows are ignored for reference eligibility, while ingestion accounts for them.
"""
import csv
from decimal import Decimal, InvalidOperation
import re
from datetime import date, datetime


def official_reference(folder):
    def read(name):
        with (folder / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                if None not in row and all(value is not None for value in row.values()):
                    yield row

    def day(value):
        value = value.strip()
        if len(value) != 10:
            datetime.fromisoformat(value.replace('Z', '+00:00'))
        return date.fromisoformat(value[:10])

    births, first, diabetes, qualifies = {}, {}, set(), set()
    for r in read('patients'):
        try:
            births[r['Id'].strip()] = day(r['BIRTHDATE'])
        except (ValueError, AttributeError, InvalidOperation):
            pass
    for r in read('conditions'):
        if (r.get('CODE') or '').strip() == '44054006':
            try:
                d, p = day(r['START']), r['PATIENT'].strip()
                stop = day(r['STOP']) if r.get('STOP','').strip() else None
                if p in births and d >= births[p] and (stop is None or stop >= d):
                    diabetes.add(p)
            except (ValueError, AttributeError, InvalidOperation):
                pass
    for r in read('medications'):
        if r.get('CODE','').strip() == '860975' or re.search(r'\bmetformin\b', r.get('DESCRIPTION') or '', re.I):
            try:
                d, p = day(r['START']), r['PATIENT'].strip()
                stop = day(r['STOP']) if r.get('STOP','').strip() else None
                if p in births and d >= births[p] and (stop is None or stop >= d):
                    first[p] = min(first.get(p, d), d)
            except (ValueError, AttributeError, InvalidOperation):
                pass
    adults = {p for p, d in first.items() if p in births and (d.year - births[p].year - ((d.month, d.day) < (births[p].month, births[p].day))) >= 18}
    for r in read('observations'):
        p = (r.get('PATIENT') or '').strip()
        if (r.get('TYPE') or '').strip().lower() == 'numeric' and p in adults and p in diabetes and (r.get('CODE') or '').strip() == '4548-4' and (r.get('UNITS') or '').strip() == '%':
            try:
                value = Decimal(r['VALUE'])
                if value.is_finite() and value > Decimal('5.7') and day(r['DATE']) > first[p]:
                    qualifies.add(p)
            except (ValueError, AttributeError, InvalidOperation):
                pass
    return len(qualifies)
