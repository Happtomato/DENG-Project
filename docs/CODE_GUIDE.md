# Code guide: files and functions

This is a short map of the **current working tree**. It explains responsibility, not every implementation detail. Read [ARCHITECTURE.md](ARCHITECTURE.md) for the data flow and [RUN_COMMANDS.md](RUN_COMMANDS.md) for executable commands. `backend/flow.py` is the supported pipeline entry point; retailer `main()` functions are internal or historical. The SwissHardware live call is currently disabled after the access block. SQL, JSON, HTML, Parquet, and Markdown files are data/configuration/evidence rather than executable scripts.

## Backend: orchestration and storage

| File | Function | Purpose |
| --- | --- | --- |
| `backend/flow.py` | `collect` | Prefect task that selects MediaMarkt URLs for DISCOVER, INITIAL, or DAILY; REPLAY performs no HTTP. |
| | `transform` | Prefect task that validates and normalizes saved MediaMarkt Raw files. |
| | `load` | Prefect task that loads transformed files and reports newly added offers plus SQL verification. |
| | `import_digitec_files` | Imports locally supplied, authorized Digitec files; no Digitec HTTP request. |
| | `collect_swisshardware` | Retained SwissHardware collection/import task; **not called** by the current DAILY flow. |
| | `product_price_pipeline` | Central Prefect flow: selects mode, runs tasks, reports new work/partial failures, and preserves replay semantics. |
| | `main` | CLI parser for modes, verification, seed operations, and Prefect deployment registration. |
| `backend/database.py` | `connect` | Opens a PostgreSQL connection from `DATABASE_URL` or the Compose variables. |
| | `migrate` | Applies checked, versioned schema SQL once and rejects edits to an applied migration. |
| | `verification` | Counts products/offers/observations and checks invalid prices and duplicates. |
| | `active_products` | Reads imported MediaMarkt offer URLs and their latest successful observation for DAILY. |
| `backend/transform.py` | `InvalidRecord` | Exception for source data that cannot be accepted safely. |
| | `text` | Converts a nonempty value to trimmed text. |
| | `mpn_key` | Normalizes a manufacturer part number while preserving variant punctuation. |
| | `gtin` | Checks GTIN format/check digit and normalizes it for matching. |
| | `timestamp` | Requires an ISO timestamp with an explicit timezone. |
| | `money` | Validates positive, finite CHF amounts with at most two decimals. |
| | `validate` | Checks one MediaMarkt Raw record's source, identity, scope, price, timestamp, and details. |
| | `restore_legacy` | Adapts older retained MediaMarkt Raw records to the current validated contract. |
| | `transform_file` | Reads and hashes one Raw JSON file, returning a valid observation or a rejection reason. |
| | `transform_directory` | Transforms all relevant Raw JSON files in a directory. |
| `backend/ingestion.py` | `entity` | Finds or upserts a brand, category, or retailer row. |
| | `resolve_product` | Matches by evidenced EAN, brand/MPN, or existing retailer SKU; rejects conflicting identities/specifications. |
| | `load_observation` | Upserts a stable retailer offer and inserts one timestamped price observation if new. |
| | `ingest_file` | Loads one Raw file in a transaction and records loaded/duplicate/rejected/error provenance. |
| | `ingest_directory` | Applies `ingest_file` to a batch and totals the outcomes. |
| `backend/seed.py` | `_digest` | Calculates a file's SHA-256 checksum. |
| | `_columns` | Reads a table's columns and identity fields from PostgreSQL. |
| | `export_tables` | Writes checked Parquet files and a manifest for the business tables. |
| | `_bundle_date` | Determines a seed bundle's date from its manifest, with legacy fallbacks. |
| | `latest_seed_dir` | Selects the newest complete seed bundle. |
| | `import_latest_if_empty` | Restores that bundle only if every business table is empty. |
| | `_validated_bundle` | Checks seed version, table order, hashes, and row counts before import. |
| | `import_tables` | Atomically inserts a validated bundle into an empty schema and restores identity sequences. |

## Backend: MediaMarkt adapter

`backend/retailers/mediamarkt/collector.py` owns bounded HTTP access and catalog state. `parser.py` extracts product facts from saved HTML. `scope.json` is the editable product-scope configuration.

