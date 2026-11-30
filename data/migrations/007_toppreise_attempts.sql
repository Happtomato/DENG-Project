CREATE TABLE IF NOT EXISTS toppreise_collection_attempt (
    attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id bigint NOT NULL REFERENCES product(product_id),
    attempted_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status text NOT NULL,
    message text
);
CREATE INDEX IF NOT EXISTS toppreise_collection_attempt_product_time_idx
    ON toppreise_collection_attempt(product_id, attempted_at DESC, attempt_id DESC);
