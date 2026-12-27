"""Isolated synthetic sandbox that replays the real persistent disclosure guard.

Uses only fixed synthetic IDs inside a short-lived temporary directory. Never
reads or writes the real clinical DuckDB database, pseudonym key, or ledger.
"""
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from typing import Literal

from .core import MIN_COHORT
from .disclosure import approve_release

ScenarioId = Literal[
    'query_a',
    'query_b_overlap',
    'query_c_complement',
    'query_d_reimport_drop1',
    'query_e_repeat_a',
]

_POPULATION = {f'syn-{i:02d}' for i in range(1, 25)}

SCENARIOS: dict[str, dict] = {
    'query_a': {
        'label': 'Query A · 12 adults',
        'version': 'synthetic-v1',
        'description': 'Releases 12 of 24 synthetic people (passes k ≥ 10).',
        'cohort': {f'syn-{i:02d}' for i in range(1, 13)},
    },
    'query_b_overlap': {
        'label': 'Query B · 11 overlapping',
        'version': 'synthetic-v1',
        'description': 'Drops 1 person from Query A (12 − 11 = 1 singleton).',
        'cohort': {f'syn-{i:02d}' for i in range(1, 12)},
    },
    'query_c_complement': {
        'label': 'Complement · 23 of 24',
        'version': 'synthetic-v1',
        'description': 'Leaves exactly 1 person outside the cohort (24 − 23 = 1).',
        'cohort': {f'syn-{i:02d}' for i in range(1, 24)},
    },
    'query_d_reimport_drop1': {
        'label': 'Re-import v2 · minus 1',
        'version': 'synthetic-v2',
        'description': 'Replays 11 people under a brand-new dataset version.',
        'cohort': {f'syn-{i:02d}' for i in range(1, 12)},
    },
    'query_e_repeat_a': {
        'label': 'Repeat Query A · 12',
        'version': 'synthetic-v1',
        'description': 'Repeats the exact same 12-person cohort (no new split).',
        'cohort': {f'syn-{i:02d}' for i in range(1, 13)},
    },
}


def _read_group_sizes(ledger_path: Path) -> list[int]:
    if not ledger_path.exists():
        return [len(_POPULATION)]
    with closing(sqlite3.connect(ledger_path, timeout=10)) as conn:
        row = conn.execute('SELECT document FROM global_partition WHERE id=1').fetchone()
    if not row:
        return [len(_POPULATION)]
    groups = json.loads(row[0])
    return sorted((len(g) for g in groups), reverse=True)


def _preview_split(ledger_path: Path, cohort: set[str]) -> list[int]:
    if not ledger_path.exists():
        groups = [set(_POPULATION)]
    else:
        with closing(sqlite3.connect(ledger_path, timeout=10)) as conn:
            row = conn.execute('SELECT document FROM global_partition WHERE id=1').fetchone()
        groups = [set(g) for g in json.loads(row[0])] if row else [set(_POPULATION)]
    parts: list[int] = []
    for g in groups:
        for p in (g & cohort, g - cohort):
            if p:
                parts.append(len(p))
    return sorted(parts, reverse=True)


def run_sandbox_step(history: list[ScenarioId], action: ScenarioId) -> dict:
    """Replay approved history on a fresh temp ledger, then evaluate action."""
    if action not in SCENARIOS:
        raise ValueError('Unknown sandbox scenario.')

    with tempfile.TemporaryDirectory(prefix='cv-guard-sandbox-') as tmp:
        ledger = Path(tmp) / 'sandbox.sqlite'
        applied_history: list[str] = []

        for step in history:
            spec = SCENARIOS[step]
            if approve_release(ledger, spec['version'], _POPULATION, spec['cohort']):
                applied_history.append(step)

        before_sizes = _read_group_sizes(ledger)
        spec = SCENARIOS[action]
        cohort = spec['cohort']
        preview = _preview_split(ledger, cohort)
        approved = approve_release(ledger, spec['version'], _POPULATION, cohort)
        after_sizes = _read_group_sizes(ledger)

        if approved:
            applied_history.append(action)

        return {
            'action': action,
            'label': spec['label'],
            'version': spec['version'],
            'description': spec['description'],
            'population_size': len(_POPULATION),
            'cohort_size': len(cohort),
            'minimum_cohort': MIN_COHORT,
            'approved': approved,
            'released_count': len(cohort) if approved else None,
            'reason': (
                'Approved — all resulting membership classes have at least 10 people.'
                if approved
                else 'Blocked by persistent partition guard — would create a nonempty group smaller than 10.'
            ),
            'before_groups': before_sizes,
            'candidate_groups': preview,
            'after_groups': after_sizes,
            'history': applied_history,
        }
