# Final architecture and operation

## Current state

Project: `deng-pc-components`, project number `897052231351`.
Warehouse: `deng_snapshot_20261130_120000`, EU.
Raw data: private GCS bucket `deng-pc-components-deng-raw`.
Frontend: runs locally and reads BigQuery on the server.

The tracking selection retains 23 identified MediaMarkt offers. Nineteen are
active; four removed/redirected URLs are inactive with an explicit reason.
The default product sort ranks the active selection first, followed by the
historical inventory. Name/price/history sorts remain available.

```mermaid
flowchart LR
    MM[Selected public MediaMarkt pages] --> C[Local collector at 03:00 Zurich]
    C --> G[(GCS original captures and completed manifest)]
    C -->|Invoke after upload| J[Cloud Run validation and transformation]
    G --> J
    J --> B[(BigQuery warehouse)]
    B --> F[Local frontend with read-only cloud identity]
    S[Cloud Scheduler at 03:10 Zurich] --> J
```

Cloud Run and Cloud Scheduler are provisioned through Terraform with dedicated
service accounts and no service-account key files. A Cloud Run replay succeeded.
A normal product-page probe from Cloud Run returned HTTP 403. In the chosen architecture, the local source collector runs at 03:00, writes a completed
capture manifest to GCS and invokes Cloud Run. The source-free cloud job loads
that manifest and performs the actual validation and warehouse transformation.
An independent Scheduler trigger at 03:10 retries processing of the day's stored
data without sending retailer requests. The source host must remain awake.

## Cloud resources and identity

`infra/cloud_runner.tf` provisions the Artifact Registry repository, Cloud Run
job, Scheduler job and the scoped runtime/invoker identities. The image is pinned
by digest. The runner identity can create BigQuery jobs, modify the warehouse
and read/write the private raw bucket. The scheduler identity can invoke only
the named Cloud Run job. Runtime credentials come from the attached identity.

The job is `deng-mediamarkt-daily` in `europe-west1`. The Scheduler job is
`deng-mediamarkt-0300`, cron `10 3 * * *`, timezone `Europe/Zurich`. It is enabled
for source-free processing; its name is retained for stable resource identity. The job has
one task, no automatic task retries and a 20-minute timeout. The collector waits
at least five seconds between HTTP requests and stops on 401/403/429/503.
A daily GCS lease prevents simultaneous source runs; stale leases expire after
30 minutes, longer than the job timeout.

## Manual cloud verification

Use the commands in [Reviewer setup](REVIEWER_SETUP.md) for the local runtime.
Cloud Run itself can be checked with Google Cloud CLI using a permitted identity:

```sh
gcloud run jobs describe deng-mediamarkt-daily --project=deng-pc-components --region=europe-west1
gcloud scheduler jobs describe deng-mediamarkt-0300 --project=deng-pc-components --location=europe-west1
gcloud run jobs execute deng-mediamarkt-daily --project=deng-pc-components --region=europe-west1 --args=--replay-day,2026-11-30 --wait
```

A replay makes no retailer requests. The failed source probe is evidence that source collection must currently
remain local. Cloud processing does not request retailer pages. The direct cloud source test and its HTTP 403
are recorded under `docs/evidence/final/`.

## Warehouse model and analysis

The migrated warehouse preserves product, brand, category, retailer, retailer
product, GPU/RAM/SSD detail, price observation and historical price-change tables.
One `product` row is a hardware identity, one `retailer_product` row a shop
listing, and one `price_history` row a measured offer/timestamp. `retailer_price_change`
contains source historical change points and keeps unavailable-price gaps.
Toppreise imports remain separate from direct retailer observations.

The runtime reads `tracking_selection` from BigQuery. One row is one selected
MediaMarkt listing with manufacturer/MPN and product/offer IDs. `is_active` controls
the daily set; retiring a URL never deletes its earlier prices. Brand plus MPN
can support later cross-retailer matches, with EAN/specification conflicts kept
for review. A title similarity alone does not merge products.

Timestamped tables are date-partitioned and clustered by product/offer IDs where
available. Expected queries filter history by product and time range. Query
cost is capped in the frontend configuration. The current small volume does
not establish a measured partitioning cost saving.

## Failure behaviour and reruns

Successful public HTML responses are saved to GCS before transformation. Raw
keys are deterministic per SKU and Zurich day, with a create-only precondition.
Validation checks SKU, timestamp, CHF price, scope and selected manufacturer/MPN.
Valid observations are merged transactionally into BigQuery by offer/timestamp.
Repeating the same day creates no duplicate observations. Rejected or missing
captures fail the run visibly after valid observations have been retained.

Quality verification checks positive CHF prices and duplicate observation keys.
The initial migration matched every source/target table count and archived
1,407 source files with SHA-256 checksums. Original Midterm fixtures remain local;
post-Midterm captures can be restored from the GCS migration manifest.

## Evolution and remaining assessment evidence

Architecture v0.1 proposed retailer batch collection and local storage.
[Architecture v0.2](ARCHITECTURE.md) implemented PostgreSQL, local Raw and Prefect.
The Final frontend now reads BigQuery, and GCS is the Raw source of record.
Cloud Run executes the transformation/replay path. The local source collector
triggers it after successful raw upload, with a 03:10 source-free fallback.
The instructor clarified that automated source retrieval may execute in a local
Docker container and may use intermediate files before uploading to GCS.
The orchestrator can also run locally. This architecture satisfies that clarified
cloud-ingestion execution requirement: the scheduled collector retrieves pages
itself, and GCS-backed transformation produces the BigQuery data product.
Moving the collector to cloud hosting is optional for this requirement.
The separate independent live-source check for Cloud Run returned HTTP 403.

Still verify an automatic scheduled production execution, reviewer IAM access,
and a fresh checkout using the release commit. The repository link and assessed
commit/tag are due on ILIAS by 10 December 2026, 20:00 Europe/Zurich. Both students
must be able to explain the results, model, reliability and trade-offs. Final
peer-review documents are due 31 December 2026.


## Infrastructure reproduction

Use the supplied Terraform examples and an identity with the required project
administration rights. Provider plugins and local state are ignored by Git.
The team's existing state is retained locally and must be reused or securely
shared/imported when administering the existing resources; an empty state would
otherwise attempt to create duplicate names. Read-only reviewer checks do not
need the Terraform state.

The container image is private and referenced by digest. To rebuild it, use
`docker compose -f compose.cloud.yaml build`, tag/push it to the repository
created by `google_artifact_registry_repository.pipeline`, and set `runner_image`
to the returned digest. On a new deployment, bootstrap that repository and API
dependencies with a targeted Terraform apply before pushing the first image,
then review and apply the complete plan. Keep the project ID explicit.
`cloud_schedule_paused` controls the source-free 03:10 transformation trigger.


## Reviewer identity

The local frontend has no website login. It uses the dedicated reviewer service
account from `infra/reviewer.tf`; personal team credentials are not distributed.
This identity has time-limited warehouse/archive read access and query/status
permissions until the end of 31 December 2026. It has no production write rights.
The separately supplied key remains in ignored `work/reviewer-cloud.json`, is
mounted read-only by the frontend, and is never included in an image or Terraform
state. The owner can revoke it using the documented key-lifecycle helper.
