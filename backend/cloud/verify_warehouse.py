"""Read-only row counts and quality checks for the configured BigQuery warehouse."""
import argparse
import json
from pathlib import Path
from google.cloud import bigquery


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    cfg = json.loads(Path(args.config).read_text())
    assert cfg['project'] == 'deng-pc-components'
    client = bigquery.Client(project=cfg['project'], location='EU')
    dataset = cfg['project'] + '.' + cfg['warehouse_dataset']
    checks = f'''SELECT
    (SELECT COUNT(*) FROM `{dataset}.product`) products,
    (SELECT COUNT(*) FROM `{dataset}.retailer_product`) offers,
    (SELECT COUNT(*) FROM `{dataset}.price_history`) observations,
    (SELECT COUNT(*) FROM `{dataset}.retailer_price_change`) historical_points,
    (SELECT COUNTIF(COALESCE(is_active,TRUE)) FROM `{dataset}.tracking_selection`) tracked_mediamarkt,
    (SELECT COUNTIF(NOT is_active) FROM `{dataset}.tracking_selection`) retired_mediamarkt,
    (SELECT COUNT(*) FROM `{dataset}.price_history` WHERE price_chf<=0 OR currency<>'CHF') invalid_prices,
    (SELECT COUNT(*) FROM (SELECT retailer_product_id,collected_at FROM `{dataset}.price_history`
      GROUP BY 1,2 HAVING COUNT(*)>1)) duplicates'''
    result = dict(next(iter(client.query(checks).result())))
    print(json.dumps(result, indent=2))
    if result['invalid_prices'] or result['duplicates'] or not result['tracked_mediamarkt']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
