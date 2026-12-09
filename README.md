# DENG PC Price Lab

HSLU Data Engineering (HS26) course project by Dominik and Diego.
PC Price Lab helps PC buyers compare Swiss GPU, desktop RAM and internal NVMe
SSD prices over time. Its data product is a curated, timestamped CHF price history
per retailer offer, with manufacturer MPNs for reliable cross-retailer matching.
The frontend puts the fixed active MediaMarkt selection first; historical offers
from other sources remain queryable. This is a small project sample, not a market
index or a claim to cover every product sold in Switzerland.

## Pipeline and data product

```mermaid
flowchart LR
    MM[19 selected MediaMarkt listings] --> C[Local Docker / Prefect at 17:00 Zurich]
    C --> G[(GCS original captures and manifest)]
    C -->|Trigger after upload| T[Cloud Run validation and transformation]
    G --> T
    T --> B[(BigQuery curated warehouse)]
    B --> F[Local SvelteKit frontend]
    S[Cloud Scheduler at 17:10 Zurich] --> T
```

Collection is incremental: one observation per selected offer per Zurich day.
Original HTML is retained before parsing; SKU, manufacturer/MPN, scope, observation
time and CHF price are validated before a transactional BigQuery MERGE. Repeating
a captured day does not duplicate prices. Missing prices, stock status and history
are not invented. Historical price-change points stay separate from measured
observations. These transformations support trustworthy product comparisons and
price trends; see [table grains, facts/dimensions and query design](docs/DATA_MODEL.md).

MediaMarkt currently returns HTTP 403 to direct Cloud Run source requests. The
local collector therefore retrieves source pages automatically, uploads them to
GCS and invokes cloud processing. The instructor explicitly permits local Docker
orchestration and intermediate downloads; no manually staged source files are
required. The collection host and Docker must remain running and awake at 17:00
Europe/Zurich. Starting the frontend alone does not start the collector.

| Component | Responsibility | Details |
| --- | --- | --- |
| Python retailer adapters | Automatic bounded public-source collection | [MediaMarkt](docs/MEDIAMARKT.md) |
| GCS | Original responses, manifests and migration archive | [Data retention](data/README.md) |
| Prefect / Cloud Scheduler | Dependencies, schedules and explicit failure reporting | [Operation](docs/FINAL_CLOUD.md) |
| Cloud Run / BigQuery | Validation, idempotent loads and curated analysis | [Data model](docs/DATA_MODEL.md) |
| Terraform | Private cloud storage, datasets, jobs and scoped IAM | [Infrastructure](docs/FINAL_CLOUD.md#infrastructure-reproduction) |
| SvelteKit | Products, histories, analytics, quality and project report | [Frontend](frontend/README.md) |

## Run from a clean checkout

Prerequisites: Git, Docker with Compose v2, Make and internet access. Commands use
a POSIX shell (Linux/macOS or WSL). Host Node/Python installations are optional:
the review commands below run in containers. The team supplies a temporary
reviewer cloud key privately; it is required for cloud queries and reproduction.

```sh
git clone https://github.com/Happtomato/DENG-Project.git
cd DENG-Project
cp .env.example .env
cp infra/pipeline-config.example.json infra/pipeline-config.json
cp frontend/.env.example frontend/.env.local
mkdir -p work
# Save the separately supplied cloud credential as work/reviewer-cloud.json.
chmod 600 work/reviewer-cloud.json
make review-up
```

Open <http://localhost:3000>. No website login or personal Google account is needed.
The server reads BigQuery; the key is mounted read-only and never reaches the browser.
Use `GOOGLE_REVIEW_CREDENTIALS_FILE` with an absolute path to select another key path.
The review identity can only read production, but can write the isolated review
bucket/dataset to reproduce the actual transformation. IAM access expires after
31 December 2026. Credentials, Terraform state and generated captures stay out of Git.

## Execute and verify

```sh
make verify            # Production warehouse: read-only quality checks
make review-pipeline   # Archived GCS day -> real transform -> isolated BigQuery
make review-tests      # Cloud failure tests + frontend checks/integration tests
make test              # Retained PostgreSQL/backend tests + frontend integration
make stop              # Stop services; keep database/raw volumes
```

The fixed review day is **30 November 2026** and has **19 MediaMarkt observations**.
`make review-pipeline` runs the production transformation twice in the isolated
`deng_review_hs26` dataset and verifies zero invalid prices, zero duplicates and
unchanged counts on rerun. It obtains the original captures from GCS automatically.
It neither writes production nor contacts a retailer. An optional explicit live
source test and archived-fixture restoration are in the
[step-by-step reviewer guide](docs/REVIEWER_SETUP.md).

The migrated production baseline is 223 products, 240 offers and 3,752 historical
change points. Daily observed-price totals can grow; verify timestamps and quality,
not only counts. Run the [BigQuery verification SQL](docs/verification.sql) to inspect
the active selection, provenance, freshness, referential integrity and reruns.

## Limitations and hand-in

- Only 19 offers are currently active: 2 GPUs, 1 RAM and 16 SSDs. Coverage is
  unbalanced and cannot establish market-wide price trends. New scope candidates
  have not been promoted to the fixed daily selection.
- The local source host must stay awake; missing current-day manifests fail cloud
  processing explicitly. Missed historical observations cannot be reconstructed
  by requesting today's price. See the dated [Final audit](docs/FINAL_AUDIT.md).
- Retailer HTML, access restrictions and removed/redirected listings can stop
  collection. Requests are spaced at least five seconds apart; access-denial or
  rate-limit responses stop source requests. No access-control bypass is used.
- Some hardware details are incomplete. MPNs identify manufacturer products;
  retailer SKUs identify listings. Title similarity alone never merges products.
- SwissHardware collection is retired; its offline Midterm fixtures are retained.
  The optional live adapter test is separate and depends on current source access.

The [Final audit](docs/FINAL_AUDIT.md) maps the course requirements to implementation,
checks and remaining external hand-in steps. Submit the repository URL and assessed
commit/tag plus team number and both full names through ILIAS. The original project
brief states **10 December 2026, 20:00 Europe/Zurich**; use an earlier course-announced
deadline if applicable. Both students must explain the whole solution in the
question-only defence. Final peer reviews are separate and due 31 December 2026.

## Use of generative AI

We used OpenAI GPT through ChatGPT/Codex to assist with implementation, debugging,
test creation, code review and drafting/revising documentation, including README
text and architecture explanations. AI assistance extended beyond documentation.
Project scope, source-access decisions and acceptance of changes remain the team's
responsibility. The team is responsible for checking the submitted code and claims,
protecting credentials, and understanding, explaining and maintaining the complete
solution, including AI-assisted parts. Generated explanations and test results are
not a substitute for our own technical understanding.

## Further documentation

- [Reviewer setup and tests](docs/REVIEWER_SETUP.md)
- [Final architecture and operation](docs/FINAL_CLOUD.md)
- [Warehouse data model](docs/DATA_MODEL.md)
- [Final requirements audit](docs/FINAL_AUDIT.md)
- [Midterm setup and assessment evidence](docs/midterm/README.md)
- [Documentation map](docs/README.md)

The local PostgreSQL snapshot, Midterm source evidence and fixtures remain available.
Superseded post-Midterm captures can be restored from the checksum-verified GCS archive.
