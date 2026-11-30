# Local MediaMarkt inventory, 17 November 2026

The earlier smoke test inspected one listing page per category. This inventory
started at page one in all three scoped categories.

| Category | Advertised pages visited | Distinct SKUs in the saved pages | New catalog entries |
| --- | ---: | ---: | ---: |
| GPU | 25 | 287 | 261 |
| RAM | 30 | 360 | 322 |
| Internal SSD | 4 | 38 | 9 |
| Total | 59 | 685 | 592 |

GPU page 9 returned the same twelve SKUs as page 8, including on the resumed
run. Both HTML documents are retained. Pages 10–25 yielded further listings,
but the GPU cursor records the gap and does not declare the cycle complete.
RAM and SSD reached their final pages without this gap.

The local PostgreSQL import loaded five accepted offers from the smoke test.
A Prefect INITIAL batch checked 18 candidate product pages across the three
categories and loaded four more offers. It rejected two otherwise in-scope
Corsair RAM listings (184399184 and 184403302) because their memory capacity
conflicts with the existing matched product. The conflicting captures remain
in Raw for review. After the conservative title filter, 262 candidates remain
for detail checks. The filter does not make a product eligible for loading.

Local verification found 35 active MediaMarkt offers, 31 within the current
tracking scope, zero invalid prices and zero duplicate observations. The
local Prefect deployment was READY with the cron active and the first run
queued for 18 November at 03:00 Europe/Zurich. It uses PostgreSQL, is scoped
to MediaMarkt, waits at least five seconds between requests, and limits each
run to 65 HTTP requests including robots.txt and redirects. A retailer block
or throttle stops collection. The host and its containers must stay online.
The 03:00 run itself has not executed yet.

Discovery and raw evidence are under `data/catalog/runs`,
`data/debug/mediamarkt` and `data/raw/mediamarkt`.
The local follow-up commands are in [MediaMarkt adapter](../../MEDIAMARKT.md).
This phase did not transfer local data to BigQuery.
