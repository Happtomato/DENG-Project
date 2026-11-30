-- Replace project and dataset with the confirmed Terraform configuration.
-- Set the date range to include your actual capture days.
DECLARE first_day DATE DEFAULT DATE_SUB(CURRENT_DATE('Europe/Zurich'), INTERVAL 7 DAY);
DECLARE last_day DATE DEFAULT CURRENT_DATE('Europe/Zurich');

SELECT observed_date, source, category, COUNT(*) AS offers
FROM `your-gcp-project-id.deng_prices.fact_daily_price`
WHERE observed_date BETWEEN first_day AND last_day
GROUP BY observed_date, source, category
ORDER BY observed_date, source, category;

-- Expect zero rows.
SELECT observed_date, source, sku, COUNT(*) AS copies
FROM `your-gcp-project-id.deng_prices.fact_daily_price`
WHERE observed_date BETWEEN first_day AND last_day
GROUP BY observed_date, source, sku
HAVING COUNT(*) > 1;

-- Expect zero rows.
SELECT *
FROM `your-gcp-project-id.deng_prices.fact_daily_price`
WHERE observed_date BETWEEN first_day AND last_day
  AND (price_chf <= 0 OR DATE(observed_at, 'Europe/Zurich') != observed_date
       OR NOT STARTS_WITH(raw_uri, 'gs://') OR LENGTH(raw_sha256) != 64);

-- Example trend for one RAM offer, showing availability alongside its price.
SELECT observed_date, product_name, price_chf, availability, raw_uri
FROM `your-gcp-project-id.deng_prices.fact_daily_price`
WHERE observed_date BETWEEN first_day AND last_day
  AND source = 'mediamarkt' AND sku = '2230728'
ORDER BY observed_date;
