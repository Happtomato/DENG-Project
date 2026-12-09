GOOGLE_ADC_FILE ?= $(HOME)/.config/gcloud/application_default_credentials.json
export GOOGLE_ADC_FILE
GOOGLE_REVIEW_CREDENTIALS_FILE ?= $(CURDIR)/work/reviewer-cloud.json
export GOOGLE_REVIEW_CREDENTIALS_FILE

.PHONY: help up frontend-rebuild status verify check test seed-export seed-import stop

help:
	@echo "up          Start the BigQuery frontend locally"
	@echo "frontend-rebuild Build and restart only the frontend service"
	@echo "status      Show Compose services"
	@echo "verify      Read-only BigQuery verification"
	@echo "check       Python syntax, Svelte/TypeScript and frontend lint"
	@echo "test        Offline Python tests and frontend integration tests"
	@echo "seed-export Export an offline Parquet snapshot to a new directory"
	@echo "seed-import Restore the newest snapshot into an empty schema only"
	@echo "stop        Stop services without deleting volumes"

up: review-up

local-up:
	docker compose up -d --build postgres db_init

frontend-rebuild:
	docker compose -f frontend/compose.review.yaml up -d --build --force-recreate frontend

status:
	docker compose -f frontend/compose.review.yaml ps
	docker compose -f compose.cloud.yaml run --rm --no-deps daily python -m backend.cloud.status

verify:
	docker compose -f compose.cloud.yaml build daily
	docker compose -f compose.cloud.yaml run --rm --no-deps daily python -m backend.cloud.verify_warehouse --config /run/deng/pipeline-config.json

check:
	docker compose run --rm --no-deps pipeline python -m compileall -q backend
	npm --prefix frontend run check
	npm --prefix frontend run lint

test: review-restore
	docker compose build pipeline
	docker compose up -d postgres db_init
	docker compose run --rm --no-deps pipeline python -m unittest discover -s backend/tests -q
	docker compose -f frontend/compose.review.yaml --profile checks run --rm --build frontend_checks

seed-export:
	docker compose run --rm --no-deps pipeline python -m backend.flow seed-export

seed-import:
	docker compose run --rm --no-deps pipeline python -m backend.flow seed-import

stop:
	docker compose -f frontend/compose.review.yaml stop
	docker compose -f compose.cloud.yaml stop
	docker compose stop

# Optional explicit manual retailer test. It does not register a schedule.
.PHONY: swiss-review cloud-up review-up local-up
swiss-review:
	docker compose run --rm --no-deps pipeline python -m backend.retailers.swisshardware.product collect --max-products 1 --delay 5

cloud-up:
	terraform -chdir=infra init
	terraform -chdir=infra apply

review-up:
	docker compose -f frontend/compose.review.yaml up -d --build

.PHONY: local-source-up
local-source-up:
	docker compose -f compose.cloud.yaml build local_source
	docker compose -f compose.cloud.yaml --profile local-source up -d local_source

# Final reproduction uses the supplied review identity, with production read-only.
.PHONY: review-pipeline review-live review-tests review-restore
review-pipeline:
	docker compose -f compose.cloud.yaml build daily
	docker compose -f compose.cloud.yaml up -d prefect
	docker compose -f compose.cloud.yaml run --rm daily python -m backend.cloud.review_pipeline --config /run/deng/pipeline-config.json

# Explicit live source test, isolated from production. Set DAY to today's Zurich date.
review-live:
	test -n "$(DAY)" || (echo "Set DAY=YYYY-MM-DD to today's Europe/Zurich date"; exit 1)
	docker compose -f compose.cloud.yaml build daily
	docker compose -f compose.cloud.yaml up -d prefect
	docker compose -f compose.cloud.yaml run --rm daily python -m backend.cloud.review_pipeline --config /run/deng/pipeline-config.json --live --day $(DAY)

review-tests:
	docker compose -f compose.cloud.yaml build daily
	docker compose -f compose.cloud.yaml run --rm --no-deps daily python -m unittest discover -s backend/cloud/tests -v
	docker compose -f frontend/compose.review.yaml --profile checks run --rm --build frontend_checks

review-restore:
	docker compose -f compose.cloud.yaml build daily
	docker compose -f compose.cloud.yaml run --rm --no-deps -v "$(CURDIR)/data:/workspace/data" daily python -m backend.cloud.restore_archive --sources-only --manifest gs://deng-pc-components-deng-raw/migration/20261130_120000/manifest.json
