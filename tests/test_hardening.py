"""Adversarial tests covering Phases 2-6: privacy firewall, dual verification,
atomic staging, normalization/date shifting, and evidence certificates.
"""
import concurrent.futures
import csv
import json
import sqlite3
import tempfile
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient

from backend import api
from backend.certificate import build_certificate, verify_certificate
from backend.core import InvalidRow, convert_unit, matches_ingredient, patient_shift_days, shift_iso_date
from backend.disclosure import approve_release
from backend.lab import fixture
from backend.pipeline import ingest
from backend.reference import verify_query_members
from backend.research import run_query


def _write_csv(path: Path, headers: list[str], rows: list[list[str]]):
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


def test_three_overlapping_queries_and_cumulative_partition(tmp_path):
    """3+ overlapping releases must not cumulatively isolate any subgroup < 10."""
    ledger = tmp_path / 'guard.sqlite'
    pop = {f'p{i}' for i in range(40)}
    q1 = {f'p{i}' for i in range(20)}        # splits [20, 20]
    q2 = {f'p{i}' for i in range(10, 30)}    # splits [10, 10, 10, 10]
    q3_safe = {f'p{i}' for i in range(20)}   # exact union of two 10s -> allowed
    q3_attack = {f'p{i}' for i in range(1, 21)}  # splits 10 into 9+1 -> BLOCKED!
    q4_attack = {f'p{i}' for i in range(5, 25)}  # splits 10s into 5+5 -> BLOCKED!

    assert approve_release(ledger, 'v1', pop, q1) is True
    assert approve_release(ledger, 'v1', pop, q2) is True
    assert approve_release(ledger, 'v1', pop, q3_safe) is True
    assert approve_release(ledger, 'v1', pop, q3_attack) is False
    assert approve_release(ledger, 'v1', pop, q4_attack) is False


def test_concurrent_disclosure_attempts_serialize_safely(tmp_path):
    """Two conflicting threads racing on the same ledger cannot both succeed."""
    ledger = tmp_path / 'race.sqlite'
    pop = {f'p{i}' for i in range(24)}
    c_a = {f'p{i}' for i in range(12)}
    c_b = {f'p{i}' for i in range(11)}  # conflicts with c_a (would split 12 -> 11 + 1)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(approve_release, ledger, 'v1', pop, c_a if i % 2 == 0 else c_b)
            for i in range(8)
        ]
        results = [f.result() for f in futures]

    # At least one succeeds, and the final ledger contains NO subgroup smaller than 10.
    assert any(results)
    with sqlite3.connect(ledger) as conn:
        groups = json.loads(conn.execute('SELECT document FROM global_partition WHERE id=1').fetchone()[0])
    assert all(len(g) >= 10 for g in groups)
    assert sum(len(g) for g in groups) == 24


def test_corrupted_disclosure_ledger_fails_closed(tmp_path):
    ledger = tmp_path / 'corrupt.sqlite'
    ledger.write_bytes(b'not a valid sqlite database!')
    assert approve_release(ledger, 'v1', {f'p{i}' for i in range(20)}, {f'p{i}' for i in range(12)}) is False

    # Also test malformed JSON inside global_partition
    bad_json = tmp_path / 'badjson.sqlite'
    with sqlite3.connect(bad_json) as conn:
        conn.execute('CREATE TABLE global_partition (id INTEGER PRIMARY KEY CHECK(id=1), document TEXT NOT NULL)')
        conn.execute('INSERT INTO global_partition VALUES (1, ?)', ('{"invalid": true}',))
        conn.commit()
    assert approve_release(bad_json, 'v1', {f'p{i}' for i in range(20)}, {f'p{i}' for i in range(12)}) is False


def test_combination_ingredient_matching_and_no_substring_leak():
    assert matches_ingredient('amoxicillin + clavulanate', 'amoxicillin') is True
    assert matches_ingredient('amoxicillin + clavulanate', 'clavulanate') is True
    assert matches_ingredient('metformin hydrochloride', 'metformin') is True
    assert matches_ingredient('metformin hydrochloride + sitagliptin', 'metformin') is True
    assert matches_ingredient('metformin hydrochloride', 'metform') is False
    assert matches_ingredient('insulin human isophane', 'insulin') is True
    assert matches_ingredient('acetaminophen + oxycodone hydrochloride', 'oxycodone') is True
    assert matches_ingredient('acetaminophen + oxycodone hydrochloride', 'codeine') is False


def test_validated_unit_conversions_and_strict_rejections():
    # Exact SI metric conversion: 1 g/dL = 10 g/L
    val, unit, conv = convert_unit('10834-0', Decimal('3.2'), 'g/dL', 'g/L')
    assert conv is True and unit == 'g/L' and val == Decimal('32')

    # Exact UCUM synonym: [iU]/L == U/L
    val2, unit2, conv2 = convert_unit('1742-6', Decimal('45'), '[iU]/L', 'U/L')
    assert conv2 is True and unit2 == 'U/L' and val2 == Decimal('45')

    # Unverified BSA conversion (33914-3) MUST be rejected!
    with pytest.raises(InvalidRow, match='incompatible_unit'):
        convert_unit('33914-3', Decimal('60'), 'mL/min', 'mL/min/{1.73_m2}')

    # HbA1c non-% unit MUST be rejected!
    with pytest.raises(InvalidRow, match='incompatible_unit'):
        convert_unit('4548-4', Decimal('42'), 'mmol/mol', '%')


