"""Read-only application audit. Writes isolated synthetic fixtures under tmp/audit.
Run from repo root: .venv/Scripts/python.exe -m audit.run_audit
Does not reuse the application's fixture builder or reference implementation.
"""
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import duckdb
from fastapi.testclient import TestClient
from backend import api
from backend.pipeline import ingest
from backend.research import run_query
from backend.core import generic_name

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'tmp' / 'audit'
WORK.mkdir(parents=True, exist_ok=True)
RESULTS = {}
HEADERS = {
    'patients': ['Id','BIRTHDATE','DEATHDATE','FIRST'],
    'conditions': ['PATIENT','START','STOP','CODE','DESCRIPTION'],
    'medications': ['PATIENT','START','STOP','CODE','DESCRIPTION'],
    'observations': ['PATIENT','DATE','CODE','VALUE','UNITS','TYPE'],
}

def base(n=12):
    return {
      'patients': [[f'audit-{i}','1980-01-01','','Synthetic'] for i in range(n)],
      'conditions': [[f'audit-{i}','2021-01-01','','44054006','Diabetes'] for i in range(n)],
      'medications': [[f'audit-{i}','2020-01-01T23:00:00-05:00','','860975','24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet'] for i in range(n)],
      'observations': [[f'audit-{i}','2020-01-02T00:00:00+05:30','4548-4','6.0','%','numeric'] for i in range(n)],
    }

def save(name, rows):
    folder = WORK / name / 'source'
    folder.mkdir(parents=True, exist_ok=True)
    for table, values in rows.items():
        with (folder / (table+'.csv')).open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f); w.writerow(HEADERS[table]); w.writerows(values)
    return folder

def run(name, rows, expected):
    folder=save(name,rows); state=folder.parent/'state'
    # Unique audit folder per case; reruns can replace only audit databases.
    result={'expected':expected}
    try:
        report=ingest(folder,state)
        with duckdb.connect(str(state/'clinical.duckdb'),read_only=True) as db:
            result.update(published=True,raw_count=run_query(db,{})['raw_count'],tables=report['tables'],reference_matches=report['reference_matches'])
        with patch.object(api,'STATE',state):
            client=TestClient(api.app)
            result['api']=client.post('/api/research',json={}).json()
    except Exception as e:
        result.update(published=False,error=f'{type(e).__name__}: {e}',remaining_files=[p.name for p in state.glob('*')])
    RESULTS[name]=result
    return folder,state,result

