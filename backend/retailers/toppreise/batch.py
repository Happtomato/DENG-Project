"""Collect existing MediaMarkt products; stop the batch on blocked upstream access."""
import argparse
import json

from fastapi import HTTPException

from backend.database import ROOT, connect
from .api import collect


def record_attempt(product_id, status, message=None):
    with connect() as conn:
        conn.execute("""INSERT INTO toppreise_collection_attempt(product_id,status,message)
            VALUES (%s,%s,%s)""", (product_id,status,message))


def collect_mediamarkt(limit=50, after_id=0):
    with connect() as conn:
        rows = conn.execute("""SELECT p.product_id,p.mpn
            FROM product p JOIN category c USING(category_id)
            WHERE p.product_id>%s AND lower(c.name) IN ('gpu','ram','ssd')
              AND EXISTS (
                SELECT 1 FROM retailer_product rp JOIN retailer r USING(retailer_id)
                WHERE rp.product_id=p.product_id AND r.name='MediaMarkt'
              )
            ORDER BY p.product_id LIMIT %s""", (after_id,limit)).fetchall()
    results = []
    pending = []
    for row in rows:
        if not row["mpn"] or not row["mpn"].strip():
            record_attempt(row["product_id"], "missing_mpn", "MediaMarkt product has no manufacturer part number")
            results.append({"product_id": row["product_id"], "status": "missing_mpn"})
        else:
            pending.append(row)
    stopped = False
    for row in pending:
        product_id = row["product_id"]
        try:
            result = collect(product_id)
        except HTTPException as error:
            detail = error.detail
            status = detail.get("status", "upstream_error") if isinstance(detail,dict) else "upstream_error"
            record_attempt(product_id,status,json.dumps(detail,ensure_ascii=False))
            results.append({"product_id":product_id,"status":status})
            if error.status_code in (409, 502, 503):
                stopped = True
                break
        else:
            status = "loaded" if result.get("history_status") == "loaded" else "offers_only"
            record_attempt(product_id,status,result.get("history_error"))
            results.append({"product_id":product_id,"status":status,"snapshot_id":result["snapshot_id"]})
            if result.get("history_status") == "blocked":
                stopped = True
                break
    attempted = {row["product_id"] for row in results}
    return {
        "selected":len(rows), "results":results, "stopped":stopped,
        "not_attempted":[row["product_id"] for row in rows if row["product_id"] not in attempted],
    }


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--after-id", type=int, default=0)
    args = parser.parse_args()
    if not 1 <= args.limit <= 500 or args.after_id < 0:
        parser.error("limit must be 1..500; after-id must be nonnegative")
    print(json.dumps(collect_mediamarkt(args.limit,args.after_id),ensure_ascii=False,indent=2))
