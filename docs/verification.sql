-- BigQuery Standard SQL. Production checks are SELECT-only.
-- In the BigQuery editor select project deng-pc-components and location EU.
-- For a sandbox review replace deng_snapshot_20261130_120000 with deng_review_hs26.

-- Selection: expect active 19 (GPU 2, RAM 1, SSD 16), retired 4.
SELECT category, COALESCE(is_active, TRUE) active, COUNT(*) offers
FROM `deng-pc-components.deng_snapshot_20261130_120000.tracking_selection`
GROUP BY 1,2 ORDER BY 1,2;

-- Freshness: check the actual capture dates; a gap is not a zero price.
SELECT DATE(p.collected_at,'Europe/Zurich') observed_date, t.category,
       COUNT(*) observations, MAX(p.collected_at) latest_capture
FROM `deng-pc-components.deng_snapshot_20261130_120000.price_history` p
JOIN `deng-pc-components.deng_snapshot_20261130_120000.tracking_selection` t
USING (retailer_product_id)
WHERE p.collected_at >= TIMESTAMP('2026-11-01')
GROUP BY 1,2 ORDER BY 1 DESC,2;

-- Quality and reruns: expect zero rows.
SELECT retailer_product_id, collected_at, COUNT(*) copies
FROM `deng-pc-components.deng_snapshot_20261130_120000.price_history`
GROUP BY 1,2 HAVING COUNT(*)>1;

-- Expect zero rows. Missing values must also fail, not pass via SQL NULL logic.
SELECT price_id, retailer_product_id, collected_at, price_chf, currency
FROM `deng-pc-components.deng_snapshot_20261130_120000.price_history`
WHERE price_chf IS NULL OR price_chf<=0 OR currency IS NULL OR currency<>'CHF'
   OR collected_at IS NULL;

-- Offer/product referential integrity: expect zero.
SELECT COUNT(*) orphan_observations
FROM `deng-pc-components.deng_snapshot_20261130_120000.price_history` p
LEFT JOIN `deng-pc-components.deng_snapshot_20261130_120000.retailer_product` rp
USING (retailer_product_id)
LEFT JOIN `deng-pc-components.deng_snapshot_20261130_120000.product` product
USING (product_id)
WHERE rp.retailer_product_id IS NULL OR product.product_id IS NULL;

-- Daily captured provenance: expect zero rows for new MediaMarkt captures.
SELECT p.retailer_product_id, p.collected_at, p.raw_sha256, r.path
FROM `deng-pc-components.deng_snapshot_20261130_120000.price_history` p
JOIN `deng-pc-components.deng_snapshot_20261130_120000.tracking_selection` t
USING (retailer_product_id)
LEFT JOIN `deng-pc-components.deng_snapshot_20261130_120000.raw_import` r
ON r.sha256=p.raw_sha256
WHERE p.collected_at>=TIMESTAMP('2026-11-30')
  AND (r.sha256 IS NULL OR LENGTH(p.raw_sha256)<>64
       OR NOT STARTS_WITH(r.path,'gs://'));

-- Small analytical example: compare only genuinely observed prices.
-- These are observations, not an equally weighted market index or daily imputation.
SELECT t.category, t.sku, t.brand, t.mpn,
       DATE(p.collected_at,'Europe/Zurich') day,
       p.price_chf, p.availability
FROM `deng-pc-components.deng_snapshot_20261130_120000.price_history` p
JOIN `deng-pc-components.deng_snapshot_20261130_120000.tracking_selection` t
USING (retailer_product_id)
WHERE p.collected_at>=TIMESTAMP('2026-11-01')
ORDER BY t.category,t.sku,p.collected_at;

-- Actual table partitioning/clustering choices.
SELECT table_name,column_name,data_type,is_partitioning_column,
       clustering_ordinal_position
FROM `deng-pc-components.deng_snapshot_20261130_120000.INFORMATION_SCHEMA.COLUMNS`
WHERE is_partitioning_column='YES' OR clustering_ordinal_position IS NOT NULL
ORDER BY table_name,ordinal_position;
