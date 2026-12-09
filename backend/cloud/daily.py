"""Refresh only the fixed MediaMarkt selection, using GCS and BigQuery."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
import time
from datetime import date
import google.auth
from google.auth.transport.requests import AuthorizedSession
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from google.cloud import bigquery
from google.api_core.exceptions import PreconditionFailed, NotFound
from prefect import flow, task, get_run_logger
from prefect.schedules import Cron
from backend.cloud.common import verified_bucket, observation, SCOPE
from backend.retailers.mediamarkt import collector as media


@task(retries=0, persist_result=False)
def capture(config, day):
    project = config['project']
    dataset = config['warehouse_dataset']
    if project != 'deng-pc-components' or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', dataset):
        raise ValueError('Unexpected warehouse project or dataset')
    warehouse = bigquery.Client(project=project, location='EU')
    rows = list(warehouse.query(f'SELECT * FROM `{project}.{dataset}.tracking_selection` WHERE COALESCE(is_active, TRUE) ORDER BY category,sku').result())
    if not rows:
        raise ValueError('The fixed tracking selection is empty')
    bucket = verified_bucket(project, config['project_number'], config['bucket'])
    client = media.Client(delay=5, max_requests=len(rows) * 2 + 2)
    captures, errors = [], []
    try:
        for row in rows:
            blob = bucket.blob(f'raw/mediamarkt/{day}/{row.sku}.json')
            if blob.exists():
                document = json.loads(blob.download_as_bytes())
            else:
                try:
                    html, url = client.get_html(row.product_url, product=True)
                except media.StopRun as error:
                    errors.append(dict(sku=row.sku, error=str(error)))
                    get_run_logger().error('Stopped source requests: %s', error)
                    break
                except (media.FetchError, media.mm.ScraperError) as error:
                    errors.append(dict(sku=row.sku, error=str(error)))
                    get_run_logger().error('Failed SKU %s: %s', row.sku, error)
                    continue
                observed = datetime.now(timezone.utc)
                if observed.astimezone(ZoneInfo('Europe/Zurich')).date().isoformat() != day:
                    raise RuntimeError('Capture crossed Zurich midnight')
                document = dict(category=row.category, sku=row.sku, url=url,
                                observed_at=observed.isoformat(), html=html)
                try:
                    blob.upload_from_string(json.dumps(document), content_type='application/json', if_generation_match=0)
                except PreconditionFailed:
                    document = json.loads(blob.download_as_bytes())
            captures.append(dict(sku=row.sku, retailer_product_id=row.retailer_product_id,
                                 brand=row.brand, mpn=row.mpn, uri=f'gs://{bucket.name}/{blob.name}'))
    finally:
        client.close()
    return dict(captures=captures, errors=errors)


@task(retries=0, persist_result=False)
def publish(config, day, selected):
    bucket = verified_bucket(config['project'], config['project_number'], config['bucket'])
    scope = json.loads(SCOPE.read_text())
    records, rejected = [], []
    for target in selected:
        blob = bucket.blob(f"raw/mediamarkt/{day}/{target['sku']}.json")
        try:
            document = json.loads(blob.download_as_bytes())
            row = observation(document, day, target['uri'], scope)
            if row['sku'] != target['sku'] or row['mpn'] != target['mpn'] or row['brand'].casefold() != target['brand'].casefold():
                raise ValueError('Capture conflicts with the selected manufacturer/MPN/SKU')
            row['retailer_product_id'] = target['retailer_product_id']
            records.append(row)
        except (ValueError, KeyError, TypeError, media.mm.ScraperError, NotFound) as error:
            rejected.append(target['sku'])
            get_run_logger().error('Rejected %s: %s', target['sku'], error)
    if not records:
        raise RuntimeError('No valid selected observations')
    warehouse = bigquery.Client(project=config['project'], location='EU')
    table = f"{config['project']}.{config['warehouse_dataset']}"
    sql = f'''BEGIN TRANSACTION;
    CREATE TEMP TABLE incoming AS SELECT
      CAST(JSON_VALUE(r,'$.retailer_product_id') AS INT64) AS retailer_product_id,
      CAST(JSON_VALUE(r,'$.price_chf') AS NUMERIC) AS price_chf,
      TIMESTAMP(JSON_VALUE(r,'$.observed_at')) AS collected_at,
      JSON_VALUE(r,'$.raw_sha256') AS raw_sha256,
      JSON_VALUE(r,'$.source_url') AS source_url,
      JSON_VALUE(r,'$.seller_name') AS seller_name,
      JSON_VALUE(r,'$.availability') AS availability,
      JSON_VALUE(r,'$.raw_uri') AS raw_uri
    FROM UNNEST(JSON_QUERY_ARRAY(@payload)) r;
    MERGE `{table}.price_history` t USING incoming s
    ON t.retailer_product_id=s.retailer_product_id AND t.collected_at=s.collected_at
    WHEN NOT MATCHED THEN INSERT
      (price_id,retailer_product_id,price_chf,collected_at,raw_sha256,source_url,seller_name,availability,currency,ingested_at)
      VALUES (FARM_FINGERPRINT(CONCAT(CAST(s.retailer_product_id AS STRING),'/',CAST(s.collected_at AS STRING))),
      s.retailer_product_id,s.price_chf,s.collected_at,s.raw_sha256,s.source_url,s.seller_name,s.availability,'CHF',CURRENT_TIMESTAMP());
    MERGE `{table}.raw_import` t USING (
      SELECT raw_sha256,ANY_VALUE(raw_uri) raw_uri FROM incoming GROUP BY raw_sha256
    ) s ON t.sha256=s.raw_sha256
    WHEN NOT MATCHED THEN INSERT (sha256,path,status,processed_at)
      VALUES (s.raw_sha256,s.raw_uri,'loaded',CURRENT_TIMESTAMP());
    MERGE `{table}.retailer_product` t USING incoming s
    ON t.retailer_product_id=s.retailer_product_id
    WHEN MATCHED THEN UPDATE SET last_seen_at=GREATEST(t.last_seen_at,s.collected_at);
    COMMIT TRANSACTION;'''
    warehouse.query(sql, job_config=bigquery.QueryJobConfig(query_parameters=[
        bigquery.ScalarQueryParameter('payload', 'STRING', json.dumps(records))])).result()
    get_run_logger().info('Published %s selected MediaMarkt observations', len(records))
    if rejected:
        raise RuntimeError(f'{len(rejected)} selected captures failed validation')


@contextmanager
def daily_lease(config, day):
    """A GCS generation precondition prevents concurrent source runs."""
    bucket = verified_bucket(config['project'], config['project_number'], config['bucket'])
    lease = bucket.blob(f'leases/mediamarkt/{day}.json')
    content = json.dumps({'started_at': datetime.now(timezone.utc).isoformat()})
    try:
        lease.upload_from_string(content, content_type='application/json', if_generation_match=0)
    except PreconditionFailed:
        lease.reload()
        if (datetime.now(timezone.utc) - lease.updated).total_seconds() <= 1800:
            raise RuntimeError('Another MediaMarkt execution owns the daily lease')
        lease.delete(if_generation_match=lease.generation)
        lease.upload_from_string(content, content_type='application/json', if_generation_match=0)
    generation = lease.generation
    try:
        yield
    finally:
        lease.delete(if_generation_match=generation)


@flow(name='DENG MediaMarkt BigQuery Daily', persist_result=False)
def daily(config_path=None, replay_day=None, use_manifest=False):
    config = read_config(config_path)
    day = replay_day or datetime.now(ZoneInfo('Europe/Zurich')).date().isoformat()
    with daily_lease(config, day):
        source_errors = []
        if use_manifest:
            bucket = verified_bucket(config['project'], config['project_number'], config['bucket'])
            manifest = json.loads(bucket.blob(f'manifests/mediamarkt/{day}.json').download_as_bytes())
            if manifest['day'] != day:
                raise ValueError('Capture manifest belongs to another day')
            selected = manifest['captures']
            source_errors = manifest['errors']
        elif replay_day:
            warehouse = bigquery.Client(project=config['project'], location='EU')
            selected = [dict(r) for r in warehouse.query(
                f"SELECT *, CONCAT('gs://{config['bucket']}/raw/mediamarkt/{day}/',sku,'.json') uri "
                f"FROM `{config['project']}.{config['warehouse_dataset']}.tracking_selection` WHERE COALESCE(is_active, TRUE)").result()]
        else:
            result = capture(config, day)
            selected = result['captures']
        publish(config, day, selected)
        if source_errors:
            raise RuntimeError(f'Partial source capture: {len(source_errors)} selected products failed')
        if not replay_day and not use_manifest and result['errors']:
            raise RuntimeError(f"Partial capture: {len(result['errors'])} selected products failed; valid observations were published")


@task(retries=0, persist_result=False)
def trigger_cloud_transform(config, day):
    credentials, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    session = AuthorizedSession(credentials)
    root = 'https://run.googleapis.com/v2/projects/deng-pc-components/locations/europe-west1'
    response = session.post(root + '/jobs/deng-mediamarkt-daily:run', json={
        'overrides': {'containerOverrides': [{'args': ['--process-only', '--day', day]}]}
    }, timeout=60)
    response.raise_for_status()
    operation = response.json()['name']
    deadline = time.monotonic() + 1200
    while time.monotonic() < deadline:
        response = session.get('https://run.googleapis.com/v2/' + operation, timeout=60)
        response.raise_for_status()
        result = response.json()
        if result.get('done'):
            if result.get('error'):
                raise RuntimeError('Cloud transformation failed: ' + result['error'].get('message', 'unknown error'))
            get_run_logger().info('Cloud transformation completed for %s', day)
            return result.get('response', {}).get('name')
        time.sleep(10)
    raise RuntimeError('Timed out waiting for Cloud Run transformation')


@flow(name='DENG Local MediaMarkt Source', persist_result=False)
def local_source(config_path):
    config = read_config(config_path)
    day = datetime.now(ZoneInfo('Europe/Zurich')).date().isoformat()
    with daily_lease(config, day):
        result = capture(config, day)
        bucket = verified_bucket(config['project'], config['project_number'], config['bucket'])
        manifest = bucket.blob(f'manifests/mediamarkt/{day}.json')
        try:
            manifest.reload()
            generation = manifest.generation
        except NotFound:
            generation = 0
        manifest.upload_from_string(json.dumps(dict(day=day, **result)),
                                    content_type='application/json', if_generation_match=generation)
    trigger_cloud_transform(config, day)
    if result['errors']:
        raise RuntimeError(f"Partial source collection: {len(result['errors'])} selected URLs failed")


def read_config(config_path=None):
    if isinstance(config_path, dict):
        return dict(config_path)
    if config_path:
        return json.loads(Path(config_path).read_text())
    return json.loads(os.environ['DENG_PIPELINE_CONFIG'])


def probe_source(config):
    warehouse = bigquery.Client(project=config['project'], location='EU')
    row = next(iter(warehouse.query(
        f"SELECT product_url,sku FROM `{config['project']}.{config['warehouse_dataset']}.tracking_selection` "
        "WHERE COALESCE(is_active,TRUE) ORDER BY category,sku LIMIT 1").result()))
    client = media.Client(delay=5, max_requests=5)
    try:
        html, url = client.get_html(row.product_url, product=True)
        parsed = media.mm.parse_html(html, url, 'public_html')
        if str(parsed['metadata']['source_product_id']) != str(row.sku):
            raise ValueError('Probe identity mismatch')
        print(f"Public product probe succeeded for selected MediaMarkt SKU {row.sku}", flush=True)
    finally:
        client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', help='Config file; otherwise read DENG_PIPELINE_CONFIG')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--serve', action='store_true')
    modes.add_argument('--serve-source', action='store_true')
    modes.add_argument('--capture-source', action='store_true')
    modes.add_argument('--process-only', action='store_true')
    modes.add_argument('--replay-day')
    modes.add_argument('--probe-source', action='store_true', help='Read one selected source page without publishing')
    parser.add_argument('--day', help='Cloud manifest day for process-only mode')
    args = parser.parse_args()
    if args.process_only:
        day = date.fromisoformat(args.day).isoformat() if args.day else datetime.now(ZoneInfo('Europe/Zurich')).date().isoformat()
        daily(args.config, replay_day=day, use_manifest=True)
    elif args.capture_source:
        local_source(args.config)
    elif args.serve_source:
        local_source.serve(name='mediamarkt-local-source', parameters={'config_path': args.config},
                           schedule=Cron('0 17 * * *', timezone='Europe/Zurich'), limit=1, pause_on_shutdown=True)
    elif args.probe_source:
        probe_source(read_config(args.config))
    elif args.serve:
        daily.serve(name='mediamarkt-bigquery-daily', parameters={'config_path': args.config},
                    schedule=Cron('0 17 * * *', timezone='Europe/Zurich'), limit=1, pause_on_shutdown=True)
    else:
        daily(args.config, replay_day=args.replay_day)


if __name__ == '__main__':
    main()
