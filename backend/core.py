"""Shared, explicit normalization and privacy rules. No raw rows are logged."""
import hashlib
import hmac
import json
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

RULE_VERSION = 'calendar-v1.5'
VOCABULARY = json.loads(Path(__file__).with_name('vocabulary.json').read_text(encoding='utf-8'))
MIN_COHORT = 10
REQUIRED = {
    'patients': ['Id', 'BIRTHDATE'],
    'conditions': ['PATIENT', 'START', 'CODE'],
    'medications': ['PATIENT', 'START', 'CODE', 'DESCRIPTION'],
    'observations': ['PATIENT', 'DATE', 'CODE', 'VALUE', 'UNITS', 'TYPE'],
}

# Explicitly validated, clinically exact unit conversions only.
# Unverified conversions (e.g., 33914-3 mL/min vs mL/min/{1.73_m2}, which requires BSA)
# and HbA1c non-'%' units are intentionally NOT converted and are quarantined.
UNIT_CONVERSIONS: dict[tuple[str, str, str], tuple[Decimal, str]] = {
    ('10834-0', 'g/dL', 'g/L'): (Decimal('10'), 'SI metric exact: 1 g/dL = 10 g/L'),
    ('10834-0', 'g/L', 'g/dL'): (Decimal('0.1'), 'SI metric exact: 1 g/L = 0.1 g/dL'),
    ('6768-6', '[iU]/L', 'U/L'): (Decimal('1'), 'UCUM exact synonym: [iU]/L = U/L'),
    ('6768-6', 'U/L', '[iU]/L'): (Decimal('1'), 'UCUM exact synonym: U/L = [iU]/L'),
    ('1742-6', '[iU]/L', 'U/L'): (Decimal('1'), 'UCUM exact synonym: [iU]/L = U/L'),
    ('1742-6', 'U/L', '[iU]/L'): (Decimal('1'), 'UCUM exact synonym: U/L = [iU]/L'),
    ('1920-8', '[iU]/L', 'U/L'): (Decimal('1'), 'UCUM exact synonym: [iU]/L = U/L'),
    ('1920-8', 'U/L', '[iU]/L'): (Decimal('1'), 'UCUM exact synonym: U/L = [iU]/L'),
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
    Raises ValueError if no non-zero 4-year shift keeps years inside [1901, 2099].
    """
    digest = hmac.new(key, b'date-shift-v1:' + identifier.encode(), hashlib.sha256).digest()
    choices = [k for k in range(-7, 8) if k != 0]
    if min_year is not None and max_year is not None:
        safe = [k for k in choices if 1901 <= min_year + 4 * k and max_year + 4 * k <= 2099]
        if not safe:
            raise ValueError('No leap-day-safe 4-year shift keeps dates inside 1901..2099')
        choices = safe
    k = choices[int.from_bytes(digest[:4], 'big') % len(choices)]
    return k * 1461


def shift_iso_date(iso_date, shift_days):
    if iso_date is None or not shift_days:
        return iso_date
    d = date.fromisoformat(iso_date)
    if not (1901 <= d.year <= 2099):
        raise ValueError('Date outside leap-day-invariant range 1901..2099')
    shifted = d + timedelta(days=shift_days)
    if not (1901 <= shifted.year <= 2099):
        raise ValueError('Shifted date outside leap-day-invariant range 1901..2099')
    return shifted.isoformat()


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


def convert_unit(code, number, unit, canonical_unit):
    """Return (value, canonical_unit, converted_bool) using explicit rules only."""
    if unit == canonical_unit:
        return number, canonical_unit, False
    rule = UNIT_CONVERSIONS.get((code, unit, canonical_unit))
    if rule is None or number is None:
        raise InvalidRow('incompatible_unit')
    factor, _ = rule
    with localcontext() as ctx:
        ctx.prec = 50
        converted = (number * factor).normalize()
    if abs(converted) >= Decimal('1e18') or converted != converted.quantize(Decimal('1e-20')):
        raise InvalidRow('invalid_numeric_value')
    return converted, canonical_unit, True


def matches_ingredient(generic_label, target_drug):
    """Exact ingredient-token match supporting combination drugs and explicit salts.

    Splits on ' + ' so substring false positives (e.g. 'metform' or 'insulinx')
    cannot match, without relying on raw regex interpolation.
    """
    if not generic_label or not target_drug:
        return False
    target = target_drug.strip().lower()
    for part in generic_label.lower().split(' + '):
        ing = part.strip()
        if ing == target or ing.startswith(target + ' '):
            return True
    return False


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
    return {
        'count': count if count >= MIN_COHORT else None,
        'suppressed': count < MIN_COHORT,
        'minimum': MIN_COHORT,
    }
