"""Record non-identifying evidence from the real published store and API."""
import json
from datetime import datetime, timezone
from pathlib import Path
from fastapi.testclient import TestClient
from backend.api import app, metadata
from backend.lab import run_lab


def main():
    client = TestClient(app)
    report = metadata()
    result = client.post('/api/research', json={}).json()
    laboratory = run_lab()
    evidence = {
        'verified_at_utc': datetime.now(timezone.utc).isoformat(),
        'dataset_version': report['dataset_version'],
        'rule_version': report['rule_version'],
        'pipeline_elapsed_seconds': report['elapsed_seconds'],
        'tables': report['tables'],
        'accounting_valid': all(t['input'] == t['accepted'] + t['rejected'] + t['duplicates'] for t in report['tables'].values()),
        'independent_reference_matches': report['reference_matches'],
        'official_result': result,
        'lab': laboratory,
        'human_verification': 'Not performed',
    }
    assert evidence['accounting_valid']
    assert result['reference_matches']
    assert laboratory['passed'] == laboratory['total']
    Path('docs/verification.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    Path('docs/research-evidence.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({'accounting_valid': True, 'research_count': result['count'], 'reference_matches': True, 'lab_passed': laboratory['passed'], 'lab_total': laboratory['total']}))


if __name__ == '__main__':
    main()
