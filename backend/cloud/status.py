"""Read the deployed Cloud Run job and Scheduler configuration without running it."""
import json
import google.auth
from google.auth.transport.requests import AuthorizedSession


def main():
    credentials, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    session = AuthorizedSession(credentials)
    root = 'projects/deng-pc-components/locations/europe-west1'
    for label, url in (
        ('runner', f'https://run.googleapis.com/v2/{root}/jobs/deng-mediamarkt-daily'),
        ('schedule', f'https://cloudscheduler.googleapis.com/v1/{root}/jobs/deng-mediamarkt-0300'),
    ):
        response = session.get(url, timeout=30)
        response.raise_for_status()
        data = response.json()
        print(label, json.dumps({key: data[key] for key in ('name', 'state', 'schedule', 'timeZone', 'terminalCondition') if key in data}))


if __name__ == '__main__':
    main()
