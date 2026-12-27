import argparse
import json
from pathlib import Path
from .pipeline import ingest


def main():
    parser = argparse.ArgumentParser(description='Ingest a compatible local clinical folder; emits aggregate accounting only.')
    parser.add_argument('--data-dir', required=True, type=Path)
    parser.add_argument('--state-dir', default='data/state', type=Path)
    parser.add_argument('--shift-dates', action='store_true', help='Apply deterministic per-patient 4-year-multiple (1,461-day) date shift across all four tables.')
    parser.add_argument('--dry-run', action='store_true', help='Validate headers, normalization, accounting, and reference match without replacing clinical.duckdb.')
    args = parser.parse_args()
    report = ingest(args.data_dir, args.state_dir, shift_dates=args.shift_dates, dry_run=args.dry_run)
    print(json.dumps({k: report[k] for k in ['dataset_version', 'tables', 'reference_matches', 'date_shifted', 'dry_run', 'elapsed_seconds', 'published']}, indent=2))


if __name__ == '__main__':
    main()
