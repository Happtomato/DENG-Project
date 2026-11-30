# PC Price Lab frontend

The SvelteKit server reads products, source histories and discovery metadata
from BigQuery in `deng-pc-components`. The default sort ranks the nineteen
active daily MediaMarkt products before historical inventory. Other sort/filter
options remain available. The browser receives application data from server
routes and never receives Google credentials.

Follow [Reviewer setup](../docs/REVIEWER_SETUP.md) for the dedicated read-only cloud credential,
expected checks and the Docker production runtime on port 3000.

For local development with Node 24:

```sh
npm ci
cp .env.example .env.local
npm run dev
```

Place the separately supplied service-account file at `../work/reviewer-cloud.json`.
For Node development, set `GOOGLE_APPLICATION_CREDENTIALS` to its absolute path.
The website has no login; the cloud identity is used only by the server.
`npm run check`, `npm run build` and `npm run test:integration` provide type,
production-build and live application checks. Run integration tests against the
running frontend; no website credentials are required. Cloud pipeline status tests require resource-view permissions and
`REVIEW_WITH_CLOUD_STATUS=true`.
