"""Persistent disclosure guard spanning publications with a stable subject key.

A successful exact count refines cumulative membership classes over every
previously seen subject. Historical classes survive reimports and process
restarts. New subjects enter a separate class so cohort changes involving fewer
than ten are refused.

Fail-closed design: corrupted or malformed ledger state refuses releases rather
than resetting disclosure history.

Known limitations (cannot be solved by partition tracking alone):
- External knowledge held by an analyst or linked public registries.
- Colluding researcher identities across independent stores or key resets.
- Operational key/ledger loss, rollback, denial-signal inference, and timing.
- Does not claim complete anonymity or differential privacy.
"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from .core import MIN_COHORT


def _validate_groups(raw_groups) -> list[set[str]]:
    if not isinstance(raw_groups, list):
        raise ValueError('Ledger partition must be a list')
    groups: list[set[str]] = []
    seen: set[str] = set()
    for entry in raw_groups:
        if not isinstance(entry, list) or not all(isinstance(x, str) for x in entry):
            raise ValueError('Ledger partition entry invalid')
        g = set(entry)
        if not g:
            raise ValueError('Ledger contains empty group')
        if seen & g:
            raise ValueError('Ledger groups must be disjoint')
        seen |= g
        groups.append(g)
    return groups


def approve_release(path, version, population, cohort):
    if len(cohort) < MIN_COHORT or not cohort <= population:
        return False
    try:
        with closing(sqlite3.connect(Path(path), timeout=15, isolation_level=None)) as conn:
            conn.execute('CREATE TABLE IF NOT EXISTS partitions (version TEXT PRIMARY KEY, document TEXT NOT NULL)')
            conn.execute('CREATE TABLE IF NOT EXISTS global_partition (id INTEGER PRIMARY KEY CHECK(id=1), document TEXT NOT NULL)')
            conn.execute('BEGIN IMMEDIATE')
            row = conn.execute('SELECT document FROM global_partition WHERE id=1').fetchone()
            if row:
                groups = _validate_groups(json.loads(row[0]))
            else:
                # Migrate older per-version partitions, preserving every known split.
                groups = []
                for (document,) in conn.execute('SELECT document FROM partitions'):
                    historical = _validate_groups(json.loads(document))
                    known = set().union(*groups) if groups else set()
                    for group in historical:
                        groups = [part for existing in groups for part in (existing & group, existing - group) if part]
                        if group - known:
                            groups.append(group - known)
            known = set().union(*groups) if groups else set()
            if population - known:
                groups.append(population - known)
            updated = []
            for group in groups:
                for part in (group & cohort, group - cohort):
                    if 0 < len(part) < MIN_COHORT:
                        conn.rollback()
                        return False
                    if part:
                        updated.append(sorted(part))
            conn.execute('INSERT OR REPLACE INTO global_partition VALUES (1, ?)', (json.dumps(updated),))
            conn.commit()
            return True
    except (sqlite3.Error, json.JSONDecodeError, ValueError, TypeError):
        # Fail closed on ledger corruption or lock failure; never wipe history.
        return False