| File | Function | Purpose |
| --- | --- | --- |
| `collector.py` | `StopRun` | Signals a batch-wide stop for access limits or request budget. |
| | `FetchError.__init__` | Attaches HTTP status and error kind to a fetch failure. |
| | `canonical_url` | Restricts URLs to expected HTTPS MediaMarkt pages and removes tracking parameters. |
| | `day` | Converts a timestamp to a Zurich calendar date for same-day handling. |
| | `atomic_json` | Safely replaces a catalog JSON file after a complete write. |
| | `catalog_lock` | Prevents concurrent catalog writers. |
| | `load_catalog` | Loads/validates persistent candidates or creates an empty catalog in memory. |
| | `catalog_summary` | Counts known, attempted, parsed, accepted, review, and excluded URLs by category. |
| | `Client.__init__` | Creates the HTTP session and request/delay counters. |
| | `Client.close` | Closes the HTTP session. |
| | `Client.request` | Enforces request budget and delay; stops on blocking/throttling statuses. |
| | `Client.check_robots` | Fetches and applies robots.txt rules and crawl delay. |
| | `Client.get_html` | Checks domain, redirects, SKU, robots.txt, status, and HTML content type. |
| | `listing` | Extracts verified product links and last-page information from a category page. |
| | `brand_decision` | Tests the actual product/board brand against scope rules. |
| | `active_scope_decision` | Rechecks a previously imported offer against today's scope. |
| | `in_scope_active_products` | Filters imported offers eligible for DAILY. |
| | `candidate_brand_allowed` | Rejects only clearly foreign listing brands before a product fetch. |
| | `scope_decision` | Makes the final accepted/review/excluded decision from parsed product evidence. |
| | `register` | Adds or updates one discovered URL in the persistent candidate catalog. |
| | `discover` | Follows bounded listing pagination, deduplicates links, and saves the catalog. |
| | `save_html` | Archives an HTML response for diagnosis and evidence. |
| | `collect` | Fetches selected product pages, parses them, and saves Raw observations/reasons. |
| | `positive` | Validates a positive CLI limit. |
| | `arguments` | Defines the adapter's internal command-line options. |
| | `select_initial` | Reads and validates the optional manual URL selection. |
| | `select_catalog` | Chooses unimported, due candidates from the persistent catalog. |
| | `select_daily` | Chooses already imported PostgreSQL offer URLs due for a daily observation. |
| | `main` | Runs the selected adapter operation and returns a structured report to the flow. |
| `parser.py` | `ScraperError` | Parser/contract failure type. |
| | `utc_now` | Supplies the actual UTC capture time. |
| | `build_session` | Creates the configured HTTP session used by the collector. |
| | `load_jsonld_documents` | Parses JSON-LD script blocks from saved HTML. |
| | `walk_json` | Traverses nested JSON objects/lists. |
| | `has_schema_type` | Checks whether a JSON-LD object has a requested schema.org type. |
| | `find_product_jsonld` | Selects the actual Product JSON-LD, avoiding unrelated recommendations. |
| | `load_preloaded_apollo_state` | Reads embedded application state for listings and technical data. |
| | `find_apollo_product` | Finds the matching product within embedded state. |
| | `resolve_product_features` | Locates product-specific feature groups. |
| | `normalize_label` | Canonicalizes a feature label for matching. |
| | `feature_value` | Reads a named technical feature. |
| | `positive_int` | Parses a strictly positive integer specification. |
| | `nullable_bool` | Parses a true/false/unknown feature. |
| | `last_breadcrumb_name` | Reads the final category breadcrumb. |
| | `extract_architecture` | Extracts a GPU architecture when evidence exists. |
| | `is_gpu_product` | Checks whether the page describes a GPU. |
| | `is_ram_product` | Checks whether the page describes RAM. |
| | `is_ssd_product` | Checks whether the page describes an SSD. |
| | `normalize_decimal` | Parses localized decimal text. |
| | `json_number` | Parses numeric JSON-LD values safely. |
| | `first_offer` | Selects a relevant product offer from JSON-LD. |
| | `is_chf` | Confirms explicit CHF currency. |
| | `extract_original_price` | Reads a documented reference price, if present. |
| | `extract_brand` | Reads the product manufacturer, not the chip maker or shop. |
| | `extract_availability` | Converts source availability to the supported value. |
| | `extract_product_id` | Derives the MediaMarkt SKU from its product URL. |
| | `discount_percent` | Calculates the displayed discount when both prices are evidenced. |
| | `create_record` | Builds the normalized Raw JSON shape for a parsed product. |
| | `measured_feature` | Reads and converts a numeric specification with its unit. |
| | `enrich_verified_features` | Adds checked GPU/RAM/SSD specifications to the record. |
| | `parse_html` | Main HTML-to-Raw parser; validates product identity and returns the record. |

## Backend: retained SwissHardware adapter

These files preserve how the already collected catalog and Raw files were produced. **Do not run their live modes** while the retailer's Shopify block remains in place. Their offline parsing/import logic and tests remain useful.

