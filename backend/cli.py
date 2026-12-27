import argparse
import json
from pathlib import Path
from .pipeline import ingest


def main():
    parser = argparse.ArgumentParser(description='Ingest a compatible local clinical folder; emits aggregate accounting only.')
    parser.add_argument('--data-dir', required=True, type=Path)
    parser.add_argument('--state-dir', default='data/state', type=Path)
    args = parser.parse_args()
    report = ingest(args.data_dir, args.state_dir)
    print(json.dumps({k: report[k] for k in ['dataset_version', 'tables', 'reference_matches', 'elapsed_seconds', 'published']}, indent=2))


if __name__ == '__main__':
    main()
