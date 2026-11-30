"""Snapshot all local PostgreSQL tables through GCS into a new BigQuery dataset."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

from google.cloud import bigquery, storage
from google.api_core.exceptions import PreconditionFailed
from backend.cloud.common import verified_bucket

ROOT = Path(__file__).resolve().parents[2]
TYPES = {
    "bigint": "INT64", "integer": "INT64", "smallint": "INT64",
    "numeric": "NUMERIC", "boolean": "BOOL", "timestamp with time zone": "TIMESTAMP",
    "timestamp without time zone": "DATETIME", "date": "DATE",
    "jsonb": "JSON", "json": "JSON", "text": "STRING", "character varying": "STRING",
}


def psql(sql):
    return subprocess.check_output([
        "docker", "compose", "exec", "-T", "postgres", "sh", "-c",
        'exec psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -v ON_ERROR_STOP=1',
    ], input=sql.encode(), cwd=ROOT).decode()


def upload(blob, content, content_type):
    try:
        blob.upload_from_string(content, content_type=content_type, if_generation_match=0, timeout=120)
    except PreconditionFailed:
        if hashlib.sha256(blob.download_as_bytes()).hexdigest() != hashlib.sha256(content).hexdigest():
            raise RuntimeError(f"Existing object differs: {blob.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "infra/pipeline-config.json")
    parser.add_argument("--snapshot", required=True, help="New immutable dataset suffix, e.g. 20261130_120000")
    args = parser.parse_args()
    if not args.snapshot.replace("_", "").isdigit():
        raise ValueError("Snapshot must contain only digits and underscores")
    cfg = json.loads(args.config.read_text())
    bucket = verified_bucket(cfg["project"], cfg["project_number"], cfg["bucket"])
    client = bigquery.Client(project=cfg["project"], location="EU")
    dataset_id = f'{cfg["project"]}.deng_snapshot_{args.snapshot}'
    # A new dataset makes cutover explicit and leaves existing warehouse data intact.
    ds = bigquery.Dataset(dataset_id)
    ds.location = "EU"
    client.create_dataset(ds)
    folder = ROOT / "work/migration" / args.snapshot
    folder.mkdir(parents=True, exist_ok=True)
    sql = """SELECT json_agg(row_to_json(c)) FROM
    (SELECT table_name,column_name,data_type,is_nullable FROM information_schema.columns
    WHERE table_schema='public' ORDER BY table_name,ordinal_position) c;"""
    columns = json.loads(psql(sql))
    grouped = defaultdict(list)
    for column in columns:
        grouped[column["table_name"]].append(column)
    # One PostgreSQL transaction captures all tables at the same logical instant.
    statements = ["BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;"]
    for table in grouped:
        statements.append(f"""SELECT json_build_object('table','{table}','rows',
          COALESCE(json_agg(row_to_json(t)), '[]'::json)) FROM "{table}" t;""")
    statements.append("COMMIT;")
    exports = {}
    for line in psql("\n".join(statements)).splitlines():
        if line.startswith("{"):
            export = json.loads(line)
            exports[export["table"]] = export["rows"]
    report = {"project": cfg["project"], "dataset": dataset_id,
              "captured_at": datetime.now(timezone.utc).isoformat(), "tables": {}}
    for table, fields in grouped.items():
        rows = exports[table]
        schema = [bigquery.SchemaField(c["column_name"], TYPES[c["data_type"]],
                   mode="NULLABLE" if c["is_nullable"] == "YES" else "REQUIRED") for c in fields]
        payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode()
        (folder / f"{table}.ndjson").write_bytes(payload)
        name = f"migration/{args.snapshot}/postgres/{table}.ndjson"
        upload(bucket.blob(name), payload, "application/x-ndjson")
        target = bigquery.Table(f"{dataset_id}.{table}", schema=schema)
        timestamps = [c["column_name"] for c in fields if c["data_type"] == "timestamp with time zone"]
        partition = next((x for x in ("collected_at", "valid_from", "observed_at", "attempted_at", "fetched_at") if x in timestamps), None)
        if partition:
            target.time_partitioning = bigquery.TimePartitioning(field=partition)
        cluster = [c["column_name"] for c in fields if c["column_name"] in {"product_id", "retailer_product_id"}]
        if cluster:
            target.clustering_fields = cluster
        client.create_table(target)
        if rows:
            client.load_table_from_uri(f"gs://{bucket.name}/{name}", target,
                job_config=bigquery.LoadJobConfig(schema=schema, source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON)).result()
        count = next(iter(client.query(f"SELECT COUNT(*) AS n FROM `{dataset_id}.{table}`").result())).n
        if count != len(rows):
            raise RuntimeError(f"Count mismatch for {table}")
        report["tables"][table] = {"rows": count, "sha256": hashlib.sha256(payload).hexdigest()}
        print(table, count, flush=True)
    # The discovery catalog becomes queryable in the frontend as well.
    catalog = json.loads((ROOT / "data/catalog/mediamarkt.json").read_text())
    candidates = [dict(retailer_sku=str(r.get("retailer_sku", "")),
                       **{key: r.get(key) or None for key in ("title", "category", "status", "reason", "last_attempt_at")})
                  for r in catalog["products"].values()]
    schema = [bigquery.SchemaField(key, "STRING") for key in candidates[0]]
    client.load_table_from_json(candidates, f"{dataset_id}.discovery_catalog",
                               job_config=bigquery.LoadJobConfig(schema=schema)).result()

    files = [p for base in ("raw", "debug", "catalog", "import", "seed")
             for p in (ROOT / "data" / base).rglob("*")
             if p.is_file() and p.suffix not in {".lock", ".tmp"}]
    def archive(path):
        content = path.read_bytes()
        sha = hashlib.sha256(content).hexdigest()
        key = f"migration/{args.snapshot}/files/{path.relative_to(ROOT).as_posix()}"
        upload(bucket.blob(key), content, "application/octet-stream")
        return {"path": path.relative_to(ROOT).as_posix(), "sha256": sha, "bytes": len(content), "uri": f"gs://{bucket.name}/{key}"}
    with ThreadPoolExecutor(max_workers=4) as executor:
        report["files"] = list(executor.map(archive, files))
    upload(bucket.blob(f"migration/{args.snapshot}/manifest.json"), json.dumps(report).encode(), "application/json")
    (ROOT / "docs/evidence/final/bigquery-migration.json").write_text(json.dumps(report, indent=2) + "\n")
    print("VERIFIED DATASET", dataset_id, flush=True)


if __name__ == "__main__":
    main()