| File | Function | Purpose |
| --- | --- | --- |
| `backend/retailers/swisshardware/collector.py` | `today` | Returns the current Zurich calendar date for dated capture folders. |
| | `canonical_product_url` | Accepts and normalizes only shop product URLs. |
| | `parse_listing` | Extracts product links and visible prices from a saved category page. |
| | `listing_pages` | Finds the bounded pagination links for a category. |
| | `raw_page` | Builds the dated file path for a saved listing page. |
| | `load_catalog` | Reads the persistent SwissHardware candidate catalog. |
| | `register_listings` | Merges deduplicated listing candidates into that catalog. |
| | `capture_listings` | Historical bounded listing capture, with pagination and request checks. |
| | `main` | Internal catalog CLI for offline review and the former live discovery mode. |
| `backend/retailers/swisshardware/product.py` | `plain` | Removes markup/extra whitespace from source text. |
| | `scope_brand` | Resolves a manufacturer from explicit page evidence or supported title aliases. |
| | `in_scope` | Checks category, manufacturer, and technical scope. |
| | `specifications` | Extracts GPU/RAM/SSD facts from a saved product page. |
| | `detail_number` | Parses a numeric labelled specification. |
| | `parse_product` | Reads a product page, seller, price, identifiers, and category into a candidate record. |
| | `transform_raw` | Validates saved HTML/metadata and produces an ingestion observation or rejection. |
| | `selected_rows` | Reads catalog products selected for initial review. |
| | `active_rows` | Reads active SwissHardware offer URLs from PostgreSQL; retained but no longer called by Prefect DAILY. |
| | `scope_candidates` | Returns all saved catalog candidates in stable category/slug order for detail review. |
| | `uncaptured_candidates` | Selects candidate URLs without a previous saved product capture. |
| | `collect_rows` | Historical bounded product-page fetch with a same-day request journal. |
| | `collect_selected` | Applies `collect_rows` to selected catalog entries. |
| | `import_saved` | Imports validated saved product pages into PostgreSQL. |
| | `import_scope` | Reviews/imports archived pages while recording scope and tracking reasons. |
| | `main` | Internal CLI for historical initial/daily operations and offline Raw processing. |

## Backend: offline Digitec evidence

`backend/retailers/digitec/importer.py` never scrapes Digitec. It accepts the team's manually captured files or a later authorized export. `retailer_price_change` stores historical chart changes separately from actual `price_history` observations.

| Function | Purpose |
| --- | --- |
| `validated` | Checks source method, Digitec URL/SKU, seller, CHF amount, timestamp, and required fields. |
| `match_media_product` | Finds one existing MediaMarkt product by evidenced identifier. |
| `selected_for_manual_poc` | Limits manual evidence to the eight selected MediaMarkt example products. |
| `existing_offer` | Finds a previously linked Digitec offer and checks identity consistency. |
| `existing_observation` | Detects an existing observation at the same capture time or a conflict. |
| `write_observation` | Saves a verified current Digitec offer/price with original capture time. |
| `archive` | Copies exact source bytes to a hash-addressed evidence path. |
| `inclusive_price` | Validates an explicit CHF price from the manually captured page/chart. |
| `manual_snapshot` | Combines manually saved page HTML and chart JSON into a checked snapshot. |
| `chart_points` | Parses historical `validFrom` changes, including missing-price gaps. |
| `load_chart_points` | Inserts new historical changes without creating daily observations. |
| `existing_chart_points` | Detects already imported or conflicting chart points. |
| `import_chart_manifest` | Imports explicitly mapped chart-only files after product checks. |
| `import_manual_snapshot` | Previews/applies a full manual page-and-chart capture. |
| `import_file` | Previews/applies one normalized Digitec JSON record. |
| `run` | Processes the authorized local Digitec inbox as a batch. |
| `main` | Internal CLI for preview and explicit apply operations. |

## Frontend: server-side data and routes

Only `frontend/src/lib/server/` touches PostgreSQL or the Prefect API. These values stay on the server; the browser receives rendered data or read-only JSON. SQL filters are bound parameters, and sort choices come from a fixed allowlist.

