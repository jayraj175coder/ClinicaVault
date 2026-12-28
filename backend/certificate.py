"""Privacy-safe, tamper-evident Research Evidence Certificates.

Never includes raw identifiers, patient-level records, or private membership
hashes that could enable linkage across releases.
"""
import hashlib
import json
import uuid
from datetime import datetime, timezone

from .core import MIN_COHORT, RULE_VERSION

FORBIDDEN_KEYS = {'subject', 'subjects', 'members', 'membership', 'patient_id', 'patients', 'raw_count', 'birth', 'first_dates'}
CERT_SCHEMA = 'clinicavault-certificate-v1'


def _canonical_json(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def _assert_no_forbidden(obj, path=''):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in FORBIDDEN_KEYS:
                raise ValueError(f'Forbidden field in certificate: {path}{k}')
            _assert_no_forbidden(v, f'{path}{k}.')
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_no_forbidden(item, f'{path}[{idx}].')


def build_certificate(
    *,
    dataset_version: str,
    criteria: dict,
    count: int | None,
    suppressed: bool,
    withheld_reason: str | None,
    elapsed_ms: float,
    layer1_verified: bool | None,
    layer2_verified: bool,
    software_version: str,
    date_shifted: bool = False,
    limitations: list[str] | None = None,
) -> dict:
    body = {
        'schema_version': CERT_SCHEMA,
        'certificate_id': str(uuid.uuid4()),
        'issued_at_utc': datetime.now(timezone.utc).isoformat(),
        'dataset_version': dataset_version,
        'dataset_fingerprint': dataset_version,
        'research_criteria': criteria,
        'normalization_rules': {
            'rule_version': RULE_VERSION,
            'date_policy': 'written_calendar_date_YYYY-MM-DD',
            'date_shifted': bool(date_shifted),
            'unit_policy': 'dominant_unit_with_explicit_exact_conversions_and_hba1c_percent_override',
            'medication_policy': 'exact_ingredient_token_matching_on_explicit_generic_labels',
        },
        'aggregate_result': {
            'count': None if suppressed else count,
            'suppressed': bool(suppressed),
            'minimum_cohort': MIN_COHORT,
            'withheld_reason': withheld_reason if suppressed else None,
        },
        'independent_verification': {
            'layer1_raw_csv_membership': layer1_verified,
            'layer2_sql_vs_python_membership': bool(layer2_verified),
        },
        'privacy_decision': {
            'decision': 'withheld' if suppressed else 'permitted',
            'policy': 'k>=10 suppression + persistent cross-version partition guard',
            'reason': withheld_reason if suppressed else 'all_checks_passed',
        },
        'query_elapsed_ms': round(float(elapsed_ms), 3),
        'software_version': software_version,
        'limitations': limitations or [
            'Local prototype without authentication or regulatory certification',
            'Conservative drug and unit normalization',
            'No differential privacy; denial/timing side channels and external linkage remain risks',
        ],
    }
    _assert_no_forbidden(body)
    digest = hashlib.sha256(_canonical_json(body).encode('utf-8')).hexdigest()
    return {**body, 'certificate_sha256': digest}


def verify_certificate(cert: dict) -> dict:
    if not isinstance(cert, dict):
        return {'valid': False, 'reason': 'Certificate must be a JSON object.'}
    recorded = cert.get('certificate_sha256')
    if not isinstance(recorded, str) or len(recorded) != 64:
        return {'valid': False, 'reason': 'Missing or malformed certificate_sha256.'}
    body = {k: v for k, v in cert.items() if k != 'certificate_sha256'}
    required = {
        'schema_version', 'certificate_id', 'issued_at_utc', 'dataset_version',
        'dataset_fingerprint', 'research_criteria', 'normalization_rules',
        'aggregate_result', 'independent_verification', 'privacy_decision',
        'query_elapsed_ms', 'software_version', 'limitations',
    }
    missing = sorted(required - set(body.keys()))
    if missing:
        return {'valid': False, 'reason': f'Missing required fields: {", ".join(missing)}'}
    if body.get('schema_version') != CERT_SCHEMA:
        return {'valid': False, 'reason': 'Unsupported certificate schema_version.'}
    try:
        _assert_no_forbidden(body)
    except ValueError as exc:
        return {'valid': False, 'reason': str(exc)}
    recomputed = hashlib.sha256(_canonical_json(body).encode('utf-8')).hexdigest()
    if recomputed != recorded:
        return {'valid': False, 'reason': 'SHA-256 mismatch — certificate content was modified.'}
    return {
        'valid': True,
        'certificate_id': body['certificate_id'],
        'dataset_version': body['dataset_version'],
        'decision': body['privacy_decision'].get('decision'),
        'certificate_sha256': recomputed,
    }
