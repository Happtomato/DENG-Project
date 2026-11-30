-- Aggregator observations remain separate from direct retailer observations.
CREATE TABLE IF NOT EXISTS toppreise_snapshot (
    snapshot_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id bigint NOT NULL REFERENCES product(product_id),
    collected_at timestamptz NOT NULL,
    raw_sha256 text NOT NULL,
    source_url text NOT NULL,
    document jsonb NOT NULL,
    UNIQUE (product_id, raw_sha256)
);
CREATE INDEX IF NOT EXISTS toppreise_snapshot_product_time_idx
    ON toppreise_snapshot(product_id, collected_at DESC);
