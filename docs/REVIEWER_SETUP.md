# Reviewer setup, execution and verification

## Tested architecture and access

Frontend server → BigQuery warehouse `deng-pc-components.deng_snapshot_20261130_120000`.
The frontend lists all imported sources and their historical observations.
The daily selection is separate: 19 active MediaMarkt offers. Four retired
URLs remain in the tracking table for historical evidence.
GCS stores original source files and new captures. PostgreSQL is the retained
local backup and optional local test environment.

The instructor clarified that automatic collection and orchestration can run
in local Docker, including intermediate downloads before GCS upload. The
production collector retrieves MediaMarkt pages automatically and does not
depend on a person downloading and placing files in a folder beforehand.
Cloud storage, transformation and BigQuery checks still apply as documented.

## Dedicated reviewer cloud identity

The website has no login. Its server uses the separate service account
`deng-reviewer-hs26@deng-pc-components.iam.gserviceaccount.com` to read cloud data.
The team supplies its dedicated key through a private channel. This key belongs
to the temporary reviewer identity and does not contain a team member's personal
ADC credentials. Keep it out of Git and never send it to the browser.

The identity can run BigQuery queries, read the project warehouse and GCS archive,
and view the Cloud Run/Scheduler status. It cannot change production data,
create cloud resources or start the collection jobs. Its IAM access expires after
31 December 2026, at 00:00 Europe/Zurich on 1 January 2027. The date matches the
course's final peer-review deadline. Owner-only source collection continues to
use the team's private credentials and the existing runtime identity.

## Clean checkout and frontend

Prerequisites: Git and Docker Compose. Node 24/npm is needed only when running
frontend checks outside Docker. Use the assessed release tag or commit.

```sh
git clone https://github.com/Happtomato/DENG-Project.git
cd DENG-Project
cp .env.example .env
cp infra/pipeline-config.example.json infra/pipeline-config.json
cp frontend/.env.example frontend/.env.local
mkdir -p work
# Place the separately supplied reviewer cloud JSON at:
# work/reviewer-cloud.json
chmod 600 work/reviewer-cloud.json
make review-up
```

Open http://localhost:3000. The server mounts the key read-only. No personal
Google sign-in or browser login is required. Use `GOOGLE_REVIEW_CREDENTIALS_FILE`
with an absolute path if the dedicated key is stored elsewhere.

For Node development, run `npm ci` from `frontend/`, set
`GOOGLE_APPLICATION_CREDENTIALS` to the absolute reviewer-key path, then run
`npm run dev`. Product lists, details, histories and analytics must load.
A missing or expired cloud key is a configuration/credential failure and must
not be interpreted as an empty warehouse.

## Read-only verification and tests

```sh
# Build the cloud runtime, but do not start its scheduler for a read-only review.
docker compose -f compose.cloud.yaml build
# No retailer HTTP requests in this warehouse check.
docker compose -f compose.cloud.yaml run --rm --no-deps daily python -m backend.cloud.verify_warehouse --config /run/deng/pipeline-config.json
# Failure regression checks use mocked cloud/source calls.
docker compose -f compose.cloud.yaml run --rm --no-deps daily python -m unittest discover -s backend/cloud/tests -v
# Type check, lint and production frontend compilation.
cd frontend
npm run check
npm run lint
npm run build
# Existing frontend tests; the app must be running at the URL below.
DASHBOARD_TEST_URL=http://127.0.0.1:3000 npm run test:integration
cd ..
```

At migration, the snapshot contained 223 products, 240 offers, 435 observed
prices and 3,752 historical change points. Daily captures may increase price
counts. Verification requires zero invalid prices and duplicate observations,
and exactly the fixed selection being tracked. Inspect timestamps as well as
counts. Unknown stock status remains unknown, and price-history gaps remain gaps.
The Toppreise tables are included, even when empty in the migrated database.
The pipeline-status test is opt-in with `REVIEW_WITH_CLOUD_STATUS=true`; it
checks the deployed Cloud Run job and enabled source-free Scheduler state. It requires
permission to view those resources. Other tests need only warehouse read access.

## Explicit cloud pipeline and replay

