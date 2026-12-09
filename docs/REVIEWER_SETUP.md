# Reviewer setup, execution and verification

## What is assessed

Production: automatically collected MediaMarkt HTML -> private GCS -> Cloud Run
validation/transformation -> BigQuery -> local frontend. The cloud project is
`deng-pc-components`, warehouse `deng_snapshot_20261130_120000` (EU).
The fixed daily selection has 19 active offers (2 GPU, 1 RAM, 16 SSD) and 4 retired
listings. The collection host must remain running and awake at 17:00 Zurich.
The instructor permits automated ingestion/orchestration in local Docker; manually
placing downloaded files in a folder is not the production ingestion path.

There are two review modes:

| Mode | Reads | Writes | Retailer requests |
| --- | --- | --- | --- |
| Frontend / warehouse verification | Production BigQuery, archive/status | None | None |
| Pipeline reproduction | Archived original GCS day; production reference dimensions | Dedicated `deng_review_hs26` dataset and `deng-pc-components-deng-review` bucket only | None by default; explicit `review-live` opts in |

Both modes use the separate `deng-reviewer-hs26` service account. The team sends
its key privately. It contains no team member's personal credentials, stays in
ignored `work/` and is mounted read-only. Its production permissions are read-only;
only the isolated review resources are writable. IAM access expires at 00:00
Europe/Zurich on 1 January 2027. No website login or personal Google sign-in is needed.

## 1. Clean checkout and setup

Prerequisites: Git, Docker Engine/Desktop with Compose v2, Make and internet access.
Use a POSIX shell on Linux/macOS or WSL. Host Python and Node are optional; all
commands below use containers. Docker must have capacity to build the Python and
Node images, and enough disk space for images plus the archived raw files if the
optional full backend regression suite is run. The raw archive was approximately
572 MB for the removed post-Midterm captures alone; reserve several GB overall.

```sh
git clone https://github.com/Happtomato/DENG-Project.git
cd DENG-Project
# Check out the exact assessed commit/tag supplied with the hand-in if needed.
cp .env.example .env
cp infra/pipeline-config.example.json infra/pipeline-config.json
cp frontend/.env.example frontend/.env.local
mkdir -p work
# Save the privately supplied reviewer cloud JSON at work/reviewer-cloud.json.
chmod 600 work/reviewer-cloud.json
make review-up
```

Open <http://localhost:3000>. Products, details, histories, analytics and `/report`
must load without a website login. The default product ordering puts all 19 active
daily offers before historical inventory. A missing/expired key is a configuration
failure, not an empty warehouse. To use a key elsewhere, export
`GOOGLE_REVIEW_CREDENTIALS_FILE=/absolute/path/to/reviewer-cloud.json`.

Port 3000 is the default frontend port; set `FRONTEND_PORT=3001` if it is occupied.
The local Prefect UI uses port 4200 (`PREFECT_PORT` can change the host port).
Do not start the legacy root `frontend` service: it belongs to the Midterm stack.

## 2. Read-only production verification

```sh
make verify
```

Expected: `products=223`, `offers=240`, `historical_points=3752`,
`tracked_mediamarkt=19`, `retired_mediamarkt=4`, `invalid_prices=0`,
`duplicates=0`, `orphan_observations=0`. Observed-price count is at least the
454-row verified 30 November baseline and may grow. Check `latest_tracked_capture`:
old timestamps indicate stale collection even if all schema/quality checks pass.
The dated [Final audit](FINAL_AUDIT.md) records actual checks and known downtime.

The runnable [BigQuery SQL](verification.sql) additionally checks selection by
category, observation dates, provenance and actual partition/clustering metadata.
Run it in the BigQuery editor using a permitted human identity, or via a BigQuery
client using the supplied service-account key; the SA is an application identity,
not a shared Google Console login.

## 3. Reproduce GCS -> transformation -> BigQuery and rerun

```sh
make review-pipeline
```