| File | Function | Purpose |
| --- | --- | --- |
| `frontend/src/lib/server/db.ts` | `getPool` | Lazily creates the PostgreSQL connection pool. |
| | `query` | Executes a parameterized database query. |
| | `serialize` | Converts database values to JSON-safe page/API data. |
| `frontend/src/lib/server/catalog.ts` | `catalogSummary` | Reads safe candidate counts from the MediaMarkt catalog for the pipeline page. |
| `frontend/src/lib/server/prefect.ts` | `base` | Chooses/normalizes the internal Prefect API URL. |
| | `api` | Calls the Prefect API with bounded error handling. |
| | `prefectStatus` | Reads deployment and recent-run state for the UI. |
| `frontend/src/lib/server/products.ts` | `parseFilters` | Parses search, category, retailer, brand, price, sort, page, and view parameters. |
| | `number` (inside `parseFilters`) | Converts an optional numeric URL filter safely. |
| | `listProducts` | Queries a filtered, sorted, paginated product list and total count. |
| | `filterOptions` | Lists available manufacturers and retailers. |
| | `getProduct` | Returns one product, retailer offers, observations, chart changes, and specifications. |
| | `overview` | Reads dashboard totals, category counts, recent prices, and quality metrics. |
| | `capacityAnalytics` | Computes average CHF/GB and product counts by capacity/category. |
| | `historicalAnalytics` | Selects historical examples and calculates comparable price changes per year. |
| | `featuredProduct` | Chooses a product with many real observations for the home-page chart. |
| | `verify` | Returns a read-only health/quality summary from actual database rows. |
| `frontend/src/routes/+page.server.ts` | `load` | Supplies overview and featured product to the home page. |
| `frontend/src/routes/analytics/+page.server.ts` | `load` | Supplies capacity and historical analysis data. |
| `frontend/src/routes/explore/+page.server.ts` | `load` | Applies URL filters and supplies the product list/options. |
| `frontend/src/routes/explore/[id]/+page.server.ts` | `load` | Loads one product detail page or reports it missing. |
| `frontend/src/routes/pipelines/+page.server.ts` | `load` | Supplies Prefect and catalog state to the pipeline page. |
| `frontend/src/routes/api/products/+server.ts` | `GET` | Read-only filtered product-list API. |
| `frontend/src/routes/api/products/[id]/+server.ts` | `GET` | Read-only single-product API. |
| `frontend/src/routes/api/verify/+server.ts` | `GET` | Read-only data verification API. |

## Frontend: browser-side helpers and components

| File | Function or component | Purpose |
| --- | --- | --- |
| `frontend/src/lib/format.ts` | `money`, `dateTime`, `shortDate`, `categoryLabel` | Format CHF, timestamps, short dates, and category names for the chosen language. |
| `frontend/src/lib/i18n.ts` | `tx` | Translate a UI string. |
| | `stateLabel`, `catalogStatusLabel`, `catalogReasonLabel`, `availabilityLabel` | Translate known pipeline/catalog/availability states. |
| `frontend/src/lib/identity.ts` | `project` | Shared project name/identity constants; no functions. |
| `frontend/src/lib/preferences.svelte.ts` | `providePreferences` | Initializes shared language/theme preference state in the Svelte tree. |
| | `usePreferences` | Reads that shared preference state in a child component. |
| `frontend/src/lib/series.ts` | `rangeStart` | Calculates a 7/30/90-day window start or all-time. |
| | `filterHistory` | Keeps actual observations within the selected window. |
| | `filterPriceChanges` | Keeps chart changes in range plus the last effective earlier change. |
| | `historicalPriceSeries` | Builds historical price segments and unavailable gaps without inventing observations. |
| | `priceSeries` | Groups actual observations into per-retailer chart lines. |
| | `unavailableIntervals` | Builds shaded out-of-stock intervals from explicit availability values. |
| `frontend/src/lib/PriceChart.svelte` | `selectRange` | Switches the chart time window. |
| | `pointerDown`, `pointerMove`, `pointerUp` | Drag-select and zoom into a chart interval. |
| `frontend/src/lib/CapacityChart.svelte` | `unitPrice` | Formats the displayed price-per-GB value. |
| `frontend/src/lib/HistoricalContextChart.svelte` | `band` | Builds a visual time band for historical context. |
| `frontend/src/routes/explore/+page.svelte` | `applyFilter` | Submits the selected filter controls to the URL. |
| | `pageHref` | Builds a link for a result page and cards/list view. |
| `frontend/src/routes/pipelines/+page.svelte` | `verifyNow` | Refreshes the read-only verification result in the UI. |

The remaining Svelte files are mostly declarative views: `+layout.svelte` provides navigation/theme/language; the home, analytics, explore, product-detail, and pipelines `+page.svelte` files render data supplied by their server loaders. The three chart components render database-derived values; none writes prices.

## Entry-point, configuration, and SQL files

