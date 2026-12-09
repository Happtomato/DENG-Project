"""Restore the migration's source fixtures for reproducibility; never overwrite changed files."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from google.cloud import storage

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, help='gs://bucket/migration/snapshot/manifest.json')
    parser.add_argument('--sources-only', action='store_true', help='Restore raw/debug fixtures only; leave current catalogs and config untouched')
    args = parser.parse_args()
    if not args.manifest.startswith('gs://'):
        raise ValueError('Expected a GCS manifest URI')
    bucket_name, name = args.manifest[5:].split('/', 1)
    bucket = storage.Client(project='deng-pc-components').bucket(bucket_name)
    manifest = json.loads(bucket.blob(name).download_as_bytes())
    entries = [entry for entry in manifest['files'] if not args.sources_only
               or entry['path'].startswith(('data/raw/', 'data/debug/'))]
    def restore(entry):
        target = (ROOT / entry['path']).resolve()
        if not target.is_relative_to(ROOT / 'data'):
            raise ValueError('Manifest target is outside data/')
        if target.exists():
            if hashlib.sha256(target.read_bytes()).hexdigest() != entry['sha256']:
                raise ValueError(f'Existing file differs; resolve manually: {target.relative_to(ROOT)}')
            return 0
        prefix = f'gs://{bucket_name}/'
        if not entry['uri'].startswith(prefix):
            raise ValueError('Unexpected archive bucket')
        content = bucket.blob(entry['uri'][len(prefix):]).download_as_bytes()
        if hashlib.sha256(content).hexdigest() != entry['sha256']:
            raise ValueError('Archive checksum mismatch')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return 1
    with ThreadPoolExecutor(max_workers=4) as executor:
        restored = sum(executor.map(restore, entries))
    print(f'Verified {len(entries)} archive files; restored {restored}')


if __name__ == '__main__':
    main()
