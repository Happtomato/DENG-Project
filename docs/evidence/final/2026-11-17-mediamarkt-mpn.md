# Local MediaMarkt MPN selection, 17 November 2026

Seven Prefect INITIAL batches checked all 262 candidates remaining after the
listing title filter. The requests included `robots.txt`, with at least five
seconds between HTTP requests.

| Category | Product pages checked | Missing manufacturer MPN | New offers loaded |
| --- | ---: | ---: | ---: |
| GPU | 29 | 16 | 0 |
| RAM | 227 | 124 | 0 |
| Internal SSD | 6 | 1 | 2 |
| Total | 262 | 141 | 2 |

Three SSD pages passed scope and MPN checks. PostgreSQL rejected SKU
`2277146` because its capacity conflicts with the matched product. The new
offers `2277150` and `2290495` were loaded. The original captures and
decisions remain in the catalog and Raw evidence.

The [selection snapshot](../../../data/catalog/mediamarkt_mpn_selection.json)
contains 23 offers with distinct manufacturer/MPN pairs: 2 GPU, 1 RAM and
20 SSD. It was generated from the MPN-filtered local PostgreSQL catalog. The
database verification returned zero invalid prices and duplicate observations.
Legacy observations remain available. The MediaMarkt Prefect deployment was
READY with the 03:00 Europe/Zurich schedule active and the MPN policy enabled.
The daily runner reads PostgreSQL rather than the snapshot. This work did not
change BigQuery.