The supplied reviewer identity is deliberately read-only. It supports the
frontend, warehouse verification, archived-source restoration and mocked cloud
regression tests below. Backend/PostgreSQL tests run locally in temporary schemas.
A live write/replay test requires the owner's separate write-capable identity;
the reviewer key cannot change the production warehouse.

For a live demonstration, the owner can run these commands with their private
ADC file explicitly selected for the utility container:

```sh
# Owner credentials stay on the owner's machine.
export GOOGLE_REVIEW_CREDENTIALS_FILE="$GOOGLE_ADC_FILE"
# Local source collection followed by cloud processing.
docker compose -f compose.cloud.yaml run --rm --no-deps daily python -m backend.cloud.daily --config /run/deng/pipeline-config.json --capture-source
# Source-free replay of an already captured day.
docker compose -f compose.cloud.yaml run --rm --no-deps daily python -m backend.cloud.daily --config /run/deng/pipeline-config.json --replay-day YYYY-MM-DD
```

A source URL may be removed or redirect to a different SKU. This is reported as
a partial/failed run and never mapped silently to another product. Successful
captures are retained and can be loaded independently. 401/403/429/503 stops
further retailer requests. A normal day has at least five seconds between
requests and requests only selected MediaMarkt product pages and robots.txt.

Cloud Run and Cloud Scheduler are provisioned with Terraform. A direct product
probe returned HTTP 403, so collection remains local at 03:00 Zurich. The local
collector uploads raw data and a completed manifest, then invokes source-free
Cloud Run processing. Scheduler repeats source-free processing at 03:10.
Starting the reviewer frontend does not start collection. See FINAL_CLOUD.md.

## Optional SwissHardware test, executed separately

This is a manual source-adapter test. It is outside the MediaMarkt scheduler.
The public source may change behaviour; a 403/429 stops the test. The earlier
written collection window ends on 9 December 2026.

```sh
cp .env.example .env
# Set local POSTGRES_DB/USER/PASSWORD if testing local imports.
docker compose build pipeline
# Fetch at most one selected SwissHardware product, five seconds between requests.
make swiss-review
```

This command saves URL, capture timestamp and HTML locally. Inspect its JSON
report and `data/raw/swisshardware/products/YYYY-MM-DD/`. It does not write the
production warehouse or register a recurring SwissHardware job.

For offline backend regression tests, restore the archived source fixtures first
if they are absent from your checkout:

```sh
docker compose -f compose.cloud.yaml run --rm --no-deps -v "$PWD/data:/workspace/data" daily python -m backend.cloud.restore_archive --manifest gs://deng-pc-components-deng-raw/migration/20261130_120000/manifest.json
docker compose build pipeline
docker compose up -d postgres db_init
docker compose run --rm --no-deps pipeline python -m unittest discover -s backend/tests -q
```

Database tests use their own temporary schemas where implemented. Save logs
and exact commands, environment versions and the reviewed commit. Screenshots
should show the URL, visible results and timestamps without credential values.
Classify failures as documentation, configuration, code, credentials/cloud
permissions or environment-specific. Record expected versus actual output and
whether rerunning changes the result. Use the rubric and required filename from
the course when reviewing your two assigned repositories. Final peer reviews
are due 31 December 2026. The project repository submission remains due
10 December 2026 at 20:00 Europe/Zurich.


## Team source service

The team keeps the source-only scheduler running with:

```sh
make local-source-up
```

It schedules 03:00 Europe/Zurich and invokes Cloud Run after upload. It needs ADC
for BigQuery selection reads, GCS writes and Cloud Run execution with overrides.
Cloud Scheduler's attached identity only invokes the source-free job. The source
service is deliberately separate from `make review-up` and normal review tests.
A missing current-day manifest fails cloud processing explicitly rather than
reusing yesterday's observations.


## Owner-only key lifecycle

Terraform manages the dedicated account and time-limited IAM permissions in
`infra/reviewer.tf`. The private key is created outside Terraform so that it is
not stored in Terraform state. The key file is kept in ignored `work/`.
An owner with personal ADC configured creates or revokes it with:

```sh
python -m backend.cloud.reviewer_credentials create
python -m backend.cloud.reviewer_credentials revoke
```

Revocation disables that key for all copies. After revocation, any reviewer
instance using it loses cloud access. Create a fresh key only when rotating the
review credential. On the team's later private server, configure its own runtime
identity rather than retaining the temporary review identity.