| File | Role |
| --- | --- |
| `Makefile` | Shortcuts: `up` starts Compose; `frontend-rebuild` rebuilds only the UI; `status`, `verify`, `check`, `test`, `seed-export`, `seed-import`, and `stop` do what their names state. `stop` preserves volumes. |
| `docker-compose.yaml` | Connects PostgreSQL, one-off `db_init`, Prefect server, pipeline runner, and frontend on one network. The schedule defaults to paused. |
| `backend/Dockerfile` | Builds the Python image shared by the pipeline and Prefect services. |
| `backend/requirements.lock` | Pinned Python dependencies. |
| `frontend/Dockerfile` | Builds the Node/SvelteKit production image. |
| `frontend/package.json` | Frontend development, type-check, build, lint, and integration-test commands. |
| `frontend/vite.config.ts` | Vite/SvelteKit build configuration; no project business functions. |
| `frontend/eslint.config.js`, `frontend/prettier.config.js` | Frontend lint/format rules; no project business functions. |
| `frontend/src/app.d.ts` | SvelteKit type declarations; no runtime functions. |
| `.github/workflows/quality.yml` | Push/PR checks: frontend lint/build, seeded Compose stack, backend/frontend tests, and Qodana jobs. It does **not** collect retailer data or generate the seed. |
| `qodana-backend.yaml`, `qodana-frontend.yaml` | Static-analysis configuration; no runtime functions. |
| `data/initialization.sql` | Original schema initializer. |
| `data/migrations/002_midterm.sql` | Midterm schema additions. |
| `data/migrations/003_digitec_chart.sql` | Separate historical retailer price-change table. |
| `data/migrations/004_offer_tracking.sql` | Offer tracking state/reason fields. |
| `data/queries/verification.sql` | Reviewer-facing database quality checks. |
| `data/queries/catalog_stats.sql` | Product/category and catalog statistics. |
| `data/queries/digitec_poc.sql` | Digitec proof-of-concept checks. |
| `data/catalog/*.json` | Candidate URLs, manual selection, and Digitec chart mapping; not executable code. |
| `data/raw/`, `data/debug/`, `data/import/`, `data/seed/` | Retained source evidence, diagnostic HTML, manual material, and checked Parquet snapshots. Do not delete as a code cleanup. |

## Test scripts

`backend/tests/` uses offline fixtures and isolated schemas/mocks. Each `test_*` function checks the behavior described by its name; the list below names every test and helper so it is easy to locate the relevant check. `frontend/tests/dashboard.test.mjs` uses Node's test runner: `get` fetches a read-only JSON endpoint, while its 15 named `test(...)` callbacks check chart semantics, formatting, routes, API filtering, real database data, and Prefect status. Test callbacks do not trigger retailer collection.

### `backend/tests/test_catalog.py`

| Function | Short explanation |
| --- | --- |
| `CatalogueModesTests.test_catalog_initial_uses_unimported_candidates_and_raw_waiting_for_load` | Covers catalog initial uses unimported candidates and raw waiting for load. |
| `CatalogueModesTests.test_links_only_discovery_uses_listing_without_product_requests` | Covers links only discovery uses listing without product requests. |
| `CatalogueModesTests.test_initial_limits_collection_to_selected_urls` | Covers initial limits collection to selected URLs. |
| `CatalogueModesTests.test_daily_uses_db_membership_instead_of_candidate_queue` | Covers daily uses database membership instead of candidate queue. |
| `CatalogueModesTests.test_daily_next_day_fetches_same_product_then_skips_repeat` | Covers daily next day fetches same product then skips repeat. |
| `CatalogueModesTests.test_initial_rejects_duplicate_or_external_urls` | Covers initial rejects duplicate or external URLs. |
| `CatalogueModesTests.test_daily_collect_requests_products_from_database` | Covers daily collect requests products from database. |
| `CatalogueModesTests.test_daily_excludes_legacy_out_of_scope_without_deleting_it` | Covers daily excludes legacy out of scope without deleting it. |
| `CatalogueModesTests.test_initial_does_not_require_database_for_acquisition` | Covers initial does not require database for acquisition. |
| `CatalogueModesTests.test_catalog_initial_gets_imported_skus_from_database` | Covers catalog initial gets imported SKUs from database. |
| `DatabaseCatalogueTest.test_database_list_tracks_imported_offers_and_latest_observation` | Covers database list tracks imported offers and latest observation. |
| `DatabaseCatalogueTest.test_raw_is_loaded_after_first_database_import_fails` | Covers raw is loaded after first database import fails. |

### `backend/tests/test_digitec.py`