def test_date_shift_rejects_out_of_range_years():
    with pytest.raises(ValueError):
        shift_iso_date('1900-02-28', 1461)
    with pytest.raises(ValueError):
        shift_iso_date('2099-01-01', 1461)
    with pytest.raises(ValueError):
        patient_shift_days('old', b'k' * 32, min_year=1880, max_year=2095)


def test_layer2_verification_covers_all_four_protocols(tmp_path):
    folder = tmp_path / 'src'
    fixture(folder, count=14)
    state = tmp_path / 'state'
    report = ingest(folder, state)
    assert report['layer1_verification']['exact_membership_match'] is True
    assert report['layer1_verification']['first_metformin_date_match'] is True
    assert all(g['status'] == 'passed' for g in report['gates'])

    with duckdb.connect(str(state / 'clinical.duckdb'), read_only=True) as db:
        for mode, criteria, member_sql, params in [
            ('diagnosis', {'diagnosis': '44054006'}, 'SELECT DISTINCT subject FROM conditions WHERE code=?', ['44054006']),
            ('drug', {'drug': 'metformin'}, "SELECT DISTINCT subject FROM medications WHERE EXISTS (SELECT 1 FROM unnest(string_split(generic, ' + ')) AS t(ing) WHERE ing = ? OR starts_with(ing, ? || ' '))", ['metformin', 'metformin']),
            ('lab', {'lab': '4548-4', 'threshold': '5.7'}, "SELECT DISTINCT subject FROM observations WHERE code=? AND numeric_value>CAST(? AS DECIMAL(38,20)) AND unit='%'", ['4548-4', '5.7']),
        ]:
            sql_m = {r[0] for r in db.execute(member_sql, params).fetchall()}
            ok, _ = verify_query_members(db, mode, criteria, sql_m)
            assert ok is True
            # Corrupting SQL set by dropping 1 member MUST fail Layer 2 verification!
            bad_ok, _ = verify_query_members(db, mode, criteria, sql_m - {next(iter(sql_m))})
            assert bad_ok is False


def test_failed_import_preserves_prior_publication(tmp_path, monkeypatch):
    src_good = tmp_path / 'good'
    src_bad = tmp_path / 'bad'
    state = tmp_path / 'state'
    fixture(src_good, count=12)
    r1 = ingest(src_good, state)
    assert r1['published'] is True
    db_bytes_before = (state / 'clinical.duckdb').read_bytes()

    # Corrupt headers in bad folder
    src_bad.mkdir()
    _write_csv(src_bad / 'patients.csv', ['WRONG'], [['x']])
    for name in ('conditions', 'medications', 'observations'):
        _write_csv(src_bad / f'{name}.csv', ['BAD'], [['x']])

    with pytest.raises(ValueError):
        ingest(src_bad, state)

    assert (state / 'clinical.duckdb').read_bytes() == db_bytes_before

    monkeypatch.setattr(api, 'STATE', state)
    st = TestClient(api.app).get('/api/status').json()
    assert st['available'] is True
    assert st['active_dataset_version'] == r1['dataset_version']


def test_certificate_build_verify_tamper_and_no_leak(tmp_path):
    cert = build_certificate(
        dataset_version='abc1234567890def',
        criteria={'mode': 'official', 'diagnosis': '44054006', 'drug': 'metformin', 'threshold': '5.7', 'min_age': 18},
        count=66,
        suppressed=False,
        withheld_reason=None,
        elapsed_ms=123.4,
        layer1_verified=True,
        layer2_verified=True,
        software_version='0.2.0',
    )
    assert verify_certificate(cert)['valid'] is True

    tampered = dict(cert)
    tampered['aggregate_result'] = {**cert['aggregate_result'], 'count': 67}
    assert verify_certificate(tampered)['valid'] is False

    # Forbidden identifier keys rejected
    bad = dict(cert)
    bad['subject'] = 'leaky-token'
    assert verify_certificate(bad)['valid'] is False

    # Refused query certificate omits count cleanly
    withheld_cert = build_certificate(
        dataset_version='abc1234567890def',
        criteria={'mode': 'lab', 'threshold': '15'},
        count=None,
        suppressed=True,
        withheld_reason='privacy_policy',
        elapsed_ms=12.0,
        layer1_verified=None,
        layer2_verified=True,
        software_version='0.2.0',
    )
    assert withheld_cert['aggregate_result']['count'] is None
    assert withheld_cert['privacy_decision']['decision'] == 'withheld'
    assert verify_certificate(withheld_cert)['valid'] is True


def test_api_returns_certificate_and_unknown_identifier_rejected(tmp_path, monkeypatch):
    src = tmp_path / 'src'
    state = tmp_path / 'state'
    fixture(src, count=14)
    ingest(src, state)
    monkeypatch.setattr(api, 'STATE', state)
    client = TestClient(api.app)

    res = client.post('/api/research', json={})
    assert res.status_code == 200
    body = res.json()
    assert body['count'] == 14
    assert body['layer2_verified'] is True
    assert 'certificate' in body
    assert client.post('/api/certificate/verify', json=body['certificate']).json()['valid'] is True

    # Unknown identifier / raw patient filter rejected without echoing value
    bad = client.post('/api/research', json={'patient_id': 'secret-uuid-999'})
    assert bad.status_code == 422 and 'secret-uuid-999' not in bad.text
    bad_drug = client.post('/api/research', json={'mode': 'drug', 'drug': 'fakemed'})
    assert bad_drug.status_code == 422 and 'fakemed' not in bad_drug.text
