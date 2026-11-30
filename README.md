# DENG PC Price Lab

PC Price Lab tracks Swiss GPU, desktop RAM and internal NVMe SSD prices.
The default product view puts actively tracked MediaMarkt offers first.
Historical offers from other sources remain queryable.

MediaMarkt → original captures in Google Cloud Storage → validation and
transformation → BigQuery → local SvelteKit frontend.

The local collector requests only the fixed active MediaMarkt selection at
03:00 Europe/Zurich and uploads the original responses to GCS. It then triggers
Cloud Run for processing. Cloud Scheduler provides a source-free 03:10 fallback.
MediaMarkt currently returns HTTP 403 to direct Cloud Run source requests.
The frontend and manual reviewer runs remain local.
The instructor has confirmed that automated source retrieval and orchestration
may run in local Docker. This pipeline retrieves its source pages automatically;
manual placement of downloaded files is not part of the daily production path.

- [Reviewer setup and tests](docs/REVIEWER_SETUP.md)
- [Final architecture and operation](docs/FINAL_CLOUD.md)
- [MediaMarkt scope and parser](docs/MEDIAMARKT.md)
- [Data retention and archive](data/README.md)
- [Midterm setup and assessment evidence](docs/midterm/README.md)
- [Documentation map](docs/README.md)

## Frontend

Place the dedicated read-only reviewer cloud credential in `work/reviewer-cloud.json`
as described in the reviewer setup, then:

```sh
make review-up
```

Open http://localhost:3000. The website has no login. Its server uses a separate,
temporary read-only Google Cloud service account. Personal ADC credentials are
not shared with reviewers, and the cloud credential never reaches the browser.

## Manual checks

```sh
make verify
make test
# Optional separate one-product SwissHardware collector test:
make swiss-review
```

Cloud execution, local replay and expected counts are documented in the
reviewer guide. Starting the frontend does not start another local daily scraper.
The local PostgreSQL snapshot, Midterm source evidence and test fixtures remain
available. Superseded post-Midterm captures are recoverable from the checksum
verified GCS archive instead of being duplicated in Git.
