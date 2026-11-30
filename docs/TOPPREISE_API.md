# Toppreise MPN API

Read existing GPU, RAM and SSD products from PostgreSQL, search Toppreise by MPN,
verify brand, full MPN and EAN when available, and store offers in
`toppreise_snapshot`. Snapshots include price, delivered price, shipping,
retailer, availability and new/used condition. The NVIDIA workstation is a
parser fixture and is excluded by the category selection.

## Local startup

Use a Python environment with `backend/requirements.lock` installed. Apply
migrations through the existing database runner, then start the API:

```bash
python -c 'from dotenv import load_dotenv; load_dotenv(); from backend.database import connect,migrate; c=connect(); migrate(c); c.close()'
python -m backend.retailers.toppreise.api
```

Open <http://127.0.0.1:8010/docs>.

- `GET /products?limit=50&after_id=0` reads eligible products and MPNs.
- `POST /products/{product_id}/collect` searches and persists a verified match.
  The response includes its product URL for opening in a browser tab.
- `POST /products/{product_id}/import-html` accepts `{"url":"...","html":"..."}`
  from a saved product page. Identity checks also apply here.
- `GET /products/{product_id}/snapshots` reads the observations.
- `GET /health` checks the database connection.

The search uses HTTP requests. Ambiguous matches return HTTP 422. A Toppreise
403/429 or browser verification page stops the request and returns HTTP 503. One API process permits one
collection request at a time. Reimporting the same HTML preserves one snapshot.

## Cloud configuration

The existing database client supports `DATABASE_URL`, including PostgreSQL SSL
options, or `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` and
`POSTGRES_PASSWORD`. Environment variables take precedence over local `.env`.
Run migrations on the target database. Set `TOPPREISE_API_HOST=0.0.0.0` and
`TOPPREISE_API_PORT` for a container. Protect deployment using the hosting
platform's access controls.

## Price history and verification

Snapshots provide price observations from collection time onward. Toppreise's
historical chart loads through a separate AJAX resource. The supplied HTML
contains its URL and no historical points, so responses report
`history_status=not_loaded` and include `history_url` when available. Parsing
past chart points requires a saved response from that resource.

The parser is tested against the supplied saved HTML. Direct requests from the
agent environment returned HTTP 403 or an HTTP 200 browser verification page.
Live MPN matching and historical chart extraction therefore remain unverified.

## Historical chart JSON import

Apply migration 006 through the existing migration runner. After importing a
verified product page, send its chart payload to
POST /snapshots/{snapshot_id}/history/import-json with body {"chart": [...]}.
Read the latest import with GET /products/{product_id}/history?series_index=0.

Each series keeps its original numeric index. Unix milliseconds are converted
to UTC timestamps, and values retain cent precision. Null points are stored as
missing observations. Identical reimports create no additional points.
Imports are atomic, and historical revisions remain separate imports.

The supplied response has two unnamed series. Their meaning must be verified
before labelling them as product price or price including shipping. Chart
values are market series, with no per-retailer identifier in this response.
The import requires a CHF product snapshot. This ties the response to a
previously verified product, but the chart response itself has no product ID:
the caller must supply the chart belonging to that snapshot.

The chart POST uses the observed form fields:
pcspagdpi=<verified Toppreise product ID>, pcspagdfdt=0000-00-00,
pcspagdtd=, p_pc_ch=, lang=de. POST /products/{product_id}/collect
attempts to fetch history after saving the verified offers. A chart failure
is returned explicitly in history_status while the offer snapshot is retained.
Set ?include_history=false to collect offers alone. To retry an existing
snapshot use POST /snapshots/{snapshot_id}/history/collect.
Live automated collection remains subject to Toppreise browser verification.


Verification of the supplied POST form from this environment returned HTTP 410
Gone. The automatic request is implemented with the supplied form fields, but
a successful live chart fetch still needs verification in the user's browser
environment. JSON import/read endpoints passed a real PostgreSQL transaction
test with 774 points; the test data was rolled back.

## MediaMarkt batch and frontend

Run `python -m backend.retailers.toppreise.batch --limit 50` or call
POST /collect-mediamarkt?limit=50. Selection uses actual product links to the
MediaMarkt retailer and the GPU/RAM/SSD categories. Missing MPNs are reported,
and an upstream verification block stops further network requests. Attempt
results are stored in toppreise_collection_attempt.

The product detail page `/explore/{product_id}` reads Toppreise snapshots,
attempt status and the newest historical import from PostgreSQL. It displays
retailer item price, shipping, delivered total, availability and used/new
condition. Historical chart series remain separately labelled by index until
their upstream meanings are confirmed. Existing retailer charts keep their own
data source. A failed Toppreise request is shown with its attempt time and a
link to the product's MPN search.