| Function | Short explanation |
| --- | --- |
| `media_fixture` | Builds a MediaMarkt match fixture. |
| `authorised_test_record` | Builds a valid authorized-source Digitec record. |
| `manual_test_files` | Creates manual Digitec HTML/chart test files. |
| `ContractTests.test_old_mockup_cannot_be_loaded` | Covers old mockup cannot be loaded. |
| `ContractTests.test_rejects_missing_authorization_seller_price_and_insecure_url` | Covers rejects missing authorization seller price and insecure url. |
| `ImportTests.setUp` | Creates isolated database/test state before each case. |
| `ImportTests.tearDown` | Removes isolated database/test state after each case. |
| `ImportTests.write` | Writes a local fixture file. |
| `ImportTests.count` | Counts matching test database rows. |
| `ImportTests.test_preview_apply_rerun_and_provenance` | Covers preview apply rerun and provenance. |
| `ImportTests.test_next_day_same_price_is_new_and_conflicting_timestamp_rejected` | Covers next day same price is new and conflicting timestamp rejected. |
| `ImportTests.test_unmatched_identifier_never_creates_product` | Covers unmatched identifier never creates product. |
| `ImportTests.test_empty_inbox_has_no_database_or_network_effect` | Covers empty inbox has no database or network effect. |
| `ImportTests.test_manual_html_and_chart_load_only_current_retail_price` | Covers manual html and chart load only current retail price. |
| `ImportTests.test_manual_chart_must_match_product_and_retail_price` | Covers manual chart must match product and retail price. |
| `ImportTests.test_older_chart_adds_only_new_change_points_and_keeps_null_gap` | Covers older chart adds only new change points and keeps null gap. |
| `ImportTests.test_chart_only_manifest_imports_history_without_inventing_observation` | Covers chart only manifest imports history without inventing observation. |

### `backend/tests/test_ingestion.py`

| Function | Short explanation |
| --- | --- |
| `fixture` | Builds a saved-source test fixture. |
| `TransformationTests.test_real_legacy_data_and_scope` | Covers real legacy data and scope. |
| `TransformationTests.test_ssd_and_ram_transformations` | Covers SSD and RAM transformations. |
| `TransformationTests.test_original_time_and_seller_preserved` | Covers original time and seller preserved. |
| `TransformationTests.test_invalid_price_gtin_timestamp` | Covers invalid price GTIN timestamp. |
| `TransformationTests.test_malformed_json_and_test_marker_rejected` | Covers malformed JSON and test marker rejected. |
| `TransformationTests.test_source_price_must_agree` | Covers source price must agree. |
| `DatabaseTests.setUp` | Creates isolated database/test state before each case. |
| `DatabaseTests.tearDown` | Removes isolated database/test state after each case. |
| `DatabaseTests.count` | Counts matching test database rows. |
| `DatabaseTests.put` | Inserts a controlled test record. |
| `DatabaseTests.modified` | Produces a changed fixture for a conflict test. |
| `DatabaseTests.test_schema_repeat_and_empty_verification` | Covers schema repeat and empty verification. |
| `DatabaseTests.test_real_ingestion_sql_and_repeat` | Covers real ingestion SQL and repeat. |
| `DatabaseTests.test_same_observation_different_file_no_duplicate` | Covers same observation different file no duplicate. |
| `DatabaseTests.test_same_price_next_day_is_new_observation` | Covers same price next day is new observation. |
| `DatabaseTests.test_backfill_preserves_original_time` | Covers backfill preserves original time. |
| `DatabaseTests.test_conflicting_observation_not_overwritten` | Covers conflicting observation not overwritten. |
| `DatabaseTests.test_identifier_disagreement_rejected` | Covers identifier disagreement rejected. |
| `DatabaseTests.test_technical_conflict_rolls_back` | Covers technical conflict rolls back. |
| `DatabaseTests.test_missing_identifiers_do_not_merge_names` | Covers missing identifiers do not merge names. |
| `DatabaseTests.test_rejected_file_does_not_stop_valid_file` | Covers rejected file does not stop valid file. |
| `DatabaseTests.test_concurrent_rerun` | Covers concurrent rerun. |

### `backend/tests/test_mediamarkt.py`

