"""Validate chart series without guessing their market or shipping semantics."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def parse_history(chart):
    if not isinstance(chart, list) or not 1 <= len(chart) <= 8:
        raise ValueError("Expected between one and eight chart series")
    points = []
    canonical = []
    for series_index, series in enumerate(chart):
        if not isinstance(series, list) or len(series) > 10000:
            raise ValueError("Each chart series must contain at most 10000 points")
        seen = set()
        normalized = []
        for point in series:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise ValueError("Expected [Unix timestamp in milliseconds, value]")
            timestamp_ms, value = point
            if type(timestamp_ms) is not int:
                raise ValueError("Chart timestamps must be integer Unix milliseconds")
            try:
                observed_at = EPOCH + timedelta(milliseconds=timestamp_ms)
            except (OverflowError, ValueError) as error:
                raise ValueError("Chart timestamp is out of range") from error
            if not 2000 <= observed_at.year <= 2100:
                raise ValueError("Expected chart timestamps between years 2000 and 2100")
            if timestamp_ms in seen:
                raise ValueError("Duplicate timestamp in a chart series")
            seen.add(timestamp_ms)
            amount = None
            if value is not None:
                if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
                    raise ValueError("Chart values must be numeric or null")
                try:
                    amount = Decimal(str(value))
                except InvalidOperation as error:
                    raise ValueError("Invalid chart value") from error
                if not amount.is_finite() or amount < 0 or amount > Decimal("9999999999.99"):
                    raise ValueError("Chart value is out of range")
                if amount != amount.quantize(Decimal("0.01")):
                    raise ValueError("Chart value has more than two decimal places")
                amount = amount.quantize(Decimal("0.01"))
            normalized.append([timestamp_ms, str(amount) if amount is not None else None])
            points.append((series_index, observed_at, amount))
        canonical.append(sorted(normalized))
    if not points:
        raise ValueError("Chart contains no points")
    digest = hashlib.sha256(json.dumps(canonical, separators=(",", ":")).encode()).hexdigest()
    return digest, canonical, points


def save_history(conn, snapshot_id, chart):
    digest, canonical, points = parse_history(chart)
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (snapshot_id,))
        snapshot = conn.execute(
            "SELECT document FROM toppreise_snapshot WHERE snapshot_id=%s", (snapshot_id,)
        ).fetchone()
        if snapshot is None:
            raise KeyError("Unknown Toppreise snapshot; import a verified product page first")
        if snapshot["document"].get("currency") != "CHF":
            raise ValueError("Chart import requires a verified CHF product snapshot")
        row = conn.execute("""INSERT INTO toppreise_history_import(snapshot_id, payload_sha256, payload)
            VALUES (%s,%s,%s::jsonb)
            ON CONFLICT(snapshot_id,payload_sha256) DO NOTHING RETURNING import_id""",
            (snapshot_id, digest, json.dumps(canonical))).fetchone()
        created = row is not None
        if created:
            import_id = row["import_id"]
            with conn.cursor() as cursor:
                cursor.executemany("""INSERT INTO toppreise_history_point
                    (import_id,series_index,observed_at,value)
                    VALUES (%s,%s,%s,%s)""",
                    [(import_id, series, timestamp, amount) for series, timestamp, amount in points])
        else:
            import_id = conn.execute("""SELECT import_id FROM toppreise_history_import
                WHERE snapshot_id=%s AND payload_sha256=%s""", (snapshot_id,digest)).fetchone()["import_id"]
    return {
        "import_id": import_id, "snapshot_id": snapshot_id, "created": created,
        "series_count": len(canonical), "point_count": len(points),
        "series_labels_verified": False,
    }
