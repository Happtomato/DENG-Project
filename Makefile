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
	docker compose -f compose.cloud.yaml run --rm --no-deps daily python -m backend.cloud.verify_warehouse --config /run/deng/pipeline-config.json

check:
	docker compose run --rm --no-deps pipeline python -m compileall -q backend
	npm --prefix frontend run check
	npm --prefix frontend run lint

test:
	docker compose build pipeline
	docker compose up -d postgres db_init
	docker compose run --rm --no-deps pipeline python -m unittest discover -s backend/tests -q
	DASHBOARD_TEST_URL=http://127.0.0.1:3000 npm --prefix frontend run test:integration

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
	docker compose -f compose.cloud.yaml --profile local-source up -d local_source
