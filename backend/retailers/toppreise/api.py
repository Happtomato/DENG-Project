"""Run with uvicorn backend.retailers.toppreise.api:app --host 127.0.0.1 --port 8010."""
import hashlib
import json
import threading
from datetime import datetime, timezone
from typing import Annotated, Any

import requests
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from backend.database import connect
from .client import LookupError, ToppreiseClient, matches_product
from .parser import parse_product, safe_url
from .history import save_history

app = FastAPI(title="Toppreise MPN API", version="1.0.0")
collection_lock = threading.Lock()


class HTMLImport(BaseModel):
    url: str
    html: str = Field(min_length=1, max_length=8_000_000)



class ChartImport(BaseModel):
    chart: list[Any] = Field(min_length=1, max_length=8)


def product_from_db(conn, product_id):
    row = conn.execute("""SELECT p.product_id, p.mpn, p.ean, p.product_name, b.name AS brand,
        c.name AS category FROM product p JOIN brand b USING(brand_id)
        JOIN category c USING(category_id) WHERE p.product_id=%s""", (product_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown product ID")
    if not row["mpn"] or row["category"].lower() not in ("gpu", "ram", "ssd"):
        raise HTTPException(422, "Product needs an MPN and category GPU, RAM or SSD")
    return row


def save_snapshot(conn, product_id, result, html):
    if result["currency"] not in (None, "CHF"):
        raise HTTPException(422, "Unexpected offer currency")
    digest = hashlib.sha256(html.encode()).hexdigest()
    with conn.transaction():
        # Serialize reruns for this product. Store one immutable snapshot per HTML body.
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (product_id,))
        conn.execute("""INSERT INTO toppreise_snapshot
            (product_id, collected_at, raw_sha256, source_url, document)
            VALUES (%s,%s,%s,%s,%s::jsonb) ON CONFLICT(product_id,raw_sha256) DO NOTHING""",
            (product_id, datetime.now(timezone.utc), digest, result["url"], json.dumps(result)))
        row = conn.execute("""SELECT snapshot_id,collected_at FROM toppreise_snapshot
            WHERE product_id=%s AND raw_sha256=%s""", (product_id, digest)).fetchone()
    return {**row, "product_id": product_id, **result}


@app.get("/health")
def health():
    with connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/products")
def products(limit: Annotated[int, Query(ge=1, le=500)] = 50,
             after_id: Annotated[int, Query(ge=0)] = 0):
    with connect() as conn:
        return conn.execute("""SELECT p.product_id,p.product_name,p.mpn,p.ean,b.name AS brand,c.name AS category
            FROM product p JOIN brand b USING(brand_id) JOIN category c USING(category_id)
            WHERE p.product_id>%s AND NULLIF(btrim(p.mpn),'') IS NOT NULL
              AND lower(c.name) IN ('gpu','ram','ssd')
            ORDER BY p.product_id LIMIT %s""", (after_id, limit)).fetchall()


@app.post("/products/{product_id}/collect")
def collect(product_id: int, include_history: bool = True):
    if not collection_lock.acquire(blocking=False):
        raise HTTPException(409, "A Toppreise lookup is already running")
    client = ToppreiseClient()
    try:
        with connect() as conn:
            product = product_from_db(conn, product_id)
        result, html = client.lookup(product)
        with connect() as conn:
            saved = save_snapshot(conn, product_id, result, html)
        if include_history:
            try:
                chart = client.fetch_history(result)
                with connect() as conn:
                    saved["history_import"] = save_history(conn, saved["snapshot_id"], chart)
                saved["history_status"] = "loaded"
            except (LookupError, requests.RequestException, ValueError) as error:
                saved["history_status"] = error.status if isinstance(error, LookupError) else "fetch_error"
                saved["history_error"] = str(error)
        return saved
    except LookupError as error:
        raise HTTPException(503 if error.status == "blocked" else 422,
                            {"status": error.status, "message": str(error)}) from error
    except requests.RequestException as error:
        raise HTTPException(502, "Toppreise request failed") from error
    finally:
        client.close()
        collection_lock.release()


@app.post("/products/{product_id}/import-html")
def import_html(product_id: int, body: HTMLImport):
    try:
        result = parse_product(body.html, safe_url(body.url))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    with connect() as conn:
        product = product_from_db(conn, product_id)
        if not matches_product(product, result):
            raise HTTPException(422, "HTML does not match the database brand, MPN and available EAN")
        return save_snapshot(conn, product_id, result, body.html)


@app.post("/collect-mediamarkt")
def collect_mediamarkt_products(limit: Annotated[int, Query(ge=1, le=500)] = 50,
                               after_id: Annotated[int, Query(ge=0)] = 0):
    from .batch import collect_mediamarkt
    return collect_mediamarkt(limit, after_id)


@app.get("/products/{product_id}/snapshots")
def snapshots(product_id: int, limit: Annotated[int, Query(ge=1, le=500)] = 50):
    with connect() as conn:
        return conn.execute("""SELECT snapshot_id,collected_at,source_url,document
            FROM toppreise_snapshot WHERE product_id=%s
            ORDER BY collected_at DESC,snapshot_id DESC LIMIT %s""", (product_id, limit)).fetchall()



@app.post("/snapshots/{snapshot_id}/history/collect")
def collect_history(snapshot_id: int):
    if not collection_lock.acquire(blocking=False):
        raise HTTPException(409, "A Toppreise lookup is already running")
    client = ToppreiseClient()
    try:
        with connect() as conn:
            snapshot = conn.execute(
                "SELECT document FROM toppreise_snapshot WHERE snapshot_id=%s", (snapshot_id,)
            ).fetchone()
        if snapshot is None:
            raise HTTPException(404, "Unknown Toppreise snapshot")
        chart = client.fetch_history(snapshot["document"])
        with connect() as conn:
            return save_history(conn, snapshot_id, chart)
    except LookupError as error:
        raise HTTPException(503 if error.status == "blocked" else 422,
                            {"status": error.status, "message": str(error)}) from error
    except requests.RequestException as error:
        raise HTTPException(502, "Toppreise chart request failed") from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    finally:
        client.close()
        collection_lock.release()


@app.post("/snapshots/{snapshot_id}/history/import-json")
def import_history(snapshot_id: int, body: ChartImport):
    try:
        with connect() as conn:
            return save_history(conn, snapshot_id, body.chart)
    except KeyError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.get("/products/{product_id}/history")
def history(product_id: int, series_index: Annotated[int, Query(ge=0, le=7)] = 0,
            limit: Annotated[int, Query(ge=1, le=10000)] = 5000):
    with connect() as conn:
        source = conn.execute("""SELECT h.import_id,h.fetched_at,h.snapshot_id
            FROM toppreise_history_import h JOIN toppreise_snapshot s USING(snapshot_id)
            WHERE s.product_id=%s ORDER BY h.fetched_at DESC,h.import_id DESC LIMIT 1""",
            (product_id,)).fetchone()
        if source is None:
            return {"product_id": product_id, "status": "not_loaded", "points": []}
        points = conn.execute("""SELECT observed_at,value FROM toppreise_history_point
            WHERE import_id=%s AND series_index=%s ORDER BY observed_at LIMIT %s""",
            (source["import_id"],series_index,limit)).fetchall()
        return {"product_id": product_id, **source, "series_index": series_index,
                "series_labels_verified": False, "points": points}

if __name__ == "__main__":
    import os
    import uvicorn
    from dotenv import load_dotenv
    from backend.database import ROOT

    load_dotenv(ROOT / ".env", override=False)
    uvicorn.run(
        "backend.retailers.toppreise.api:app",
        host=os.getenv("TOPPREISE_API_HOST", "127.0.0.1"),
        port=int(os.getenv("TOPPREISE_API_PORT", "8010")),
    )