This builds the Python runtime and starts local Prefect. For independent review,
the transformation code runs in that local Docker container against real GCS and
BigQuery sandbox resources. Production executes the same transformation in Cloud
Run; the review key cannot invoke or modify that production job. The flow automatically:

1. Initializes reference tables in the isolated review dataset from production.
2. Reads the fixed `2026-11-30` manifest and original raw captures from GCS.
3. Writes identical raw objects to the separate review bucket with checksum checks.
4. Executes the same Prefect transformation, validation and transactional MERGE
   used in production, then executes it a second time.
5. Checks exact daily count, positive CHF prices, uniqueness and unchanged rerun metrics.

Expected final JSON: `project=deng-pc-components`, `dataset=deng_review_hs26`,
`day=2026-11-30`, `day_observations=19`, `safe_rerun=true`, `invalid_prices=0`,
`duplicates=0`. Total review observations may be greater than 19 after an optional
live run on another day. Repeating this command is safe and never clears tables.
The live production collector is separate and is not started by review commands.
Do not run two review writes concurrently: teams share the dedicated sandbox and
the daily lease will reject overlapping work. If a process is killed, its stale
lease expires after 30 minutes. In Prefect (<http://localhost:4200>) inspect the
review flow and its nested transformation tasks.

Optional live source check, using only the same fixed active listings and only
writing the review bucket/dataset:

```sh
# Explicitly set today's Europe/Zurich date. Example only; replace the date.
make review-live DAY=2026-12-07
```

This is optional because public source access can change by network or time.
Requests have at least five seconds spacing. 401/403/429/503 stops source requests;
removed/redirected listings are reported rather than silently reassigned. Partial
captures retain valid rows but fail visibly. Do not repeatedly retry an access block.
A public source failure must be classified separately from an archived replay failure.
Past days can only be replayed if their captures exist; today's price must never
be assigned to a missed historical day.

## 4. Automated tests (containerized)

```sh
make review-tests
```

Runs cloud failure/regression tests with mocked external calls, then Svelte/TypeScript
checks, lint and frontend integration tests against the running app. Image builds
also compile the production frontend. Cloud-status integration is enabled in the
container test service and uses the supplied viewer permissions.

Optional retained Midterm/backend regression tests:

```sh
make test
```

This first restores missing archived source fixtures from the checksum-verified GCS
migration manifest, builds the backend and starts local PostgreSQL, then runs the
backend suite and frontend checks. It may download hundreds of MB. Existing
modified fixture files are not overwritten; resolve any reported mismatch explicitly.
Tests use temporary schemas where implemented. Local database data stays in Docker
volumes. To examine the local snapshot, use the [Midterm guide](midterm/README.md).

An optional, separate SwissHardware adapter command is `make swiss-review` after
`docker compose build pipeline`. It fetches at most one item and never writes cloud
production. It is not a scheduled Final source or a mandatory passing review check:
the earlier source was blocked and its original collection window ended 9 December.
Offline fixtures remain the deterministic test route.

## 5. Evidence and shutdown

Save exact commands, logs, commit hash, environment versions and screenshots of
outputs, the frontend and Prefect. Keep credentials out of screenshots. Classify
failures as documentation, configuration, code, credential/cloud-permission or
environment-specific, and record expected versus actual output and rerun behaviour.

```sh
make stop
```

This stops services without deleting persistent volumes or cloud resources.
Never run a production `terraform destroy` or delete team buckets/datasets during
review. Sandbox outputs intentionally remain available for comparison.

## Questions a reviewer can answer from the repository

This uses the supplied Midterm review as a reproducibility checklist, not a
completed Final review or a promised grade. Use the actual Final rubric and
independently record Yes / Partly / No / Not tested.

| Review question | Command / location | Expected evidence |
| --- | --- | --- |
| Does the README start the services? | Section 1, then `docker compose -f frontend/compose.review.yaml ps` | Healthy frontend, HTTP 200, no website login or host Python/Node installation |
| Does ingestion produce queryable data? | `make review-pipeline`, `make verify`, `docs/verification.sql` | Original captures read from GCS; 19 fixed-day sandbox prices; documented production quality/counts |
| Is the workflow orchestrated and scheduled? | Review flow in local Prefect; `make status`; dated source-schedule evidence | Completed review flow; source `0 17 * * *`, fallback `10 17 * * *`, both Europe/Zurich |
| Are schedule times consistent? | README, Terraform and source-schedule evidence | 17:00 is collection; 17:10 is source-free processing. UTC is one hour behind Zurich in December; timezone configuration handles DST |
| Is a finished job shown as finished? | Prefect flow state and `/pipelines` execution list | Completed/Failed is terminal; a READY deployment or running scheduler service does not itself prove a completed job |
| Does rerun/backfill work without deleting volumes? | Repeat `make review-pipeline` | Actual transform twice; fixed-day count stays 19, zero duplicates, no `down -v` needed |
| Does a useful transformation run? | Nested publish task, data model and final replay JSON | Identity/scope/day/price checks and BigQuery MERGE support trustworthy per-offer price analysis |
| Are test dependencies included? | `make review-tests`, `make test` | Containerized cloud/Node/backend checks; no undocumented host pandas/Python/Node setup |
| Can SQL results be checked without a specific IDE? | `make verify` and `make review-pipeline` JSON | Plain terminal counts and statuses; no dependence on an IDE rendering an SQL table |
| Are architecture, evolution and limitations present? | `FINAL_CLOUD.md`, `DATA_MODEL.md`, `FINAL_AUDIT.md`, retained v0.1/v0.2 | Complete source/cloud boundary, table grains and honest downtime/access limits |
| Are cloud resources and credentials protected? | Terraform and access docs | Explicit DENG project; production read-only review access, separate writable sandbox, key/state excluded from Git |

### Diagnosing a failed step

- A frontend HTTP 500 is not an empty warehouse. Inspect
  `docker compose -f frontend/compose.review.yaml logs --tail 80 frontend` and
  `make verify` for a missing/expired key, wrong dataset or denied IAM permission.
- Wait for image builds and Compose health checks before assessing an API request.
  Prefect server stays running by design; the individual flow must finish.
- A failed source-free fallback can mean today's manifest is missing. The recorded
  1–6 December failures followed missing local collection; they were not zero prices.
- A fixed archived day and today's live capture have different scopes. Historical
  gaps cannot be backfilled using today's price, and production totals can grow.
- Classify documentation, configuration, code, credential/cloud-permission and
  environment failures separately. Save exact commands, expected/actual values and
  logs; do not delete production data to repair a failed check.

## Owner-only operation and key lifecycle

The collection service needs the team's separate private ADC with warehouse read,
raw-bucket write and Cloud Run execution permissions. The reviewer key cannot
write production or invoke the production job. Keep the source host awake:

```sh
make local-source-up
# One explicit collection now, with owner credentials (not a historical backfill):
export GOOGLE_ADC_FILE="$HOME/.config/gcloud/application_default_credentials.json"
GOOGLE_REVIEW_CREDENTIALS_FILE="$GOOGLE_ADC_FILE" docker compose -f compose.cloud.yaml run --rm daily python -m backend.cloud.daily --config /run/deng/pipeline-config.json --capture-source
```

The source flow uploads a manifest and invokes source-free Cloud Run processing.
An independent Cloud Scheduler job processes the day's manifest at 17:10 Zurich.
A missing current-day manifest fails explicitly; it never reuses yesterday's data.
Terraform manages resources and expiry in `infra/`. Keys are created outside
Terraform so private key material is never stored in state:

```sh
python -m backend.cloud.reviewer_credentials create
python -m backend.cloud.reviewer_credentials revoke
```

Use an owner Python environment with cloud dependencies and personal ADC for these
owner-only commands. Revocation invalidates every shared copy of that key. Configure
a new dedicated runtime identity for any later private-server deployment.
