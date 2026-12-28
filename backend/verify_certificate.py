"""Offline CLI to verify ClinicaVault research evidence certificates.

Usage:
    python -m backend.verify_certificate path/to/certificate.json
"""
import argparse
import json
import sys
from pathlib import Path

from .certificate import verify_certificate


def main() -> int:
    parser = argparse.ArgumentParser(description='Verify a ClinicaVault evidence certificate offline.')
    parser.add_argument('path', type=Path, help='Path to downloaded certificate JSON file.')
    args = parser.parse_args()
    try:
        cert = json.loads(args.path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({'valid': False, 'reason': f'Cannot read certificate: {exc}'}, indent=2))
        return 1
    result = verify_certificate(cert)
    print(json.dumps(result, indent=2))
    return 0 if result['valid'] else 1


if __name__ == '__main__':
    sys.exit(main())
