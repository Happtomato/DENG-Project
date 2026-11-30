> Historical local/Midterm material. Current operation is described in
> [Final architecture](FINAL_CLOUD.md) and [Reviewer setup](REVIEWER_SETUP.md).

# Project challenges and access decisions

This document records the main difficulties encountered by the two-person HSLU Data Engineering team. It separates observed results from unconfirmed causes. Dates refer to 2026; older run counts are historical snapshots, not current database totals. See the [runbook](RUN_COMMANDS.md) for commands and the [midterm audit](MIDTERM_AUDIT.md) for verification evidence.

## Retailer access and source coverage

| Source | What happened | Decision and effect |
| --- | --- | --- |
| Digitec | Automated product-page access returned HTTP 403. The team requested authorized access but had not received approval. | No automated Digitec scraper or protection bypass. A small offline proof of concept imports manually captured product and chart files for selected products. Chart `validFrom` values are historical retailer changes, not our daily observations. |
| BRACK | The retailer declined the data-access request without giving a specific reason. | Excluded as a project data source; no BRACK adapter or price claims. |
| MediaMarkt | Public product HTML/JSON-LD worked for a small sample, but connection failures, changing page content, and missing valid prices made larger collection uncertain. The team's requested volume was not confirmed. | Keep the bounded collector, saved Raw evidence, robots.txt checks, and conservative request limits. Do not claim full catalog coverage or a guaranteed daily observation for every offer. |
| SwissHardware Sàrl | The retailer initially agreed to one collection per day after the team described about 100 selected pages, a 03:00 run, and at least three seconds between requests. The first collections worked. Runs on 24–25 October then received HTTP 429. On 28 October the team reported that Shopify blocked further access and the retailer could not or would not change it. The exact technical trigger is unknown. | End SwissHardware live collection early, despite the originally planned 9 December stop. The SwissHardware call in the central Prefect DAILY flow is disabled. Do not retry or work around the block. Retain the adapter, catalog, Raw captures, request journal, and existing database rows for audit and offline analysis. |
| Interdiscount | No confirmed source integration or usage terms were established for the midterm. | Remains outside the implemented midterm pipeline. |

Consent and technical access are separate: the SwissHardware agreement did not guarantee that Shopify would accept the requests. HTTP 429 showed a technical limit; the later retailer message establishes that further collection should stop. Neither response proves the precise limiter configuration. The [root README](../README.md) states the current operating status.

## Product identity and data quality

The shops do not expose the same complete product identifiers. SwissHardware's JSON-LD `mpn` was a Shopify variant ID rather than a verified manufacturer part number. The importer therefore checks explicitly labelled manufacturer MPNs, seller, category, CHF price, and technical scope. Offers without a verified MPN can be retained but are inactive for daily tracking; rejected pages remain in Raw with reasons. See the [SwissHardware collection notes](RUN_COMMANDS.md#swisshardware-historical-master-data-collection-ended).

Cross-retailer matching is limited to evidenced identifiers such as EAN and manufacturer MPN. Similar names alone are not enough: capacity, generation, and variants can differ. Missing specifications stay null rather than being inferred. Some of the initial RAM rules were too loose; eleven older imported offers remain preserved but inactive with a scope reason. Historical Digitec chart gaps denote missing price evidence or unavailability; they are not fabricated daily measurements.

## Reliability and reproducibility

- The scheduled run on 21 October started around 03:50 instead of 03:00 because the Mac slept. Another sleep interrupted a request for almost an hour. The run retained five successful MediaMarkt observations, reported three disconnected attempts, and was marked Failed/partial. A socket timeout cannot wake a sleeping host. [Run evidence](../data/catalog/runs/20261021T015016086824Z.json).
- A successful Collect task does not mean all selected products were loaded. The flow distinguishes new observations, duplicates, rejected Raw files, failed attempts, and deferred products. A partial technical result is marked failed while successfully loaded rows remain in PostgreSQL. [Architecture and failure behavior](ARCHITECTURE.md#failure-behavior-and-limits).
- Rerunning the same Raw file must not duplicate a price observation, while a genuinely new day's capture with an unchanged price is a valid new observation. Raw paths, hashes, source timestamps, and unique offer/timestamp constraints support this distinction. REPLAY uses retained Raw files without HTTP.
- A new computer starts with an empty PostgreSQL volume. To make assessment reproducible, `db_init` imports the newest validated Parquet seed only when the business tables are empty; it never replaces a populated database. The seed is a snapshot, not evidence of a new live fetch. The original Raw files and run reports remain separate. [Data-folder guide](../data/README.md).
- The 03:00 Prefect schedule is configured but paused by default. A laptop that is asleep or Docker that is stopped cannot execute it reliably. Before any future activation, the team must review source access, the selected retailer URLs, and the host's uptime. SwissHardware remains disabled in code independently of the schedule state.

## Scope of the midterm

The assessed midterm version is identified by its submitted commit, not by later changes to this working tree. The local PostgreSQL pipeline, Compose setup, Prefect flow, Raw evidence, transformation, replay/backfill, SQL verification, and documented architecture are the midterm deliverables. Terraform, GCS, BigQuery, broader retailer coverage, and a large automatic discovery engine belong to later work. Both students must explain the architecture and the above limitations during the oral defence.
