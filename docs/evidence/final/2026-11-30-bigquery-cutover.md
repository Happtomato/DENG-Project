> Access-model update: the website login described in this earlier check was
> subsequently removed. The frontend now uses the dedicated temporary read-only
> cloud account recorded in `2026-11-30-reviewer-access.json`.

# BigQuery cutover verified on 30 November 2026

Project: `deng-pc-components` (897052231351).
Warehouse: `deng_snapshot_20261130_120000`, EU.
Raw archive: `gs://deng-pc-components-deng-raw/migration/20261130_120000/`.

A repeatable-read PostgreSQL export captured all available public tables and the
hardware_prices view at one logical instant. Seventeen warehouse tables, including
empty Toppreise tables, were loaded through GCS. All source and target row counts
matched. Before the migration, a local pg_dump backup was saved under
`work/migration/postgres-before-bigquery.dump`. The GCS archive contains 1,407
source files (1,004,682,569 bytes), each recorded with a SHA-256 checksum in
[the manifest](bigquery-migration.json). Reviewer restoration verifies checksums
and refuses to overwrite a changed local file.

At cutover: 223 products, 240 retailer offers, 435 observed prices, 3,752 historical
price changes. Historical observations from SwissHardware and Digitec were kept
separate from direct MediaMarkt observations. The fixed daily tracking table
contains exactly 23 existing MediaMarkt offers with manufacturer/MPN identifiers.
No discovery or other retailer is in the daily deployment.

The first current daily run retrieved 19 selected products, archived the HTTP
responses directly in GCS, read them back for validation and inserted 19 prices
in the BigQuery warehouse. Four selected old URLs failed (redirect changed SKU
or HTTP 410): 2179289, 2199070, 2199071 and 2277150. Their previous observations
remain intact. The flow correctly reports partial failure after loading valid
captures. A source-free replay retained exactly 454 observations, zero duplicate
observation keys and zero invalid CHF prices. Missing captures were reported again.

The new Prefect deployment `mediamarkt-bigquery-daily` was READY with an active
03:00 Europe/Zurich schedule. It has a concurrency limit of one and at least five
seconds between requests. It runs in Docker on the team's machine; the host must
stay online. The old local schedule is disabled. A future cron-triggered run still
needs observation as a distinct scheduling proof.

The production frontend on port 3000 reads BigQuery for product lists, detail
pages, price histories, capacity/historical analytics and the discovery catalog.
It was tested with local PostgreSQL stopped. All six selected production routes
returned HTTP 200 with the reviewer login, and anonymous API requests returned
HTTP 401. The reviewer credential generation script stores only a salted password
hash in the runtime config. The generated plaintext password stays in the ignored
local `frontend/.review-credentials` file for private sharing.

Checks completed:

- Frontend type checks: zero errors and warnings; production image built.
- Frontend integration tests against the production container: 17 passed, including the active Prefect deployment and JSON/decimal-price regression checks.
- Cloud failure regression tests: 2 passed, checking partial capture and replay.
- Full backend suite (including Toppreise and local database tests): 104 passed.
- Production smoke test was performed with PostgreSQL stopped.

A full backend test run exposed a pre-existing split SQL AND token in the manual
Digitec importer and an outdated test expecting four migrations. The SQL token
was corrected and the migration test now compares the applied names with the
actual migration files. Neither fix contacts Digitec or changes warehouse data.

The separate `make swiss-review` command is an optional manual one-product source
collection test. It never joins the daily MediaMarkt selection. The complete fresh
checkout, login, access and verification procedure is in
[Reviewer setup](../../REVIEWER_SETUP.md).

The cloud dependency lock pins SQLAlchemy 2.0.43, matching the local stack.
The scheduler failed with the initially resolved 2.1.x dependency; the compatible
version is part of the reproducible cloud runtime.

After the dependency fix, the scheduler created runs for 1, 2 and 3 December
at 03:00 Europe/Zurich. The first cron-triggered execution remains pending.
