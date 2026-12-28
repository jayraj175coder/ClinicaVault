"""Scalability & performance benchmark for ClinicaVault.

Measures real wall-clock ingestion time, rows/sec, peak Python memory,
accepted/rejected accounting, repeated query latency (median & p95),
Layer 2 verification overhead, and privacy-guard overhead on:
  - The organizer-supplied official dataset (1,891,032 rows, optional)
  - Generated compatible synthetic stress fixtures (~1M, ~3M, ~5M rows)

Never modifies data/state/clinical.duckdb or data/state/disclosure.sqlite.
"""
import argparse
import csv
import json
import os
import platform
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb


def _peak_rss_mb() -> float:
    """Zero-overhead OS peak working set (RSS) including native DuckDB buffers."""
    try:
        if os.name == 'nt':
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ('cb', wintypes.DWORD),
                    ('PageFaultCount', wintypes.DWORD),
                    ('PeakWorkingSetSize', ctypes.c_size_t),
                    ('WorkingSetSize', ctypes.c_size_t),
                    ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                    ('PagefileUsage', ctypes.c_size_t),
                    ('PeakPagefileUsage', ctypes.c_size_t),
                ]

            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(counters)
            kernel32 = ctypes.windll.kernel32
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            psapi = ctypes.windll.psapi
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), wintypes.DWORD]
            psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
            handle = kernel32.GetCurrentProcess()
            if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return round(counters.PeakWorkingSetSize / (1024 * 1024), 2)
        else:
            import resource
            usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            return round((usage / (1024 * 1024)) if sys.platform == 'darwin' else (usage / 1024), 2)
    except Exception:
        pass
    return 0.0

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.disclosure import approve_release
from backend.pipeline import ingest
from backend.reference import verify_query_members
from backend.research import run_query


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(s) - 1)
    return round(s[f] + (s[c] - s[f]) * (k - f), 3)


