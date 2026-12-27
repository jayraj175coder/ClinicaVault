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
    # Independent source reference cannot safely resolve this ambiguity, so publication must fail.
    with pytest.raises(ValueError, match='reference disagrees'):
        ingest(folder, tmp_path / 'state')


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
    assert result['count'] is None and result['withheld_reason']=='cohort_overlap_or_complement'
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
    assert changed['count'] is None and changed['withheld_reason']=='cohort_overlap_or_complement'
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
