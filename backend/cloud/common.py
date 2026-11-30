"""Shared cloud bucket ownership and MediaMarkt capture validation."""
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo
from google.cloud import storage
from backend.retailers.mediamarkt import collector as media
from backend.transform import InvalidRecord, timestamp, validate

ROOT = Path(__file__).resolve().parents[2]
ZURICH = ZoneInfo("Europe/Zurich")
SCOPE = Path(media.mm.__file__).with_name("scope.json")


def verified_bucket(project, project_number, bucket_name):
    bucket = storage.Client(project=project).get_bucket(bucket_name)
    if str(bucket.project_number) != str(project_number):
        raise ValueError(f"Bucket {bucket_name} does not belong to project {project}")
    if bucket.location.upper() != "EU":
        raise ValueError("Raw bucket must use the EU location")
    return bucket



def observation(capture, day, uri, scope):
    sku, category, url = (capture[key] for key in ("sku", "category", "url"))
    media.canonical_url(url, product=True)
    observed = timestamp(capture["observed_at"])
    if observed.astimezone(ZURICH).date().isoformat() != day:
        raise InvalidRecord("Capture timestamp is outside the requested Zurich day")
    if media.mm.extract_product_id(url) != sku or category not in scope:
        raise InvalidRecord("Capture URL, SKU or category is invalid")
    record = media.mm.parse_html(capture["html"], url, "public_html")
    status, reason = media.scope_decision(record, category, scope[category])
    record["metadata"].update(scope_status=status, scope_reason=reason,
                              collected_at=observed.isoformat())
    record["price_history"]["collected_at"] = observed.isoformat()
    row = validate(record)
    if row["sku"] != sku or row["category"] != category:
        raise InvalidRecord("Parsed product differs from selected SKU or category")
    return dict(observed_date=day, source="mediamarkt", sku=sku,
                observed_at=observed.isoformat(), category=category, brand=row["brand"],
                product_name=row["name"], ean=row["ean"], mpn=row["mpn"],
                price_chf=str(row["price"]), seller_name=row["seller_name"],
                availability=row["availability"], source_url=url, raw_uri=uri,
                raw_sha256=hashlib.sha256(capture["html"].encode("utf-8")).hexdigest())