| Function | Short explanation |
| --- | --- |
| `html` | Builds MediaMarkt HTML for a parser test. |
| `url` | Builds a test product URL. |
| `record` | Builds a test Raw record. |
| `report` | Builds a test report. |
| `ParsingTests.test_gpu_payload_and_clock_semantics` | Covers GPU payload and clock semantics. |
| `ParsingTests.test_strict_gpu_board_partner_and_brand_scope` | Covers strict GPU board partner and brand scope. |
| `ParsingTests.test_strict_ram_and_ssd_brands` | Covers strict RAM and SSD brands. |
| `ParsingTests.test_listing_prefilter_avoids_obvious_off_scope_requests` | Covers listing prefilter avoids obvious off scope requests. |
| `ParsingTests.test_ram_kit_capacity_and_units` | Covers RAM kit capacity and units. |
| `ParsingTests.test_ssd_selects_correct_variant_and_converts_tb` | Covers SSD selects correct variant and converts TB. |
| `ParsingTests.test_contradictory_source_is_reviewed` | Covers contradictory source is reviewed. |
| `ParsingTests.test_unsupported_product_and_unproven_condition` | Covers unsupported product and unproven condition. |
| `ParsingTests.test_missing_product_cannot_use_recommendation` | Covers missing product cannot use recommendation. |
| `ParsingTests.test_nonfinite_numbers_and_undefined_in_strings` | Covers nonfinite numbers and undefined in strings. |
| `ParsingTests.test_schema_keys_match_postgres` | Covers schema keys match postgres. |
| `CatalogueTests.test_listing_deduplicates_and_reports_pages` | Covers listing deduplicates and reports pages. |
| `CatalogueTests.test_daily_rerun_makes_no_product_requests` | Covers daily rerun makes no product requests. |
| `CatalogueTests.test_error_keeps_url_and_next_product_continues` | Covers error keeps URL and next product continues. |
| `CatalogueTests.test_lock_and_atomic_catalogue` | Covers lock and atomic catalogue. |
| `CatalogueTests.test_recovers_observation_written_before_catalogue_commit` | Covers recovers observation written before catalogue commit. |
| `CatalogueTests.test_pagination_cursor_is_saved_and_repeats_detected` | Covers pagination cursor is saved and repeats detected. |
| `CatalogueTests.test_url_identity_and_domain` | Covers url identity and domain. |
| `HttpTests.test_disconnection_is_network_error_without_automatic_retry` | Covers disconnection is network error without automatic retry. |
| `HttpTests.test_blocked_requests_abort_without_retry` | Covers blocked requests abort without retry. |
| `HttpTests.test_redirect_checks_robots_at_each_hop` | Covers redirect checks robots at each hop. |
| `HttpTests.test_budget_stops_before_request` | Covers budget stops before request. |

### `backend/tests/test_orchestration.py`

| Function | Short explanation |
| --- | --- |
| `OrchestrationTests.test_parameterless_prefect_run_defaults_to_daily` | Covers parameterless prefect run defaults to daily. |
| `OrchestrationTests.test_prefect_form_has_typed_defaults_and_explanations` | Covers prefect form has typed defaults and explanations. |
| `OrchestrationTests.test_manual_commands_route_to_the_same_flow` | Covers manual commands route to the same flow. |
| `OrchestrationTests.test_discovery_uses_existing_collector_links_only` | Covers discovery uses existing collector links only. |
| `OrchestrationTests.test_discovery_flow_never_transforms_or_loads` | Covers discovery flow never transforms or loads. |
| `OrchestrationTests.test_serve_rejects_discovery_and_initial` | Covers serve rejects discovery and initial. |
| `OrchestrationTests.test_no_new_live_products_are_reported_as_zero` | Covers no new live products are reported as zero. |
| `OrchestrationTests.test_replay_does_not_call_collector` | Covers replay does not call collector. |
| `OrchestrationTests.test_daily_imports_authorised_digitec_files_but_replay_does_not` | Covers daily imports authorised digitec files but replay does not. |
| `OrchestrationTests.test_manual_daily_sku_filters_database_products_before_collection` | Covers manual daily SKU filters database products before collection. |
| `OrchestrationTests.test_manual_sku_cannot_be_used_for_scheduled_or_replay_runs` | Covers manual SKU cannot be used for scheduled or replay runs. |
| `OrchestrationTests.test_failed_live_collection_loads_existing_then_fails` | Covers failed live collection loads existing then fails. |
| `OrchestrationTests.test_partial_daily_reports_fresh_imports_before_failed_state` | Covers partial daily reports fresh imports before failed state. |
| `OrchestrationTests.test_zero_accepted_files_fails_even_when_db_has_data` | Covers zero accepted files fails even when database has data. |

### `backend/tests/test_seed.py`

| Function | Short explanation |
| --- | --- |
| `SeedTests.test_export_import_preserves_observation_and_refuses_overwrite` | Covers export import preserves observation and refuses overwrite. |
| `SeedTests.test_newest_bundle_uses_manifest_timestamp_not_name_or_mtime` | Covers newest bundle uses manifest timestamp not name or mtime. |

### `backend/tests/test_swisshardware.py`

