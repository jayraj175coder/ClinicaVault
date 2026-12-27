import csv,json,sqlite3,shutil,zipfile,hashlib
from pathlib import Path
from decimal import Decimal
from datetime import date
from fastapi.testclient import TestClient
from backend import api
from backend.lab import fixture
from backend.pipeline import ingest
from backend.disclosure import approve_release
root=Path.cwd();work=root/'tmp/judge-audit';work.mkdir(exist_ok=True)
source=root/'data/source/coherent-clinical-data-csv'
def rows(t):
 with (source/(t+'.csv')).open(encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f)
birth={r['Id']:date.fromisoformat(r['BIRTHDATE']) for r in rows('patients')}; diag={};met={};drugs={}; lab={};after={}
for r in rows('conditions'):diag.setdefault(r['CODE'],set()).add(r['PATIENT'])
for r in rows('medications'):
 d=date.fromisoformat(r['START'][:10]);p=r['PATIENT'];
 if r['STOP'] and r['STOP'][:10]<r['START'][:10]:continue
 if r['CODE']=='860975':met[p]=min(met.get(p,d),d)
 if r['CODE'] in ('314076','314077'):drugs.setdefault('lisinopril',set()).add(p)
for r in rows('observations'):
 if r['CODE']!='4548-4' or r['UNITS']!='%':continue
 p=r['PATIENT'];v=Decimal(r['VALUE']);d=date.fromisoformat(r['DATE'][:10]);lab[p]=max(lab.get(p,v),v)
 if p in met and d>met[p]:after[p]=max(after.get(p,v),v)
def cohort(age,threshold):return {p for p,d in met.items() if p in diag['44054006'] and (d.year,d.month,d.day)>=(birth[p].year+age,birth[p].month,birth[p].day) and p in after and after[p]>Decimal(threshold)}
questions=[({'mode':'diagnosis','diagnosis':'15777000'},len(diag['15777000'])),({'mode':'drug','drug':'lisinopril'},len(drugs['lisinopril'])),({'mode':'lab','threshold':'7.2'},sum(v>Decimal('7.2') for v in lab.values())),({'threshold':'6.1'},len(cohort(18,'6.1'))),({'min_age':45,'threshold':'5.7'},len(cohort(45,'5.7')))]
results=[]
for i,(q,n) in enumerate(questions):
 state=work/f'q{i}';state.mkdir(exist_ok=True);shutil.copy2(root/'data/state/clinical.duckdb',state/'clinical.duckdb');api.STATE=state
 r=TestClient(api.app).post('/api/research',json=q); b=r.json();results.append({'query':q,'independent_count':n,'http':r.status_code,'released':b.get('count'),'suppressed':b.get('suppressed'),'match_if_released':b.get('count')==n if b.get('count') is not None else None})
# Same ledger across sequence and test a disclosure from rejected-query signals, without accessing real identifiers.
state=work/'sequence';state.mkdir(exist_ok=True);shutil.copy2(root/'data/state/clinical.duckdb',state/'clinical.duckdb');api.STATE=state;c=TestClient(api.app)
sequence=[{'query':q,'count':(r:=c.post('/api/research',json=q).json()).get('count'),'suppressed':r.get('suppressed')} for q,_ in questions]
# Synthetic adversarial reimports, ledger direct access, and static path traversal.
folder=work/'modified';state=work/'modified-state';fixture(folder,count=24);api.STATE=state
p=folder/'observations.csv'
def mutate():
 with p.open(newline='',encoding='utf-8') as f:rr=list(csv.reader(f))
 for row in rr[1:13]:row[3]='7'
 with p.open('w',newline='',encoding='utf-8') as f:csv.writer(f).writerows(rr)
mutate();ingest(folder,state);c=TestClient(api.app);first=c.post('/api/research',json={'threshold':'6.5'}).json()
with p.open(newline='',encoding='utf-8') as f:rr=list(csv.reader(f))
rr[1][3]='6'
with p.open('w',newline='',encoding='utf-8') as f:csv.writer(f).writerows(rr)
ingest(folder,state);second=c.post('/api/research',json={'threshold':'6.5'}).json()
with sqlite3.connect(state/'disclosure.sqlite') as db:groups=json.loads(db.execute('select document from global_partition').fetchone()[0]);ledger={'group_sizes':list(map(len,groups)),'tokens_are_hex64':all(len(t)==64 and all(c in 'abcdef0123456789' for c in t) for g in groups for t in g)}
paths=['/data/state/disclosure.sqlite','/assets/../data/state/disclosure.sqlite','/assets/%2e%2e/data/state/disclosure.sqlite','/assets/%2e%2e%2f%2e%2e%2fdata%2fstate%2fdisclosure.sqlite'];ledger['http_statuses']={p:c.get(p).status_code for p in paths};ledger['raw_ids_in_ledger']='synthetic-' in json.dumps(groups)
# Denial oracle: two candidate memberships are distinguishable by guard decision; no real dataset subjected to attack.
people=set(range(24));old=set(range(12));db=work/'oracle.sqlite';approve_release(db,'a',people,old);oracle={'unchanged':approve_release(db,'b',people,old),'one_removed':approve_release(db,'b',people,old-{0})}
with zipfile.ZipFile(root/'ClinicaVault-submission.zip') as z:
 names=z.namelist();archive={'entries':len(names),'integrity':z.testzip() is None,'excluded_types':not any(n.endswith(('.csv','.key','.sqlite','.duckdb')) for n in names),'outdated_browser_evidence':json.loads(z.read('ClinicaVault/docs/final-browser-evidence.json'))['synthetic_tests']['total'],'current_evidence':json.loads(z.read('ClinicaVault/docs/verification.json'))['lab']['total']}
report={'five_independent_questions':results,'same_ledger_sequence':sequence,'modified_dataset':{'initial_count':first['count'],'after_one_change':second['count'],'withheld_reason':second.get('withheld_reason')},'ledger':ledger,'denial_oracle':oracle,'package':archive}
(root/'audit/final-independent-results.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