def main():
    # Manifest covers authored source/config/docs, excluding audit and generated/private directories.
    files=[]
    for p in ROOT.rglob('*'):
        rel=p.relative_to(ROOT)
        if any(x in rel.parts for x in ['.git','.venv','node_modules','dist','tmp','data','audit','__pycache__','.pytest_cache']):continue
        if p.is_file() and not p.name.endswith('.tsbuildinfo'):
            files.append({'path':str(rel),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size})
    (ROOT/'audit'/'source-manifest.json').write_text(json.dumps(files,indent=2))
    run('baseline',base(),12)
    for name,alter,expected in [
      ('birthday',lambda r:r['patients'][0].__setitem__(1,'2002-01-01'),12),
      ('day_before_18',lambda r:r['patients'][0].__setitem__(1,'2002-01-02'),11),
      ('same_written_day',lambda r:r['observations'][0].__setitem__(1,'2020-01-01T23:59:00+14:00'),11),
      ('equal_threshold',lambda r:r['observations'][0].__setitem__(3,'5.7'),11),
      ('decimal_above',lambda r:r['observations'][0].__setitem__(3,'5.7000000000000001'),12),
      ('numeric_duplicate',lambda r:r['observations'].append(['audit-0','2020-01-02','4548-4','6.00','%','numeric']),12),
      ('invalid_stop',lambda r:r['medications'][0].__setitem__(2,'2019-12-31'), 'quarantine/publish accepted data with durable audit'),
      ('invalid_lab_type',lambda r:r['observations'][0].__setitem__(5,'text'),'quarantine/publish accepted data with durable audit'),
      ('conflicting_birth',lambda r:r['patients'].append(['audit-0','1981-01-01','','Synthetic']),'quarantine conflicting parent; durable rejection ledger'),
      ('malformed_relevant',lambda r:r['observations'][0].append('unexpected'),'quarantine malformed row; durable rejection ledger'),
      ('invalid_death',lambda r:r['patients'][0].__setitem__(2,'2024-02-30'),'flag invalid supplied date'),
    ]:
        rows=base();alter(rows);run(name,rows,expected)
    rows=base();rows['patients'][0][1]='2002-01-01';rows['medications'].append(['audit-0','2019-12-31','','860975','Metformin 500 MG Oral Tablet']);run('earliest_not_latest',rows,11)
    rows=base();rows['patients'][0][1]='2000-02-29';rows['medications'][0][1]='2018-02-28';rows['observations'][0][1]='2018-03-01';run('leap_birthday_feb28',rows,'11 under month/day convention; leap-day policy must be documented')
    rows['medications'][0][1]='2018-03-01';rows['observations'][0][1]='2018-03-02';run('leap_birthday_mar1',rows,12)
    rows=base()
    for r in rows['medications']:r[4]='Glucophage XR 500 MG Oral Tablet'
    run('same_rxnorm_brand_label',rows,12)
    rows=base()
    for r in rows['medications']:r[4]='Sitagliptin 50 MG/Metformin hydrochloride 500 MG Oral Tablet'
    run('combination_no_spaces',rows,12)
    rows=base();rows['medications'].append(['audit-0','2020-01-01T23:00:00-05:00','','860975','24 HR Metformin hydrochloride 850 MG Extended Release Oral Tablet'])
    run('different_strength_same_code',rows,'flag conflicting code/description or retain distinct source prescriptions; not silently deduplicate')
    # Data-derived unit policy can be changed by records that fail referential integrity.
    rows=base()
    rows['observations'] += [['audit-0','2020-01-02','2339-0','100','mg/dL','numeric']]
    rows['observations'] += [['missing-person','2020-01-02','2339-0','5','mmol/L','numeric'] for _ in range(20)]
    run('orphan_unit_poison',rows,'valid glucose mg/dL row retained; orphan rows cannot choose canonical units')
    # Suppressed patient counts recoverable through full status total and other published row totals.
    rows=base(1)
    rows['conditions'] *= 10;rows['medications'] *= 10;rows['observations'] *= 10
    folder=save('status_small',rows);state=folder.parent/'state'
    with patch.object(api,'STATE',state),patch.object(api,'job',{'running':False,'stage':'Ready to import','processed':0,'error':None}):
        c=TestClient(api.app);response=c.post('/api/import',json={'folder':str(folder)})
        for _ in range(100):
            s=c.get('/api/status').json()
            if not s['running']:break
            time.sleep(.05)
        d=c.get('/api/dataset').json()
        RESULTS['status_small']={'start_status':response.status_code,'status':s,'dataset':d,'recovered_patients':s['processed']-sum(d['tables'][t]['input']['count'] for t in ['conditions','medications','observations'])}
    # Overlapping released queries; known synthetic patient distinguished by age and lab.
    rows=base();rows['patients'][0][1]='1990-01-01';rows['observations'][0][3]='6.0'
    for r in rows['observations'][1:]:r[3]='7.0'
    _,state,_=run('overlap',rows,12)
    with patch.object(api,'STATE',state):
        c=TestClient(api.app)
        RESULTS['overlap']['queries']={str(q):c.post('/api/research',json=q).json() for q in [{},{'threshold':6.5},{'min_age':31}]}
        RESULTS['endpoint_inventory']=[{'path':r.path,'methods':sorted(getattr(r,'methods',[]) or [])} for r in api.app.routes]
        RESULTS['endpoint_checks']={p:{'status':(r:=c.get(p)).status_code,'content_type':r.headers.get('content-type')} for p in ['/api/status','/api/dataset','/api/schemas','/api/docs','/docs/oauth2-redirect','/openapi.json','/','/assets/../../data/state/pseudonym.key']}
        RESULTS['lab_endpoint']=c.post('/api/tests').json()
        RESULTS['invalid_input_echo']=c.post('/api/research',json={'patient':'AUDIT-SYNTHETIC-SECRET'}).text
        RESULTS['allowed_input_echo']=c.post('/api/research',json={'mode':'drug','drug':'synthetic john doe'}).json()
        RESULTS['unsupported_lab']=c.post('/api/research',json={'mode':'lab','lab':'2339-0'}).json()
        RESULTS['host_header']=c.get('/api/dataset',headers={'host':'untrusted.example'}).status_code
    # Same numeric RxNorm code, arbitrary description accepted and persisted in metadata.
    rows=base();rows['medications'].append(['audit-0','2020-02-01','','860975','Synthetic John Doe 500 MG Oral Tablet'])
    _,state,_=run('description_identifier',rows,12)
    with duckdb.connect(str(state/'clinical.duckdb'),read_only=True) as db:
        RESULTS['description_identifier']['identifier_in_metadata']='Synthetic John Doe' in db.execute('select document from metadata').fetchone()[0]
    RESULTS['generic_examples']={s:generic_name(s) for s in ['Glucophage XR 500 MG Oral Tablet','Sitagliptin 50 MG/Metformin 500 MG Oral Tablet','insulin human isophane 70 UNT/ML / Regular Insulin Human 30 UNT/ML Injectable Suspension [Humulin]','Synthetic John Doe 500 MG Oral Tablet']}
    # Proof that a failed run destroys its rejection ledger even if a previous publication exists.
    folder,state,_=run('failed_reimport',base(),12)
    rows=base();rows['medications'][0][2]='2019-01-01';save('failed_reimport',rows)
    old_hash=hashlib.sha256((state/'clinical.duckdb').read_bytes()).hexdigest()
    try:ingest(folder,state)
    except Exception as e:RESULTS['failed_reimport']['failure']=str(e)
    with duckdb.connect(str(state/'clinical.duckdb'),read_only=True) as db:
        RESULTS['failed_reimport']['surviving_rejections']=db.execute('select count(*) from rejections').fetchone()[0]
    RESULTS['failed_reimport']['previous_database_unchanged']=old_hash==hashlib.sha256((state/'clinical.duckdb').read_bytes()).hexdigest()
    RESULTS['failed_reimport']['files_after_failure']=[p.name for p in state.glob('*')]
    # CLI does not apply small-cell suppression, including a single patient population.
    cp=subprocess.run([sys.executable,'-m','backend.cli','--data-dir',str(WORK/'status_small'/'source'),'--state-dir',str(WORK/'cli_small')],cwd=ROOT,capture_output=True,text=True)
    RESULTS['cli_small']={'returncode':cp.returncode,'stdout':cp.stdout,'stderr':cp.stderr}
    (ROOT/'audit'/'results.json').write_text(json.dumps(RESULTS,indent=2),encoding='utf-8')
    print(json.dumps({k:{x:v[x] for x in ['expected','published','raw_count','error'] if x in v} for k,v in RESULTS.items() if isinstance(v,dict) and 'expected' in v},indent=2))

if __name__=='__main__':main()
