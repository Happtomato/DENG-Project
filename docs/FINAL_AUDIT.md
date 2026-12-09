# Final requirements audit — 7–9 December 2026

## Scope and assessment basis

Checked against the supplied [original project description](reference/DENG_HS26_Project_Description.pdf),
particularly sections 1.3–1.7, 2.4, 2.6 and 2.7. The instructor's later clarification
provided to the team permits automated source retrieval/orchestration in local
Docker and intermediate downloads before GCS upload. The requirement still
excludes a pipeline that relies on a person manually downloading source files.
The actual daily collector retrieves the pages itself and uploads original HTML.

The [other team's README](https://github.com/tgfassbind/DataEngineering) was used as
a structural reference for setup, verification and AI disclosure. Its code,
architecture and expected results are not evidence that this repository works.
The supplied completed Midterm review was also checked for practical pitfalls:
missing test dependencies, ambiguous schedule times, terminal SQL output and
destructive volume resets. The reviewer guide maps these questions to commands
and expected results; the separate sandbox avoids production resets. No scores
or claims about the reviewed team were copied into this project.

This audit separates implemented requirements from dated runtime evidence and
manual assessment obligations. It does not assign a grade or certify oral knowledge.

## Final technical requirements (§1.7)

| Requirement | Implementation / evidence | Status |
| --- | --- | --- |
| Terraform provisions GCS and BigQuery | `infra/main.tf`, `cloud_runner.tf`, `reviewer.tf`, `review_sandbox.tf`; production warehouse imported into Terraform management; plan reports no changes | Verified |
| Orchestrated, schedulable source -> data lake | Local Prefect deployment `mediamarkt-local-source`, active `0 17 * * *` Europe/Zurich; automatically captures only active MediaMarkt offers and writes original responses/manifests to GCS | Verified: explicit live capture and automatic 8 December 17:00 flow, reusing same-day raw objects |
| No manually staged production input | `capture` reads source automatically and uploads to GCS; `local_source` invokes Cloud Run after upload | Verified on 7 December |
| Data-lake -> curated BigQuery transformation | `publish` downloads original captures from GCS, parses and validates, then transactionally merges measured prices and lineage | Production run and isolated reviewer replay verified |
| Analytical model with every table's grain | `docs/DATA_MODEL.md` documents all 19 warehouse tables, facts/dimensions, identity, use-case support and optional/compatibility tables | Documented against live table inventory |
| Partitioning/clustering justified by queries | Daily time partitions for timestamped history, offer/product clustering; actual INFORMATION_SCHEMA checks in `docs/verification.sql` | Verified; no unmeasured cost-saving claim |
| Data quality | Identity/scope/day/positive-price checks; read-only quality verification includes NULLs, duplicate keys and orphan joins | Zero invalid prices, duplicates and orphan observations |
| Failure handling and safe reruns | Stop-on-block source policy, partial failure reporting, raw preservation, daily GCS lease and transactional MERGEs; mocked failure regression tests | Live replay twice produces exactly 19 daily rows and no duplicates |
| Complete docs, examples, SQL, limitations | Root README, reviewer guide, data model, Final architecture, environment/Terraform examples and actual warehouse SQL | Updated; clean-checkout verification recorded below |
| Final architecture and evolution from v0.1 | README Mermaid diagram, `docs/FINAL_CLOUD.md`, retained `docs/ARCHITECTURE.md` and `docs/archive/ARCHITECTURE_PHASE1.md` | Documented |

## General and retained Midterm requirements (§1.4–1.6)

| Requirement | Evidence / caveat |
| --- | --- |
| Defined end user and data product | README: PC buyers comparing identified components and observed CHF price trends |
| Documented sources, format, schema, frequency and risks | MediaMarkt adapter documentation, data model, retention map and limitations |
| Modular batch ingestion and justified loading | Retailer adapters; incremental selected-offer daily capture, immutable day keys and explicit archived-day replay |
| Local PostgreSQL and common-network Docker environment | `docker-compose.yaml`, `backend/database.py`, initialization/migrations and retained Midterm guide; local backend regression suite |
| Transformation linked to use case | README explains identity, price/time normalization and preserving observations versus chart events |
| Scheduling, dependencies, recovery/backfill | Prefect capture/upload/invoke and cloud processing; archive-only replays; missing days cannot be reconstructed from today's price |
| Safe config and no committed credentials | Ignored key/env/state/plugins; time-limited reviewer SA; separate writable sandbox with production write denial verified |
| Peer reproducibility | Clean clone of base commit with current submission changes overlaid, using only examples and privately supplied reviewer key; no copied personal env/state/development caches |
| Architecture v0.1/v0.2 and historical assessment evidence | Retained in `docs/archive`, `docs/ARCHITECTURE.md`, `docs/midterm`, `docs/evidence` |
| Ownership/contributions | Team-name/number and contribution placeholders must be completed by the students; current Git authors do not independently establish both students' contributions |
| Generative AI | Root README transparently identifies OpenAI GPT/ChatGPT/Codex help with implementation, debugging, tests and documentation; responsibility remains with the students |

## Schedule update on 8 December

The requested change from 03:00/03:10 to **17:00 source collection / 17:10
source-free cloud fallback**, both Europe/Zurich, is applied on 8 December.
The original 7 December source-schedule evidence records the earlier configuration;
it is retained unchanged. Current evidence is
`docs/evidence/final/2026-12-08-source-schedule-1700.json`.

The 7 December capture was the explicit owner-triggered test at approximately
11:35 Zurich, not an automatic 17:00 run. Before the change, the 8 December
03:10 fallback failed with no current-day manifest. The local Prefect server was
found stopped; the source process could not resolve/connect to it. Prefect now
has `restart: unless-stopped`, matching the source service, so Docker can restart
both services when it starts. This does not wake a sleeping or powered-off host.
The automatic 8 December 17:00 run and 17:10 fallback have since been verified;
see the dated evidence below. The 17:00 run reused captures from the earlier
same-day recovery run instead of fetching the retailer again.

## Actual results on 7 December

- Production source -> GCS -> Cloud Run -> BigQuery completed with **19 newly
  captured current-day observations**. Warehouse now has **473 observations**,
  **223 products**, **240 offers** and **3,752 historical change points**.
- Active selection remains **19 offers: GPU 2, RAM 1, SSD 16**, plus 4 retired
  URLs. Scope candidates were not silently promoted.
- Read-only verification and the full runnable SQL passed. Invalid prices,
  duplicate observation keys and orphan observations are all **0**.
- Reviewer SA can query production and read its raw archive. A zero-row production
  UPDATE is denied; bucket permission checks show no production object-create or
  object-delete permission.
- Isolated GCS/BigQuery replay of **2026-11-30** passed twice through the
  same transformation code running in the local reviewer container, with **19 daily
  observations**, **0 duplicates**, **0 invalid prices**, and unchanged rerun counts.
- Terraform imported the already existing production warehouse without replacing
  data; the resulting full plan reports **no changes**.
- Clean-checkout checks passed: **105 backend tests**, **8 cloud regression
  tests**, **18 frontend integration tests**, plus Svelte/TypeScript, lint and
  production build. The archive check verified 1,350 raw/debug files and restored
  530 missing fixtures without changing current catalogs. Results are in
  `docs/evidence/final/2026-12-07-audit.json`.

Evidence: `2026-12-07-warehouse.json`, `2026-12-07-source-schedule.json` and
`2026-12-07-audit.json` under `docs/evidence/final/`. Machine-local detailed logs
remain in ignored `work/final-*.log`. The clean test environment has isolated
Compose volumes/services and ports 3001/4201, preserving the source host's 17:00
scheduler and production data. These checks concern the working submission state;
a final committed release must still be chosen and pushed by the team.

## Automatic run verified on 9 December

Prefect confirms that the 8 December flow `ruddy-cheetah` was **auto-scheduled**
for 17:00 Europe/Zurich and completed at 17:02:21. Its Cloud Run transformation
succeeded, and the independent 17:10 fallback completed at 17:11:11. All 19 selected
offers have one observation for that day. The warehouse now contains 492 measured
observations, with zero invalid prices and zero duplicate observation keys.

The day's source prices had already been captured during a recovery run at
approximately 16:05–16:07 Zurich. The scheduled run correctly reused those original
same-day GCS objects and did not fetch or insert another set of daily prices.
This proves the automatic schedule and cloud processing; it does not claim a
second fresh source fetch at 17:00. Transient OAuth DNS warnings recovered through
client retries. Detailed evidence: `docs/evidence/final/2026-12-08-scheduled-run.json`.

## Known limitations and operational follow-up

The collector was found stopped at the start of this audit. GCS contained no
manifests for 1–6 December, and the Cloud Scheduler processing attempts failed
rather than reusing older prices. The last tracked observation before repair was
30 November. This is real collection downtime, not a claim of uninterrupted daily
operation. The host services were restarted; the active schedule is READY and the
explicit 7 December run succeeded. The automatic 8 December 17:00 execution was subsequently verified as completed;
it reused same-day recovery captures. The host and Docker must remain awake for
future runs. The missing historical prices
cannot be backfilled from today's source page.

The sample is unbalanced and too small for representative market claims. Direct
cloud source requests are blocked by HTTP 403; local collection is still required.
Other retailers are not reliable scheduled Final sources. Hardware specifications
are incomplete; matching requires confirmed MPNs and conflict review. The old
`hardware_prices` compatibility snapshot is not refreshed by the daily path;
the frontend joins the current fact/dimension tables directly. Shared reviewer
sandbox writes should not run concurrently. Permission expiry must cover the
review period; current access expires after 31 December 2026.

## Evaluated additional source: Digitec / Watson export

On 7 December 2026 the team examined `Datenauswertung Watson.xlsx`, supplied by
Digitec with its response to the team's data-access request. File SHA-256:
`588e337466c0592fbb7ffa90b729d4048d0a352648f8f04112a5ece28b222e30`.

The workbook contains 27,735 dated price rows for 43 products across RAM, SSD,
Notebook and PC, covering 1 January 2025–18 October 2026. Its six columns provide
date, Digitec article number, category, brand, product description and CHF price
including VAT. It supplies neither manufacturer MPN/EAN nor a source capture time.

After excluding notebook SO-DIMM memory, notebooks and complete PCs, 11 desktop
RAM and 9 SSD products are potential scope candidates (13,090 rows); SSD interface
and remaining identity requirements would still need verification where absent.
Three Digitec article numbers match existing documented offers in the retained
warehouse snapshot: Corsair Vengeance 64 GB (`35768996`), Samsung 990 Pro 1 TB
(`22097720`) and 2 TB (`22097721`), together 1,938 dated price rows. Other products
must not be merged by title alone. These supplied daily prices would need explicit
export provenance and date-level semantics, separate from observed scraping times
and chart change events.

**Decision: document the evaluated source but do not integrate it into this Final
submission.** The team reports that delayed or missing responses to retailer
access requests, together with blocked or unreliable source access, consumed a
substantial part of the available project time. With limited time before hand-in,
the priority is a working, reproducible and verified end-to-end pipeline. Adding
this export would require separate provenance, identity validation, import logic
and testing. The decision is therefore a deliberate time and scope trade-off,
not a claim that the supplied data has no value or that every retailer refused
cooperation. The export is retained as an evaluated future extension.
No workbook rows were imported into PostgreSQL or BigQuery, no upload to GCS was
performed, and the fixed 19-offer MediaMarkt selection remains unchanged. The
workbook itself is not added to the repository. A later extension could validate
mappings and import the supplied history as a separately identified source; this
is an improvement option, not an implemented or assessed ingestion stage.

## External hand-in and oral requirements — still the team's responsibility

- Complete the placeholders in [submission information](SUBMISSION.md): team number,
  both full names and an accurate contribution account. Do not invent Git authorship.
- Commit and push the final tested repository state; submit its exact commit hash
  or immutable release tag with the repository URL and student/team details in one
  document through ILIAS. Verify access for instructor and assigned peer teams.
- The original brief specifies **Thursday 10 December 2026, 20:00 Europe/Zurich**.
  The team is targeting Wednesday; an earlier announced course deadline takes priority.
- Both students must understand, explain and justify the complete system, results,
  reliability, trade-offs and possible changes in the **10-minute question-only
  oral defence**. Slides and a live demonstration are not required. Code/tests/AI
  disclosure do not replace individual understanding.
- Review the two assigned repositories and submit two peer-review documents by
  **31 December 2026**, following the exact filename format
  `DENG_HS26_Final_Review_TeamXX_of_TeamYY.docx` with two-digit team numbers.
  Follow the course rubric, execute their documented pipeline and include precise
  evidence/screenshots and correctly classified failures. These future reviews
  are separate from this repository audit.
