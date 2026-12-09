# MediaMarkt retailer adapter

The current Final entry point is `backend.cloud.daily`: the local source flow reads
its fixed active selection from BigQuery, uploads original captures to GCS and
invokes cloud transformation. See [Final operation](FINAL_CLOUD.md) and
[reviewer commands](REVIEWER_SETUP.md). The retailer adapter uses `collector.py`,
`parser.py` and the validated `scope.json`. Legacy INITIAL/DAILY/discovery commands
through `backend.flow` remain for the retained Midterm pipeline; their local
PostgreSQL behavior is described below, not the Final daily control path.

## Product pages and parsing

The adapter reads public German-language product pages at `https://www.mediamarkt.ch/de/product/...-<SKU>.html`. `Client.get_html()` checks the domain, SKU, robots.txt, redirects, and HTML content type. `Client.request()` uses a 20-second timeout for socket inactivity, no automatic retry, and a configurable delay or the longer robots.txt interval. The Final collector explicitly uses at least five seconds between requests; the legacy adapter default is three seconds. HTTP 401/403/429/503 stops the batch. Host sleep can interrupt a request for much longer; the [daily audit](evidence/phase5_2/audit.md) documents an earlier case, and the [midterm audit](MIDTERM_AUDIT.md) covers 21 October.

`parser.parse_html()` selects the Product JSON-LD that matches the URL SKU, including nested Product objects. Recommendations with a different SKU are ignored. Price, CHF currency, and seller come from the selected JSON-LD offer. Specifications come from the embedded Apollo state for that same product, without executing JavaScript or calling private APIs. Category and details require source evidence; a title alone cannot justify an uncertain variant match.

`scope_decision()` additionally requires:

- **GPU:** AMD or MSI board brands, or ASUS with a confirmed ROG line; confirmed GeForce RTX 3000+ or Radeon RX 6000+. An AMD chip in another board brand is insufficient; ASUS Prime/Dual/TUF is outside the chosen ROG scope.
- **RAM:** G.Skill, Kingston, or Corsair; confirmed DDR4/DDR5 desktop DIMM, 8–64 GB. SO-DIMM and server/ECC memory are excluded.
- **SSD:** Samsung, Western Digital, or Kingston; internal NVMe, confirmed PCIe 3.0/4.0/5.0, 256–4000 GB.
- **Condition:** New. Missing or conflicting evidence is reviewed; clearly unsupported hardware is excluded.

Transformation checks identity, prices, timestamps, and technical fields again. A collector-level acceptance does not prove a successful PostgreSQL import. Retailer platform and actual seller remain separate; an unknown seller stays unknown.

## Historical Midterm discovery and pagination

The parser is not limited to one URL; its fixed GPU example is a test fixture. Normal INITIAL uses the manual selection or candidates in `data/catalog/mediamarkt.json`; DAILY uses URLs from PostgreSQL. `discover()` reads product links and IDs from category pages. `listing()` checks completeness and the last page. Pagination uses `?page=N`, a saved cursor, and page signatures to detect repeated pages.

Six retained listing captures from 15 October cover two pages per category and yielded 24 distinct URLs in each category. Their advertised page counts (GPU 20, RAM 25, SSD 4) are historical source values, not a guarantee of current catalog size or successfully importable products. There has been no large category crawl for this project.

## Historical Midterm INITIAL and DAILY

`select_initial()` registers only selected URLs; it does not fetch every discovered candidate. The manual selection contains two GPUs, three RAM products, and three SSDs. Listing titles are a conservative prefilter; the actual product page determines scope. The two GPU URLs were validated and imported during a small run on 16 October.

`select_daily()` uses offer membership, URLs, and the latest successful observation from PostgreSQL. It skips older offers now outside the active scope. The JSON catalog retains discovery candidates and fetch errors but does not define DAILY's product set. HTTP errors never delete offers or prices. A same-day rerun uses the same Raw file; a new day's successful fetch receives its real observation timestamp. REPLAY interprets saved Raw files under the scope recorded with them, preserving historical observations.

Historical counts for known, fetched, validated, and imported products are in [the phase 3.5 report](archive/PHASE3_5.md). For current counts, run `backend.flow catalog` and `backend.flow verify`. Raw files, saved HTML, and fixtures remain available. The former single-product CLI and `inspect.py` were removed when their duplicate fetch/write paths became unnecessary.

## Current tracking and expanded-scope review

The active BigQuery selection contains nineteen MediaMarkt listings. The local
17:00 source service uploads raw data and a completed manifest to GCS and invokes
source-free Cloud Run processing. Cloud Scheduler repeats processing at 17:10.
Direct Cloud Run collection returned HTTP 403 and is outside the active path.

`scope.json` remains the validated production rule set. The separately named
`scope_candidate.json` includes additional consumer board, RAM and SSD brands
for review. When ASUS itself is explicitly allowed in the candidate config,
Dual/TUF boards can pass the brand rule; the original ASUS ROG-only config keeps
its previous behaviour. Scope/identity validation is still needed before a
candidate enters the daily tracking table. An initial 18-URL sample and its
MPN eligibility results are documented under `docs/evidence/final/`.

## Source characteristics and loading decision

Source: public German-language MediaMarkt Switzerland HTML product pages, including
Product JSON-LD and product-specific embedded Apollo specification data. No private
API or browser-authenticated account is used. Formats and field names can change;
prices, seller and availability are optional or ambiguous in some source responses.
The parser validates identity against the selected URL SKU before accepting data.

The Final batch is deliberately incremental: only the 19 existing selected listings
are requested once per Zurich day, never a full-catalog daily crawl. Each new day
captures the then-current price with its actual observation time; within-day reruns
reuse the original GCS object. This limits source load and avoids fabricated
historical observations. Expected volume is up to 19 raw page documents and 19
price rows per day, plus robots.txt, a manifest and operational metadata. HTML byte
sizes vary by source page. GPU/RAM/SSD coverage is 2/1/16 and is not representative.

Risks include removed listings, SKU-changing redirects, missing manufacturer MPNs,
conflicting specifications, non-CHF or unavailable offers, third-party sellers,
rate limits and network-dependent blocking. Direct Cloud Run requests returned
403; automated local Docker capture is the working source path. The latest dated
audit records actual source availability and downtime. Source access must be
checked again if moving the collector to a different network or later server.
