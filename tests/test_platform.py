import csv
import json
import duckdb
import pytest
from fastapi.testclient import TestClient
from backend import api
from backend.core import calendar, generic_name
from backend.lab import fixture, run_lab
from backend.pipeline import ingest
from backend.research import run_query


def test_executable_lab():
    report = run_lab()
    assert report['passed'] == report['total'], report


def test_calendar_and_mapping():
    assert calendar('2020-01-01T23:30:00-05:00') == '2020-01-01'
    assert generic_name('24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet') == 'metformin hydrochloride'
    assert generic_name('Metformin 500 MG / Sitagliptin 50 MG Oral Tablet [Brand]') == 'metformin + sitagliptin'
    assert generic_name('NDA020503 200 ACTUAT Albuterol 0.09 MG/ACTUAT Metered Dose Inhaler') == 'albuterol'
    assert generic_name('24hr nicotine transdermal patch') == 'nicotine'


def rewrite(path, mutate):
    with path.open(newline='', encoding='utf-8') as f:
        rows = list(csv.reader(f))
    mutate(rows)
    with path.open('w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows(rows)


@pytest.mark.parametrize('change,expected', [('same_day', 11), ('threshold', 11), ('underage', 11), ('birthday', 12), ('earliest_start', 11), ('duplicate', 12)])
def test_research_boundaries(tmp_path, change, expected):
    folder = tmp_path / 'source'
    fixture(folder)
    if change == 'same_day':
        rewrite(folder / 'observations.csv', lambda r: r[1].__setitem__(1, '2020-01-01T23:59:00Z'))
    if change == 'threshold':
        rewrite(folder / 'observations.csv', lambda r: r[1].__setitem__(3, '5.7'))
    if change in ('underage', 'birthday'):
        rewrite(folder / 'patients.csv', lambda r: r[1].__setitem__(1, '2002-01-02' if change == 'underage' else '2002-01-01'))
    if change == 'earliest_start':
        rewrite(folder / 'patients.csv', lambda r: r[1].__setitem__(1, '2002-01-01'))
        rewrite(folder / 'medications.csv', lambda r: r.append(['synthetic-0', '2019-12-31', '', '860975', 'Metformin 500 MG Oral Tablet']))
    if change == 'duplicate':
        rewrite(folder / 'observations.csv', lambda r: r.append(r[1]))
    report = ingest(folder, tmp_path / 'state')
    assert report['reference_matches']
    with duckdb.connect(str(tmp_path / 'state' / 'clinical.duckdb')) as db:
        assert run_query(db, {})['raw_count'] == expected


def test_api_privacy_and_validation(tmp_path, monkeypatch):
    fixture(tmp_path / 'source', count=9)
    ingest(tmp_path / 'source', tmp_path / 'state')
    monkeypatch.setattr(api, 'STATE', tmp_path / 'state')
    client = TestClient(api.app)
    response = client.post('/api/research', json={})
    assert response.status_code == 200
    body = response.json()
    assert body['count'] is None and body['suppressed']
    assert 'raw_count' not in body
    for path in ['/api/status', '/api/dataset', '/api/schemas']:
        payload = client.get(path).text
        assert 'synthetic-0' not in payload and '1980-01-01' not in payload
    assert client.post('/api/research', json={'diagnosis': "44054006' OR 1=1"}).status_code == 422
    invalid = client.post('/api/research', json={'patient': 'synthetic-0'})
    assert invalid.status_code == 422 and 'synthetic-0' not in invalid.text
    assert client.post('/api/research', json={'threshold': 31}).status_code == 422


def test_missing_schema_and_atomic_preservation(tmp_path):
    folder = tmp_path / 'source'
    fixture(folder)
    ingest(folder, tmp_path / 'state')
    before = (tmp_path / 'state' / 'clinical.duckdb').read_bytes()
    (folder / 'medications.csv').write_text('WRONG\nvalue\n')
    with pytest.raises(ValueError, match='missing required columns'):
        ingest(folder, tmp_path / 'state')
    assert (tmp_path / 'state' / 'clinical.duckdb').read_bytes() == before


def test_conflicting_parent_rejects_all(tmp_path):
    folder = tmp_path / 'source'
    fixture(folder)
    rewrite(folder / 'patients.csv', lambda r: r.append(['synthetic-0', '1981-01-01']))
    report = ingest(folder, tmp_path / 'state')
    assert report['tables']['patients']['reasons']['conflicting_patient_birth'] == 2
    assert report['tables']['conditions']['reasons']['unknown_patient'] == 1
    assert report['tables']['medications']['reasons']['unknown_patient'] == 1
    assert report['tables']['observations']['reasons']['unknown_patient'] == 1
    assert report['reference_matches'] is True
    with duckdb.connect(str(tmp_path / 'state' / 'clinical.duckdb'), read_only=True) as db:
        assert run_query(db, {})['raw_count'] == 11


def test_layer1_mismatch_refuses_publication(tmp_path, monkeypatch):
    import backend.reference as ref
    folder = tmp_path / 'source'
    state = tmp_path / 'state'
    fixture(folder)
    ingest(folder, state)
    before = (state / 'clinical.duckdb').read_bytes()
    monkeypatch.setattr(ref, 'official_reference_members', lambda *a, **kw: {'count': 999, 'members': {'fake'}, 'first_dates': {}})
    with pytest.raises(ValueError, match='disagrees'):
        ingest(folder, state)
    assert (state / 'clinical.duckdb').read_bytes() == before
    assert (state / 'failed-rejections.json').exists()


@pytest.mark.parametrize('mode', ['diagnosis', 'drug', 'lab'])
def test_aggregate_modes(tmp_path, monkeypatch, mode):
    fixture(tmp_path / 'source')
    ingest(tmp_path / 'source', tmp_path / 'state')
    monkeypatch.setattr(api, 'STATE', tmp_path / 'state')
    result = TestClient(api.app).post('/api/research', json={'mode': mode}).json()
    assert result['count'] == 12


@pytest.mark.parametrize('size', [0, 1, 9, 10])
def test_api_suppression_boundaries(tmp_path, monkeypatch, size):
    fixture(tmp_path / 'source', count=size)
    ingest(tmp_path / 'source', tmp_path / 'state')
    monkeypatch.setattr(api, 'STATE', tmp_path / 'state')
    result = TestClient(api.app).post('/api/research', json={}).json()
    assert result['count'] == (size if size >= 10 else None)
    assert result['suppressed'] == (size < 10)


def test_combination_second_ingredient_and_numeric_duplicates(tmp_path):
    folder = tmp_path / 'source'
    fixture(folder)
    rewrite(folder / 'medications.csv', lambda r: r[1].__setitem__(4, 'Sitagliptin 50 MG / Metformin hydrochloride 500 MG Oral Tablet'))
    rewrite(folder / 'observations.csv', lambda r: r.append(['synthetic-0', '2020-01-02', '4548-4', '6.00', '%', 'numeric']))
    report = ingest(folder, tmp_path / 'state')
    assert report['tables']['observations']['duplicates'] == 1
    with duckdb.connect(str(tmp_path / 'state' / 'clinical.duckdb')) as db:
        assert run_query(db, {})['raw_count'] == 12


def test_decimal_threshold_and_vocabulary_privacy(tmp_path, monkeypatch):
    folder = tmp_path / 'source'
    fixture(folder)
    rewrite(folder / 'observations.csv', lambda r: r[1].__setitem__(3, '5.7000000000000001'))
    rewrite(folder / 'medications.csv', lambda r: r[1].__setitem__(4, 'Synthetic John Doe 500 MG Oral Tablet'))
    report = ingest(folder, tmp_path / 'state')
    assert report['reference_matches']
    with duckdb.connect(str(tmp_path / 'state' / 'clinical.duckdb')) as db:
        assert run_query(db, {})['raw_count'] == 12
        assert 'john doe' not in str(db.execute('select generic from medications').fetchall()).lower()
    monkeypatch.setattr(api,'STATE',tmp_path/'state')
    client=TestClient(api.app)
    response=client.post('/api/research',json={'mode':'lab','drug':'synthetic john doe'})
    assert response.status_code==422 and 'john doe' not in response.text


def test_disclosure_guard_blocks_overlapping_and_complementary_releases(tmp_path, monkeypatch):
    folder = tmp_path / 'source'
    fixture(folder, count=24)
    rewrite(folder / 'observations.csv', lambda r: [row.__setitem__(3,'7') for row in r[1:13]])
    rewrite(folder / 'observations.csv', lambda r: r[1].__setitem__(3,'6.5'))
    ingest(folder,tmp_path/'state')
    monkeypatch.setattr(api,'STATE',tmp_path/'state')
    client=TestClient(api.app)
    assert client.post('/api/research',json={}).json()['count']==24
    assert client.post('/api/research',json={'threshold':6.0}).json()['count']==12
    result=client.post('/api/research',json={'threshold':6.5}).json()
    assert result['count'] is None and result['withheld_reason']=='privacy_policy'
    assert TestClient(api.app).post('/api/research',json={'threshold':6.0}).json()['count']==12


def test_cross_version_guard_with_reimport(tmp_path, monkeypatch):
    folder = tmp_path / 'source'
    state = tmp_path / 'state'
    fixture(folder, count=24)
    rewrite(folder / 'observations.csv', lambda rows: [row.__setitem__(3, '7') for row in rows[1:13]])
    ingest(folder,state)
    monkeypatch.setattr(api,'STATE',state)
    client=TestClient(api.app)
    assert client.post('/api/research',json={'threshold':'6.5'}).json()['count']==12
    rewrite(folder / 'observations.csv', lambda rows: rows[1].__setitem__(3,'6'))
    ingest(folder,state)
    changed=TestClient(api.app).post('/api/research',json={'threshold':'6.5'}).json()
    assert changed['count'] is None and changed['withheld_reason']=='privacy_policy'
    assert 'synthetic-0' not in json.dumps(changed)


def test_guard_multistep_and_new_population(tmp_path):
    from backend.disclosure import approve_release
    ledger=tmp_path/'guard.sqlite'
    people=set(map(str,range(40)))
    a=set(map(str,range(20)))
    b=set(map(str,range(10,30)))
    assert approve_release(ledger,'v1',people,a)
    assert approve_release(ledger,'v1',people,b)
    assert not approve_release(ledger,'v2',people,a-{'0'})
    assert not approve_release(ledger,'v2',people|{'new'},a|{'new'})
    assert approve_release(ledger,'v3',people,a)


def test_guard_sandbox_api_blocks_overlap_complement_and_reimport():
    from fastapi.testclient import TestClient
    from backend.api import app
    client = TestClient(app)

    r1 = client.post('/api/guard-sandbox', json={'history': [], 'action': 'query_a'})
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1['approved'] is True and d1['released_count'] == 12
    assert d1['after_groups'] == [12, 12]

    r2 = client.post('/api/guard-sandbox', json={'history': d1['history'], 'action': 'query_b_overlap'})
    d2 = r2.json()
    assert d2['approved'] is False and d2['released_count'] is None
    assert 1 in d2['candidate_groups'] and d2['after_groups'] == [12, 12]

    r3 = client.post('/api/guard-sandbox', json={'history': d1['history'], 'action': 'query_c_complement'})
    d3 = r3.json()
    assert d3['approved'] is False and 1 in d3['candidate_groups']

    r4 = client.post('/api/guard-sandbox', json={'history': d1['history'], 'action': 'query_d_reimport_drop1'})
    d4 = r4.json()
    assert d4['approved'] is False and d4['version'] == 'synthetic-v2'

    r5 = client.post('/api/guard-sandbox', json={'history': d1['history'], 'action': 'query_e_repeat_a'})
    d5 = r5.json()
    assert d5['approved'] is True and d5['released_count'] == 12

    # Unknown action is rejected without echoing input
    bad = client.post('/api/guard-sandbox', json={'history': [], 'action': 'sentinel-secret-id'})
    assert bad.status_code == 422 and 'sentinel-secret-id' not in bad.text


def test_date_shifting_preserves_leap_day_and_cohort_invariance(tmp_path):
    from datetime import date
    import csv
    import duckdb
    from backend.core import patient_shift_days, shift_iso_date
    from backend.pipeline import ingest
    from backend.research import run_query

    # Exact 1,461-day shift preserves Feb 29 and month/day identically
    key = b'k' * 32
    offset = patient_shift_days('leap-person', key, min_year=1980, max_year=2028)
    assert offset != 0 and offset % 1461 == 0
    shifted_leap = shift_iso_date('2000-02-29', offset)
    assert shifted_leap.endswith('-02-29')
    assert date.fromisoformat(shifted_leap) != date(2000, 2, 29)

    data = tmp_path / 'data'
    data.mkdir()
    def write_csv(name, headers, rows):
        with (data / f'{name}.csv').open('w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(headers)
            w.writerows(rows)

    people = [(f'p{i}', '1980-02-29') for i in range(12)]
    conds = [('2022-01-01', '', f'p{i}', '44054006') for i in range(12)]
    meds = [('2020-02-29T10:00:00-05:00', '', f'p{i}', '860975', '24 HR Metformin hydrochloride 500 MG') for i in range(12)]
    obs = [('2020-03-01T08:00:00+00:00', f'p{i}', '4548-4', '6.0', '%', 'numeric') for i in range(12)]
    write_csv('patients', ['Id', 'BIRTHDATE'], people)
    write_csv('conditions', ['START', 'STOP', 'PATIENT', 'CODE'], conds)
    write_csv('medications', ['START', 'STOP', 'PATIENT', 'CODE', 'DESCRIPTION'], meds)
    write_csv('observations', ['DATE', 'PATIENT', 'CODE', 'VALUE', 'UNITS', 'TYPE'], obs)

    s_plain = tmp_path / 'plain'
    s_shift = tmp_path / 'shift'
    r_plain = ingest(data, s_plain, shift_dates=False)
    r_shift = ingest(data, s_shift, shift_dates=True)
    assert r_plain['reference_matches'] and r_shift['reference_matches']
    assert r_plain['date_shifted'] is False and r_shift['date_shifted'] is True

    with duckdb.connect(str(s_plain / 'clinical.duckdb')) as d1, duckdb.connect(str(s_shift / 'clinical.duckdb')) as d2:
        c1 = run_query(d1, {})['raw_count']
        c2 = run_query(d2, {})['raw_count']
        assert c1 == c2 == 12
        b1 = dict(d1.execute('SELECT subject, birth FROM patients').fetchall())
        b2 = dict(d2.execute('SELECT subject, birth FROM patients').fetchall())
        assert set(b1.values()) != set(b2.values())
        assert all(str(v).endswith('-02-29') for v in b2.values())


def test_dry_run_does_not_publish_database(tmp_path):
    import csv
    from backend.pipeline import ingest

    data = tmp_path / 'data'
    state = tmp_path / 'state'
    data.mkdir()
    def write_csv(name, headers, rows):
        with (data / f'{name}.csv').open('w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(headers)
            w.writerows(rows)

    write_csv('patients', ['Id', 'BIRTHDATE'], [(f'p{i}', '1980-01-01') for i in range(10)])
    write_csv('conditions', ['START', 'STOP', 'PATIENT', 'CODE'], [('2021-01-01', '', f'p{i}', '44054006') for i in range(10)])
    write_csv('medications', ['START', 'STOP', 'PATIENT', 'CODE', 'DESCRIPTION'], [('2020-01-01', '', f'p{i}', '860975', 'Metformin hydrochloride 500 MG') for i in range(10)])
    write_csv('observations', ['DATE', 'PATIENT', 'CODE', 'VALUE', 'UNITS', 'TYPE'], [('2020-01-02', f'p{i}', '4548-4', '6.1', '%', 'numeric') for i in range(10)])

    report = ingest(data, state, dry_run=True)
    assert report['dry_run'] is True
    assert report['published'] is False
    assert report['reference_matches'] is True
    assert not (state / 'clinical.duckdb').exists()


def test_rules_registry_endpoint_is_non_identifying():
    from fastapi.testclient import TestClient
    from backend.api import app
    client = TestClient(app)
    r = client.get('/api/rules')
    assert r.status_code == 200
    body = r.json()
    assert body['counts']['observations'] > 100
    assert body['counts']['medications'] > 100
    assert '44054006' in body['conditions']
    hba = next(u for u in body['units'] if u['code'] == '4548-4')
    assert hba['canonical_unit'] == '%' and hba['override'] is True
    assert 'subject' not in str(body).lower()


def test_invalid_interval_independent_reference(tmp_path):
    folder = tmp_path / 'source'
    fixture(folder)
    rewrite(folder / 'medications.csv', lambda rows: rows[1].__setitem__(2, '2019-12-31'))
    report = ingest(folder, tmp_path / 'state')
    assert report['tables']['medications']['reasons']['stop_before_start'] == 1
    assert report['reference_matches']
    with duckdb.connect(str(tmp_path / 'state' / 'clinical.duckdb')) as db:
        assert run_query(db,{})['raw_count'] == 11