| Function | Short explanation |
| --- | --- |
| `page` | Builds a SwissHardware product-page fixture. |
| `SwissHardwareCatalogTests.test_listing_contains_only_unique_positive_price_product_links` | Covers listing contains only unique positive price product links. |
| `SwissHardwareCatalogTests.test_rerun_preserves_manual_selection_and_never_needs_http` | Covers rerun preserves manual selection and never needs HTTP. |
| `SwissHardwareCatalogTests.test_pagination_merges_pages_and_deduplicates_products` | Covers pagination merges pages and deduplicates products. |
| `SwissHardwareCatalogTests.test_saved_pages_use_real_identifiers_and_seller` | Covers saved pages use real identifiers and seller. |
| `SwissHardwareCatalogTests.test_scope_rejects_other_brands_and_categories` | Covers scope rejects other brands and categories. |
| `SwissHardwareCatalogTests.test_product_page_manufacturer_confirms_or_rejects_title_alias` | Covers product page manufacturer confirms or rejects title alias. |
| `SwissHardwareCatalogTests.test_all_listing_links_remain_candidates_until_detail_review` | Covers all listing links remain candidates until detail review. |
| `SwissHardwareCatalogTests.test_same_day_selected_captures_make_no_http_requests` | Covers same day selected captures make no HTTP requests. |
| `SwissHardwareCatalogTests.test_failed_product_request_still_consumes_the_daily_cap` | Covers failed product request still consumes the daily cap. |
| `SwissHardwareCatalogTests.test_failed_product_is_not_retried_on_same_day` | Covers failed product is not retried on same day. |
| `SwissHardwareCatalogTests.test_429_stops_remaining_products_and_all_same_day_reruns` | Covers 429 stops remaining products and all same day reruns. |
| `SwissHardwareCatalogTests.test_interrupted_request_blocks_same_day_without_http` | Covers interrupted request blocks same day without HTTP. |
| `SwissHardwareCatalogTests.test_robots_429_blocks_same_day_before_product_requests` | Covers robots 429 blocks same day before product requests. |
| `SwissHardwareCatalogTests.test_daily_cap_counts_only_uncaptured_urls` | Covers daily cap counts only uncaptured URLs. |
| `SwissHardwareCatalogTests.test_selected_saved_import_is_idempotent_in_isolated_schema` | Covers selected saved import is idempotent in isolated schema. |
| `SwissHardwareCatalogTests.test_missing_mpn_offer_is_stored_but_not_tracked_daily` | Covers missing MPN offer is stored but not tracked daily. |
| `SwissHardwareCatalogTests.test_exact_ean_and_mpn_link_existing_product_without_overwriting_specs` | Covers exact EAN and MPN link existing product without overwriting specs. |

### `frontend/tests/dashboard.test.mjs`

`get` fetches a read-only JSON endpoint and returns both response and parsed body. Each named `test(...)` callback below is one test function:

| Test callback | Short explanation |
| --- | --- |
| `single and empty histories never become invented lines` | A single or missing measurement stays a point/empty chart, not a fabricated trend. |
| `historical price gaps stay unavailable, and the 90-day window keeps the effective price` | Unavailable Digitec intervals remain gaps and a range retains the last effective prior value. |
| `MediaMarkt out-of-stock intervals use only recorded availability` | Shading requires explicit source availability. |
| `CHF formatting uses real values` | CHF formatting handles actual numbers and missing values. |
| `language changes UI labels without changing product identifiers or CHF values` | Translation changes labels only. |
| `home page uses real featured history and a product-first layout` | The landing page renders real product history and navigation. |
| `product API paginates and filters real database rows` | Search, filters, sorting, page size, and SQL-injection input behave safely. |
| `explore keeps selected page size and view across filtered results` | Filters preserve list/cards and page size in the URL. |
| `product detail preserves offer-specific history and handles missing IDs` | Detail rows stay linked to offers and invalid IDs fail appropriately. |
| `Digitec price changes are returned separately from daily observations` | Chart history is distinct from observed daily prices. |
| `manually mapped Digitec histories are discoverable without false daily prices` | Manual chart imports are visible without inventing a current Digitec quote. |
| `read-only verification reports valid PostgreSQL observations` | The verification API reports real, quality-checked rows. |
| `capacity charts use PostgreSQL prices and hardware capacities` | Capacity charts use database values rather than demo data. |
| `historical analytics show sourced examples and annualized price-change rates` | History examples, annotations, and yearly change rates use sourced points. |
| `pipeline page reports Prefect state and no live start controls` | The UI reflects paused/active deployment state without exposing a live-run button. |
