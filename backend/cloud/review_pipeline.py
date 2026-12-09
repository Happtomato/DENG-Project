"""Reproduce the actual GCS-to-BigQuery pipeline in the isolated review resources."""
import argparse
from datetime import date, datetime
from zoneinfo import ZoneInfo
import hashlib
import json

from google.api_core.exceptions import Conflict, PreconditionFailed
from google.cloud import bigquery, storage
from prefect import flow, task

from backend.cloud.daily import capture, daily, read_config

PROJECT = 'deng-pc-components'
REVIEW_DATASET = 'deng_review_hs26'
REVIEW_BUCKET = PROJECT + '-deng-review'
REFERENCE_TABLES = (
    'brand', 'category', 'retailer', 'product', 'retailer_product',
    'gpu_details', 'ram_details', 'ssd_details', 'tracking_selection',
    'retailer_price_change',
)


def sandbox_config(config):
    if config['project'] != PROJECT:
        raise ValueError('Review must use the confirmed DENG project')
    return {**config, 'warehouse_dataset': REVIEW_DATASET, 'bucket': REVIEW_BUCKET}


@task(retries=0, persist_result=False)
def prepare(config):
    """Copy reference tables once; initialize empty output tables with original schemas."""
    sandbox = sandbox_config(config)
    client = bigquery.Client(project=PROJECT, location='EU')
    for name in (*REFERENCE_TABLES, 'price_history', 'raw_import'):
        source = client.get_table(f"{PROJECT}.{config['warehouse_dataset']}.{name}")
        target_id = f'{PROJECT}.{REVIEW_DATASET}.{name}'
        target = bigquery.Table(target_id, schema=source.schema)
        target.time_partitioning = source.time_partitioning
        target.clustering_fields = source.clustering_fields
        try:
            client.create_table(target)
        except Conflict:
            # Repeated setup never resets previous review outputs.
            pass
        if name in REFERENCE_TABLES:
            # WRITE_EMPTY also allows a retry after setup was interrupted before loading.
            if client.get_table(target_id).num_rows == 0:
                client.query(f"SELECT * FROM `{source.full_table_id.replace(':', '.')}`",
                    job_config=bigquery.QueryJobConfig(destination=target_id,
                        write_disposition='WRITE_EMPTY')).result()
    return sandbox


@task(retries=0, persist_result=False)
def copy_archived_day(config, sandbox, day):
    """Retrieve original cloud captures automatically; no manually staged local files."""
    client = storage.Client(project=PROJECT)
    source = client.bucket(config['bucket'])
    target = client.bucket(sandbox['bucket'])
    manifest = json.loads(source.blob(f'manifests/mediamarkt/{day}.json').download_as_bytes())
    if manifest['day'] != day:
        raise ValueError('Source manifest day mismatch')
    for item in manifest['captures']:
        key = f"raw/mediamarkt/{day}/{item['sku']}.json"
        content = source.blob(key).download_as_bytes()
        blob = target.blob(key)
        try:
            blob.upload_from_string(content, content_type='application/json', if_generation_match=0)
        except PreconditionFailed:
            if hashlib.sha256(blob.download_as_bytes()).digest() != hashlib.sha256(content).digest():
                raise ValueError('Existing sandbox raw object differs')
        item['uri'] = f'gs://{target.name}/{key}'
    blob = target.blob(f'manifests/mediamarkt/{day}.json')
    payload = json.dumps(manifest)
    try:
        blob.upload_from_string(payload, content_type='application/json', if_generation_match=0)
    except PreconditionFailed:
        if json.loads(blob.download_as_bytes()) != manifest:
            raise ValueError('Existing sandbox manifest differs')
    return len(manifest['captures'])


def metrics():
    client = bigquery.Client(project=PROJECT, location='EU')
    table = f'{PROJECT}.{REVIEW_DATASET}.price_history'
    return dict(next(iter(client.query(f'''SELECT COUNT(*) observations,
        COUNTIF(price_chf IS NULL OR price_chf<=0 OR currency IS NULL OR currency<>'CHF') invalid_prices,
        (SELECT COUNT(*) FROM (SELECT retailer_product_id,collected_at FROM `{table}`
         GROUP BY 1,2 HAVING COUNT(*)>1)) duplicates FROM `{table}`''').result())))


@flow(name='DENG isolated reviewer pipeline', persist_result=False)
def review(config_path, day='2026-11-30', live=False):
    config = read_config(config_path)
    sandbox = prepare(config)
    if live:
        if day != datetime.now(ZoneInfo('Europe/Zurich')).date().isoformat():
            raise ValueError('Live mode requires today in Europe/Zurich')
        # Only this explicit mode contacts the selected retailer; never production writes.
        result = capture(sandbox, day)
        bucket = storage.Client(project=PROJECT).bucket(REVIEW_BUCKET)
        blob = bucket.blob(f'manifests/mediamarkt/{day}.json')
        try:
            blob.upload_from_string(json.dumps(dict(day=day, **result)),
                                    content_type='application/json', if_generation_match=0)
        except PreconditionFailed:
            if json.loads(blob.download_as_bytes()) != dict(day=day, **result):
                raise ValueError('Existing live manifest differs')
        expected = len(result['captures'])
    else:
        expected = copy_archived_day(config, sandbox, day)
    # Use the same Prefect flow, validation, transaction and MERGE as production.
    daily(sandbox, replay_day=day, use_manifest=True)
    first = metrics()
    daily(sandbox, replay_day=day, use_manifest=True)
    second = metrics()
    if first != second or second['duplicates'] or second['invalid_prices']:
        raise RuntimeError('Rerun or data-quality verification failed')
    client = bigquery.Client(project=PROJECT, location='EU')
    observed = next(iter(client.query(f"SELECT COUNT(*) n FROM `{PROJECT}.{REVIEW_DATASET}.price_history` "
        "WHERE DATE(collected_at,'Europe/Zurich')=@day", job_config=bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter('day','DATE',day)])).result())).n
    if observed != expected:
        raise RuntimeError(f'Expected {expected} observations for {day}, got {observed}')
    report = dict(project=PROJECT, dataset=REVIEW_DATASET, bucket=REVIEW_BUCKET,
                  day=day, day_observations=observed, safe_rerun=True, **second)
    print(json.dumps(report, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--day', default='2026-11-30', type=date.fromisoformat)
    parser.add_argument('--live', action='store_true', help='Explicit source test in sandbox; use today as --day')
    args = parser.parse_args()
    day = args.day if isinstance(args.day,str) else args.day.isoformat()
    review(args.config, day, args.live)


if __name__ == '__main__':
    main()
