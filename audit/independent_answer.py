"""Independent audit calculation: raw CSVs, RxNorm code, Decimal, birthday tuples.
No backend or submitted reference imports; emits aggregates only.
"""
import csv
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'data/source/coherent-clinical-data-csv'
def records(name):
    with (FOLDER/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)
births={r['Id']:date.fromisoformat(r['BIRTHDATE']) for r in records('patients')}
diagnosed={r['PATIENT'] for r in records('conditions') if r['CODE']=='44054006'}
starts={}; descriptions=set(); description_codes=set()
for r in records('medications'):
    if 'metformin' in r['DESCRIPTION'].casefold():description_codes.add(r['CODE'])
    if r['CODE']=='860975':
        descriptions.add(r['DESCRIPTION'])
        d=date.fromisoformat(r['START'].split('T')[0])
        starts[r['PATIENT']]=min(d,starts.get(r['PATIENT'],d))
adult=set()
for p,d in starts.items():
    b=births[p]
    if (d.year,d.month,d.day)>=(b.year+18,b.month,b.day):adult.add(p)
qualifying=set()
for r in records('observations'):
    p=r['PATIENT']
    if p not in adult or p not in diagnosed:continue
    if r['CODE']=='4548-4' and r['UNITS']=='%' and Decimal(r['VALUE'])>Decimal('5.7') and date.fromisoformat(r['DATE'].split('T')[0])>starts[p]:qualifying.add(p)
result={'independent_count':len(qualifying),'metformin_description_codes':sorted(description_codes),'rxnorm_860975_descriptions':sorted(descriptions),'method':'raw CSV streaming; supplied RxNorm 860975; exact Decimal threshold; birthday tuple; written date prefix; distinct patient set; no backend imports'}
(ROOT/'audit/independent-answer.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
