"""Shared, explicit normalization and privacy rules. No raw rows are logged."""
import hashlib
import hmac
import math
import json
from pathlib import Path
from decimal import Decimal, InvalidOperation, localcontext
import re
from datetime import date, datetime, timedelta

RULE_VERSION = 'calendar-v1.4'
VOCABULARY = json.loads(Path(__file__).with_name('vocabulary.json').read_text(encoding='utf-8'))
MIN_COHORT = 10
REQUIRED = {
    'patients': ['Id', 'BIRTHDATE'],
    'conditions': ['PATIENT', 'START', 'CODE'],
    'medications': ['PATIENT', 'START', 'CODE', 'DESCRIPTION'],
    'observations': ['PATIENT', 'DATE', 'CODE', 'VALUE', 'UNITS', 'TYPE'],
}


class InvalidRow(ValueError):
    pass


def calendar(value, optional=False):
    value = (value or '').strip()
    if not value and optional:
        return None
    try:
        if len(value) == 10:
            return date.fromisoformat(value).isoformat()
        datetime.fromisoformat(value.replace('Z', '+00:00'))
        return date.fromisoformat(value[:10]).isoformat()
    except (ValueError, TypeError):
        raise InvalidRow('invalid_date') from None


def pseudonym(identifier, key):
    return hmac.new(key, identifier.encode(), hashlib.sha256).hexdigest()


def patient_shift_days(identifier, key, min_year=None, max_year=None):
    """Deterministic per-patient shift as an exact multiple of 4 Gregorian years (1,461 days).

    Within 1901..2099 every 4-year block contains exactly one leap day, so shifting by
    1,461 * k days shifts all dates for a patient by the exact same day count while
    preserving month/day, leap days (Feb 29), completed age, and relative day ordering.
    """
    digest = hmac.new(key, b'date-shift-v1:' + identifier.encode(), hashlib.sha256).digest()
    choices = [k for k in range(-7, 8) if k != 0]
    if min_year is not None and max_year is not None:
        safe = [k for k in choices if 1901 <= min_year + 4 * k and max_year + 4 * k <= 2099]
        if safe:
            choices = safe
    k = choices[int.from_bytes(digest[:4], 'big') % len(choices)]
    return k * 1461


def shift_iso_date(iso_date, shift_days):
    if iso_date is None or not shift_days:
        return iso_date
    return (date.fromisoformat(iso_date) + timedelta(days=shift_days)).isoformat()


def finite_number(value):
    try:
        number = Decimal(value)
        with localcontext() as ctx:
            ctx.prec = 50
            if number.is_finite() and abs(number) < Decimal('1e18') and number == number.quantize(Decimal('1e-20')):
                return number.normalize()
    except (InvalidOperation, ValueError, TypeError):
        pass
    raise InvalidRow('invalid_numeric_value')


def generic_name(description):
    """Extract explicit ingredient text, never infer a generic from a brand.

    Strength/form details remain available only in the local mapping registry.
    Slash combinations with a named ingredient after the separator are retained.
    """
    label = re.sub(r'\[[^]]*\]', '', description).strip()
    label = re.sub(r'^NDA\d+\s+', '', label, flags=re.I)
    label = re.sub(r'^\d+hr\s+', '', label, flags=re.I)
    if label.lower() == 'nicotine transdermal patch':
        return 'nicotine'
    label = re.sub(r'^\d+(?:\.\d+)?\s+(?:HR|ML|ACTUAT)\s+', '', label, flags=re.I)
    components = re.split(r'\s*/\s*(?=[A-Za-z])(?!ML\b|ACTUAT\b|DL\b|L\b|HR\b|MIN\b)', label, flags=re.I)
    ingredients = []
    for component in components:
        ingredient = re.split(r'\s+\d', component, maxsplit=1)[0]
        ingredient = ' '.join(ingredient.lower().split()).strip()
        if not ingredient or not re.fullmatch(r'[a-z][a-z ()/,-]*', ingredient):
            raise InvalidRow('unmapped_medication')
        ingredients.append(ingredient)
    return ' + '.join(ingredients)


def safe_count(count):
    return {'count': count if count >= MIN_COHORT else None,
            'suppressed': count < MIN_COHORT, 'minimum': MIN_COHORT}