def generate_synthetic_fixture(folder: Path, total_target: int) -> None:
    """Fast stream generator producing compatible 4-CSV clinical fixtures."""
    folder.mkdir(parents=True, exist_ok=True)
    n_patients = max(200, min(10_000, total_target // 400))
    n_conds = n_patients * 2
    n_meds = n_patients * 10
    n_obs = max(100, total_target - n_patients - n_conds - n_meds)

    with (folder / 'patients.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['Id', 'BIRTHDATE'])
        w.writerows((f'syn-{i}', '1980-06-15') for i in range(n_patients))

    with (folder / 'conditions.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['PATIENT', 'START', 'STOP', 'CODE'])
        w.writerows((f'syn-{i % n_patients}', '2020-01-01', '', '44054006' if i % 2 == 0 else '15777000') for i in range(n_conds))

    with (folder / 'medications.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['PATIENT', 'START', 'STOP', 'CODE', 'DESCRIPTION'])
        w.writerows(
            (f'syn-{i % n_patients}', f'2020-01-{(i % 28) + 1:02d}', '', '860975', '24 HR Metformin hydrochloride 500 MG')
            for i in range(n_meds)
        )

    with (folder / 'observations.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['PATIENT', 'DATE', 'CODE', 'VALUE', 'UNITS', 'TYPE'])
        # Batch write for speed; inject ~1% wrong-unit HbA1c rows to exercise rejection path.
        chunk = []
        for i in range(n_obs):
            pid = f'syn-{i % n_patients}'
            day = f'2021-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}'
            if i % 100 == 0:
                chunk.append((pid, day, '4548-4', '42', 'mmol/mol', 'numeric'))
            else:
                chunk.append((pid, day, '4548-4', '6.1' if i % 3 == 0 else '5.4', '%', 'numeric'))
            if len(chunk) >= 50_000:
                w.writerows(chunk)
                chunk.clear()
        if chunk:
            w.writerows(chunk)


def benchmark_folder(label: str, folder: Path, repeats: int = 5) -> dict:
    with tempfile.TemporaryDirectory(prefix='cv-bench-state-') as state_tmp:
        state = Path(state_tmp)
        t0 = time.perf_counter()
        report = ingest(folder, state, dry_run=False)
        wall_s = round(time.perf_counter() - t0, 3)
        peak_mb = _peak_rss_mb()

        total_in = sum(t['input'] for t in report['tables'].values())
        total_acc = sum(t['accepted'] for t in report['tables'].values())
        total_rej = sum(t['rejected'] for t in report['tables'].values())
        total_dup = sum(t['duplicates'] for t in report['tables'].values())

        sql_ms: list[float] = []
        verify_ms: list[float] = []
        privacy_ms: list[float] = []
        db_path = state / 'clinical.duckdb'
        ledger_path = state / 'bench-disclosure.sqlite'

        with duckdb.connect(str(db_path), read_only=True) as db:
            population = {r[0] for r in db.execute('SELECT subject FROM patients').fetchall()}
            criteria = {'mode': 'official', 'diagnosis': '44054006', 'drug': 'metformin', 'lab': '4548-4', 'threshold': '5.7', 'min_age': 18}
            # Warm-up query
            warm = run_query(db, criteria, return_members=True)
            cohort = warm['members']
            for i in range(repeats):
                q = run_query(db, criteria, return_members=True)
                sql_ms.append(q['elapsed_ms'])
                ok, v_ms = verify_query_members(db, 'official', criteria, q['members'])
                assert ok, 'Layer 2 verification failed during benchmark'
                verify_ms.append(v_ms)
                p0 = time.perf_counter()
                approve_release(ledger_path, f'bench-v1', population, cohort)
                privacy_ms.append(round((time.perf_counter() - p0) * 1000, 3))

        return {
            'label': label,
            'total_rows': total_in,
            'accepted_rows': total_acc,
            'rejected_rows': total_rej,
            'duplicate_rows': total_dup,
            'unit_conversions': report.get('unit_conversions', 0),
            'ingest_wall_seconds': wall_s,
            'rows_per_second': round(total_in / wall_s, 1) if wall_s > 0 else 0.0,
            'peak_python_memory_mb': peak_mb,
            'layer1_raw_csv_ms': report['layer1_verification']['raw_csv_ms'],
            'layer1_sql_check_ms': report['layer1_verification']['sql_check_ms'],
            'query_repeats': repeats,
            'query_sql_median_ms': round(statistics.median(sql_ms), 3),
            'query_sql_p95_ms': _percentile(sql_ms, 95),
            'layer2_verify_median_ms': round(statistics.median(verify_ms), 3),
            'privacy_guard_median_ms': round(statistics.median(privacy_ms), 3),
            'reference_matches': report['reference_matches'],
        }


def main():
    parser = argparse.ArgumentParser(description='Run ClinicaVault scalability benchmarks.')
    parser.add_argument('--sizes', nargs='*', type=int, default=[1_000_000, 3_000_000, 5_000_000])
    parser.add_argument('--official-dir', type=Path, default=None)
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--output', type=Path, default=ROOT / 'docs' / 'benchmarks.json')
    args = parser.parse_args()

    runs = []
    if args.official_dir and args.official_dir.is_dir():
        print(f'Benchmarking official dataset: {args.official_dir}', flush=True)
        runs.append(benchmark_folder('official-1.89M', args.official_dir, repeats=args.repeats))
        print(json.dumps(runs[-1], indent=2), flush=True)

    for size in args.sizes:
        label = f'synthetic-{size // 1_000_000}M' if size >= 1_000_000 else f'synthetic-{size}'
        print(f'Generating and benchmarking {label} ({size:,} rows)...', flush=True)
        with tempfile.TemporaryDirectory(prefix='cv-bench-data-') as data_tmp:
            folder = Path(data_tmp)
            generate_synthetic_fixture(folder, size)
            runs.append(benchmark_folder(label, folder, repeats=args.repeats))
            print(json.dumps(runs[-1], indent=2), flush=True)

    payload = {
        'generated_at_utc': datetime.now(timezone.utc).isoformat(),
        'environment': {
            'os': platform.platform(),
            'cpu_count': os.cpu_count(),
            'python': platform.python_version(),
            'duckdb': duckdb.__version__,
        },
        'methodology': (
            'Isolated temp state directory per run; OS PeakWorkingSetSize / ru_maxrss measures '
            'total process peak RSS (including native DuckDB buffers) with zero tracing overhead. '
            'Official dataset uses organizer-supplied synthetic Coherent CSVs; stress tiers (1M/3M/5M) '
            'are generated synthetic fixtures with ~1% wrong-unit HbA1c rejections. Query latency is '
            'measured across repeated runs after 1 warm-up query.'
        ),
        'runs': runs,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2), encoding='utf-8')
    print(f'Saved benchmark results to {args.output}', flush=True)


if __name__ == '__main__':
    main()
