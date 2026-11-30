CREATE TABLE IF NOT EXISTS toppreise_history_import (
    import_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    snapshot_id bigint NOT NULL REFERENCES toppreise_snapshot(snapshot_id),
    payload_sha256 text NOT NULL,
    fetched_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payload jsonb NOT NULL,
    UNIQUE (snapshot_id, payload_sha256)
);
CREATE TABLE IF NOT EXISTS toppreise_history_point (
    import_id bigint NOT NULL REFERENCES toppreise_history_import(import_id),
    series_index smallint NOT NULL CHECK (series_index >= 0 AND series_index < 8),
    observed_at timestamptz NOT NULL,
    value numeric(12,2) CHECK (value >= 0),
    PRIMARY KEY (import_id, series_index, observed_at)
);
CREATE INDEX IF NOT EXISTS toppreise_history_import_snapshot_time_idx
    ON toppreise_history_import(snapshot_id, fetched_at DESC, import_id DESC);
