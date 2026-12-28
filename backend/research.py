"""Allowlisted aggregate query compiler using exact ingredient-token matching.

Raw counts and membership sets stay strictly inside the backend boundary.
"""
import time
from .core import safe_count

DRUG_MATCH_SQL = "EXISTS (SELECT 1 FROM unnest(string_split(generic, ' + ')) AS t(ing) WHERE ing = ? OR starts_with(ing, ? || ' '))"


def run_query(db, criteria, *, return_members: bool = False):
    started = time.perf_counter()
    diagnosis = criteria.get('diagnosis', '44054006')
    drug = criteria.get('drug', 'metformin')
    lab = criteria.get('lab', '4548-4')
    threshold = criteria.get('threshold', 5.7)
    min_age = criteria.get('min_age', 18)

    drug_clause = f'(? IS NULL OR {DRUG_MATCH_SQL})'
    base_cte = f'''WITH first_drug AS (
      SELECT subject, min(start_date) AS first_date FROM medications
      WHERE {drug_clause}
      GROUP BY subject
    ), cohort AS (
      SELECT p.subject, f.first_date FROM patients p JOIN first_drug f USING(subject)
      WHERE (? IS NULL OR EXISTS (SELECT 1 FROM conditions c WHERE c.subject=p.subject AND c.code=?))
      AND date_diff('year', p.birth, f.first_date)
          - CASE WHEN strftime(f.first_date, '%m-%d') < strftime(p.birth, '%m-%d') THEN 1 ELSE 0 END >= ?
    )'''
    sql = base_cte + ''' SELECT count(DISTINCT c.subject) FROM cohort c
      WHERE (? IS NULL OR EXISTS (SELECT 1 FROM observations o WHERE o.subject=c.subject
        AND o.code=? AND o.numeric_value > CAST(? AS DECIMAL(38,20)) AND o.unit='%'
        AND o.event_date > c.first_date))'''

    bound = [drug, drug, drug, diagnosis, diagnosis, min_age, lab, lab, str(threshold)]
    raw = db.execute(sql, bound).fetchone()[0]
    out = {
        'raw_count': raw,
        **safe_count(raw),
        'elapsed_ms': round((time.perf_counter() - started) * 1000, 3),
        'definition': {
            'diagnosis': diagnosis,
            'drug': drug,
            'lab': lab,
            'threshold': threshold,
            'min_age': min_age,
            'relationship': 'lab calendar date strictly after first drug date',
            'unit': '%',
        },
        'sql': sql,
        'parameters': bound,
    }
    if return_members:
        member_sql = base_cte + ''' SELECT DISTINCT c.subject, c.first_date FROM cohort c
          WHERE (? IS NULL OR EXISTS (SELECT 1 FROM observations o WHERE o.subject=c.subject
            AND o.code=? AND o.numeric_value > CAST(? AS DECIMAL(38,20)) AND o.unit='%'
            AND o.event_date > c.first_date))'''
        rows = db.execute(member_sql, bound).fetchall()
        out['members'] = {r[0] for r in rows}
        out['first_dates'] = {r[0]: str(r[1]) for r in rows}
    return out
