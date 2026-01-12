import base64
import json
import os
import re
import uuid
from datetime import datetime, timezone

import boto3


S3_BUCKET = os.environ.get("S3_BUCKET", "")
AWS_REGION = os.environ.get("AWS_REGION", "")
UPLOAD_PREFIX = os.environ.get("UPLOAD_PREFIX", "uploads")
UPLOAD_MAX_BYTES = int(os.environ.get("UPLOAD_MAX_BYTES", "15728640"))

_FILENAME_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def _error(status_code: int, message: str) -> dict:
    return {
        "statusCode": status_code,
        "headers": {"content-type": "application/json"},
        "body": json.dumps({"error": message}),
    }


def _sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename or "")
    base = _FILENAME_SAFE.sub("_", base)
    return base or "upload.jpg"


def _parse_body(event: dict) -> dict:
    body = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    return json.loads(body)


def handler(event, context):
    if not S3_BUCKET:
        return _error(500, "S3_BUCKET is not configured")

    try:
        payload = _parse_body(event)
    except Exception:
        return _error(400, "Invalid JSON body")

    filename = _sanitize_filename(payload.get("filename", ""))
    content_type = (payload.get("content_type") or "").strip()
    content_length = int(payload.get("content_length") or 0)

    if not content_type.startswith("image/"):
        return _error(400, "content_type must start with image/")

    if content_length <= 0 or content_length > UPLOAD_MAX_BYTES:
        return _error(400, f"content_length must be 1..{UPLOAD_MAX_BYTES}")

    now = datetime.now(timezone.utc)
    date_prefix = now.strftime("%Y-%m-%d")
    object_key = (
        f"{UPLOAD_PREFIX}/{date_prefix}/{uuid.uuid4().hex}_{filename}"
    )

    s3_client = boto3.client("s3", region_name=AWS_REGION or None)
    upload_url = s3_client.generate_presigned_url(
        ClientMethod="put_object",
        Params={
            "Bucket": S3_BUCKET,
            "Key": object_key,
            "ContentType": content_type,
        },
        ExpiresIn=900,
    )

    return {
        "statusCode": 200,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(
            {"upload_url": upload_url, "object_key": object_key}
        ),
    }
