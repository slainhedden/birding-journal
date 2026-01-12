import io
import json
import os
import urllib.parse
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

import boto3
import exifread


S3_BUCKET = os.environ.get("S3_BUCKET", "")
AWS_REGION = os.environ.get("AWS_REGION", "")
INDEX_OBJECT_KEY = os.environ.get("INDEX_OBJECT_KEY", "index/index.json")
S3_PUBLIC_BASE_URL = os.environ.get("S3_PUBLIC_BASE_URL", "")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _error(message: str) -> None:
    raise RuntimeError(message)


def _public_url(bucket: str, key: str) -> str:
    if S3_PUBLIC_BASE_URL:
        return f"{S3_PUBLIC_BASE_URL.rstrip('/')}/{key}"
    if AWS_REGION and AWS_REGION != "us-east-1":
        return f"https://{bucket}.s3.{AWS_REGION}.amazonaws.com/{key}"
    return f"https://{bucket}.s3.amazonaws.com/{key}"


def _rational_to_float(value) -> Optional[float]:
    try:
        return float(value.num) / float(value.den)
    except Exception:
        try:
            return float(value)
        except Exception:
            return None


def _dms_to_decimal(dms, ref) -> Optional[float]:
    if not dms or not ref:
        return None
    degrees = _rational_to_float(dms[0])
    minutes = _rational_to_float(dms[1])
    seconds = _rational_to_float(dms[2])
    if degrees is None or minutes is None or seconds is None:
        return None
    decimal = degrees + (minutes / 60.0) + (seconds / 3600.0)
    if str(ref).upper() in ("S", "W"):
        decimal = -decimal
    return decimal


def _parse_exif(raw_bytes: bytes) -> Dict[str, Any]:
    tags = exifread.process_file(io.BytesIO(raw_bytes), details=False)

    gps_lat = tags.get("GPS GPSLatitude")
    gps_lat_ref = tags.get("GPS GPSLatitudeRef")
    gps_lon = tags.get("GPS GPSLongitude")
    gps_lon_ref = tags.get("GPS GPSLongitudeRef")

    lat = _dms_to_decimal(gps_lat, gps_lat_ref)
    lon = _dms_to_decimal(gps_lon, gps_lon_ref)

    date_taken = (
        tags.get("EXIF DateTimeOriginal")
        or tags.get("EXIF DateTimeDigitized")
        or tags.get("Image DateTime")
    )

    taken_at = None
    if date_taken:
        try:
            taken_at = datetime.strptime(
                str(date_taken), "%Y:%m:%d %H:%M:%S"
            ).replace(tzinfo=timezone.utc)
        except Exception:
            taken_at = None

    make = tags.get("Image Make")
    model = tags.get("Image Model")
    camera = " ".join(
        part for part in [str(make or "").strip(), str(model or "").strip()] if part
    ).strip()

    return {
        "gps": {"lat": lat, "lon": lon} if lat is not None and lon is not None else None,
        "taken_at": taken_at.isoformat().replace("+00:00", "Z") if taken_at else None,
        "camera": camera or None,
    }


def _read_index(s3_client) -> Dict[str, Any]:
    try:
        obj = s3_client.get_object(Bucket=S3_BUCKET, Key=INDEX_OBJECT_KEY)
        raw = obj["Body"].read().decode("utf-8")
        return json.loads(raw)
    except s3_client.exceptions.NoSuchKey:
        return {"version": 1, "updated_at": _utc_now_iso(), "items": []}


def _write_index(s3_client, index: Dict[str, Any]) -> None:
    index["updated_at"] = _utc_now_iso()
    s3_client.put_object(
        Bucket=S3_BUCKET,
        Key=INDEX_OBJECT_KEY,
        Body=json.dumps(index, indent=2).encode("utf-8"),
        ContentType="application/json",
    )


def _upsert_item(index: Dict[str, Any], item: Dict[str, Any]) -> None:
    items = index.setdefault("items", [])
    for i, existing in enumerate(items):
        if existing.get("object_key") == item.get("object_key"):
            items[i] = {**existing, **item}
            return
    items.append(item)


def handler(event, context):
    if not S3_BUCKET:
        _error("S3_BUCKET is not configured")

    s3_client = boto3.client("s3", region_name=AWS_REGION or None)
    records = event.get("Records", [])

    for record in records:
        s3_info = record.get("s3", {})
        bucket = s3_info.get("bucket", {}).get("name")
        key = s3_info.get("object", {}).get("key")
        if not bucket or not key:
            continue
        key = urllib.parse.unquote_plus(key)
        if key.startswith("index/"):
            continue

        obj = s3_client.get_object(Bucket=bucket, Key=key)
        raw_bytes = obj["Body"].read()

        exif = _parse_exif(raw_bytes)
        item = {
            "object_key": key,
            "url": _public_url(bucket, key),
            "taken_at": exif.get("taken_at"),
            "gps": exif.get("gps"),
            "camera": exif.get("camera"),
            "labels": [],
            "uploaded_at": _utc_now_iso(),
        }

        index = _read_index(s3_client)
        _upsert_item(index, item)
        _write_index(s3_client, index)
