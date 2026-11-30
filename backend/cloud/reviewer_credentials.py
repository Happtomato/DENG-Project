"""Owner-only creation/revocation of the dedicated reviewer service-account key."""
import argparse
import base64
import json
import os
from pathlib import Path
import google.auth
from google.auth.transport.requests import AuthorizedSession

ACCOUNT = 'deng-reviewer-hs26@deng-pc-components.iam.gserviceaccount.com'
ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['create', 'revoke'])
    parser.add_argument('--file', type=Path, default=ROOT / 'work/reviewer-cloud.json')
    args = parser.parse_args()
    if args.command == 'create' and args.file.exists():
        raise SystemExit('The reviewer key file already exists; revoke it before rotating.')
    credentials, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    session = AuthorizedSession(credentials)
    root = 'https://iam.googleapis.com/v1/projects/-/serviceAccounts/' + ACCOUNT + '/keys'
    if args.command == 'create':
        response = session.post(root, json={'privateKeyType': 'TYPE_GOOGLE_CREDENTIALS_FILE',
                                           'keyAlgorithm': 'KEY_ALG_RSA_2048'}, timeout=60)
        response.raise_for_status()
        result = response.json()
        content = base64.b64decode(result['privateKeyData'])
        if json.loads(content)['client_email'] != ACCOUNT:
            raise RuntimeError('Unexpected service-account identity in key response')
        try:
            args.file.parent.mkdir(parents=True, exist_ok=True)
            descriptor = os.open(args.file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, 'wb') as handle:
                handle.write(content)
        except Exception:
            session.delete('https://iam.googleapis.com/v1/' + result['name'], timeout=60).raise_for_status()
            raise
        print('Dedicated reviewer credential saved privately:', args.file)
    else:
        content = json.loads(args.file.read_text())
        if content['client_email'] != ACCOUNT:
            raise ValueError('Refusing to revoke a different service account')
        response = session.delete(root + '/' + content['private_key_id'], timeout=60)
        response.raise_for_status()
        args.file.unlink()
        print('Reviewer key revoked and local copy removed.')


if __name__ == '__main__':
    main()
