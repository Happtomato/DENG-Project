# Warehouse model and analytical decisions

## User, output and transformations

A PC buyer wants to compare like-for-like components and see how an offer's CHF
price changes. The analytical output is a price time series per identified shop
listing, filterable by category, brand and hardware capacity. Product identity is
separate from listing identity: manufacturer plus MPN identifies a component;
retailer plus retailer SKU identifies a shop listing. Missing MPNs in historical
inventory are not inferred. Every daily selected listing has a stated MPN.

The Final preserves the normalized Midterm model as a snowflake-style analytical
model. `price_history` is the measured-price fact; `retailer_price_change` is a
separate historical-event fact. Product, brand, category, retailer and listing
tables provide dimensions. Category detail tables extend the product dimension.
This avoids mixing chart events with actual daily observations and preserves
cross-retailer matching without grouping unrelated SKUs by title similarity.

The pipeline parses public HTML/JSON-LD, standardizes dates and CHF prices,
validates identity and product scope, preserves source/stock metadata and merges
validated observations. The frontend joins dimensions to these facts and computes
category/brand/capacity comparisons on demand. Curated data remains granular;
aggregations are query results rather than a second, potentially stale fact table.

## Grain of every final table

The production dataset is `deng-pc-components.deng_snapshot_20261130_120000` (EU).

| Table | One row represents | Role and analytical use |
| --- | --- | --- |
| `brand` | One named manufacturer | Product dimension lookup |
| `category` | One hardware category | GPU/RAM/SSD filtering |
| `retailer` | One retailer | Shop dimension |
| `product` | One internal hardware identity (`product_id`) | Product dimension, MPN/EAN and category |
| `retailer_product` | One retailer listing (`retailer_product_id`, retailer/SKU) | Joins a shop listing to a hardware product |
| `gpu_details` | GPU specifications for one product | Product dimension extension |
| `ram_details` | RAM specifications for one product | Capacity/type filters and CHF per GB |
| `ssd_details` | SSD specifications for one product | Capacity/interface filters and CHF per GB |
| `hardware_prices` | One observation joined to its product, category, brand and retailer at migration | Materialized migration snapshot; retained for compatibility, not refreshed by the daily path or used by the Final frontend |
| `price_history` | One measured listing price at `collected_at` | Main fact; unique listing/timestamp; CHF, stock and provenance |
| `retailer_price_change` | One source historical event per listing/`valid_from` | Separate event fact; nullable price represents an explicit no-price event |
| `raw_import` | One processed source-content SHA-256 | Lineage and import status |
| `tracking_selection` | One explicitly selected MediaMarkt listing | Daily control set with IDs, MPN and active/retired reason |
| `discovery_catalog` | One discovered MediaMarkt candidate SKU | Discovery/rejection audit, not the daily schedule |
| `schema_migration` | One applied PostgreSQL migration version | Operational snapshot metadata, not an analytical fact |
| `toppreise_snapshot` | One aggregator snapshot for a product/capture | Optional independent aggregator observation |
| `toppreise_collection_attempt` | One attempted aggregator collection | Access/failure audit, not a price |
| `toppreise_history_import` | One captured historical payload per snapshot/hash | Historical payload lineage |
| `toppreise_history_point` | One import/series-index/timestamp point | Optional independent aggregator series; never direct retailer observations |

The migration materialized the local PostgreSQL `hardware_prices` view as a
physical compatibility table. The Final frontend joins current facts/dimensions
directly, because this compatibility snapshot is not updated daily. Optional
Toppreise tables can be empty; table presence does not
mean a working scheduled Toppreise source. See the live inventory in audit evidence.

## Partitioning and clustering

The migration selects one timestamp column per timestamped table, in priority
order `collected_at`, `valid_from`, `observed_at`, `attempted_at`, `fetched_at`.
These tables use BigQuery daily time partitions. The fact history is partitioned
by UTC `collected_at`; business-day grouping uses `Europe/Zurich`, so a Zurich day
can overlap two UTC partitions. Filter timestamps directly for partition pruning.
Tables containing `product_id` or `retailer_product_id` use those columns for
clustering where available. Small untimestamped lookup tables are not partitioned.
`docs/verification.sql` queries INFORMATION_SCHEMA to inspect the actual layout.

Typical queries retrieve one offer's history over a time window, join product
specifications, or compare a category over the same window. Partitioning limits
time scans and clustering can narrow product/offer scans as the history grows.
At the current sample size, no measured cost saving is claimed; the choice is
for expected growth. Requiring a partition filter is deliberately disabled for
small whole-history checks. The frontend sets a maximum billed-byte limit.

## Quality, interpretation and limitations

New daily rows require a valid source URL/SKU/category, confirmed brand/MPN,
positive CHF price, and a capture timestamp on the requested Zurich day. Raw
HTML is preserved in GCS and linked by SHA-256 before publication. Transactional
MERGEs protect reruns by listing/timestamp, and a generation-guarded GCS lease
prevents simultaneous runs for the same day. BigQuery does not enforce the
original PostgreSQL foreign keys: verification queries check joins and duplicates.

The original inventory contains 223 products and 240 offers; only 19 selected
MediaMarkt listings are active (2 GPU, 1 RAM, 16 SSD). Historical change points
and observed prices answer different questions and must not be combined into
invented daily measurements. Missing days are gaps. Unknown availability stays
unknown. A few SSD offers dominate the sample, so category aggregates cannot be
interpreted as representative Swiss-market trends. Incomplete specifications
limit capacity comparisons. Cross-retailer comparison depends on valid product
identity; adding another source is a separate access and mapping task.
