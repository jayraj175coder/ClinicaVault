"""Persistent disclosure guard spanning publications with a stable subject key.
A successful exact count refines membership classes over every previously seen
subject. Historical classes survive reimports and process restarts. New subjects
enter a separate class so cohort changes involving fewer than ten are refused.
The policy addresses exact released counts, not denial or timing side channels.
"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from .core import MIN_COHORT


def approve_release(path, version, population, cohort):
    if len(cohort) < MIN_COHORT or not cohort <= population:
        return False
    with closing(sqlite3.connect(Path(path), timeout=15, isolation_level=None)) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS partitions (version TEXT PRIMARY KEY, document TEXT NOT NULL)')
        conn.execute('CREATE TABLE IF NOT EXISTS global_partition (id INTEGER PRIMARY KEY CHECK(id=1), document TEXT NOT NULL)')
        conn.execute('BEGIN IMMEDIATE')
        row = conn.execute('SELECT document FROM global_partition WHERE id=1').fetchone()
        if row:
            groups = [set(g) for g in json.loads(row[0])]
        else:
            # Migrate older per-version partitions, preserving every known split.
            groups = []
            for (document,) in conn.execute('SELECT document FROM partitions'):
                historical = [set(g) for g in json.loads(document)]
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
