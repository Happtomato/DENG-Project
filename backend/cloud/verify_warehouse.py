"""Read-only row counts, freshness and quality checks for the BigQuery warehouse."""
import argparse
import json
from pathlib import Path
import re
from google.cloud import bigquery


def verify(cfg):
    if cfg['project'] != 'deng-pc-components' or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', cfg['warehouse_dataset']):
        raise ValueError('Unexpected project or dataset')
    client = bigquery.Client(project=cfg['project'], location='EU')
    dataset = cfg['project'] + '.' + cfg['warehouse_dataset']
    checks = f'''SELECT
    (SELECT COUNT(*) FROM `{dataset}.product`) products,
    (SELECT COUNT(*) FROM `{dataset}.retailer_product`) offers,
    (SELECT COUNT(*) FROM `{dataset}.price_history`) observations,
    (SELECT COUNT(*) FROM `{dataset}.retailer_price_change`) historical_points,
    (SELECT COUNTIF(COALESCE(is_active,TRUE)) FROM `{dataset}.tracking_selection`) tracked_mediamarkt,
    (SELECT COUNTIF(NOT is_active) FROM `{dataset}.tracking_selection`) retired_mediamarkt,
    (SELECT MAX(p.collected_at) FROM `{dataset}.price_history` p
     JOIN `{dataset}.tracking_selection` t USING(retailer_product_id)) latest_tracked_capture,
    (SELECT COUNT(*) FROM `{dataset}.price_history` WHERE price_chf IS NULL OR price_chf<=0
      OR currency IS NULL OR currency<>'CHF' OR collected_at IS NULL) invalid_prices,
    (SELECT COUNT(*) FROM (SELECT retailer_product_id,collected_at FROM `{dataset}.price_history`
      GROUP BY 1,2 HAVING COUNT(*)>1)) duplicates,
    (SELECT COUNT(*) FROM `{dataset}.price_history` p
      LEFT JOIN `{dataset}.retailer_product` rp USING(retailer_product_id)
      LEFT JOIN `{dataset}.product` product USING(product_id)
      WHERE rp.retailer_product_id IS NULL OR product.product_id IS NULL) orphan_observations'''
    result = dict(next(iter(client.query(checks).result())))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    result = verify(json.loads(Path(args.config).read_text()))
    print(json.dumps(result, indent=2, default=str))
    if any(result[key] for key in ('invalid_prices','duplicates','orphan_observations')) or result['tracked_mediamarkt'] != 19:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
