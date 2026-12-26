"""
AletCloud Object Storage helpers (S3-compatible).

Files are organized by tenant: {school_id}/{category}/{uuid}.{ext}
Public URLs are derived from ALETCLOUD_STORAGE_PUBLIC_URL.
"""
import uuid
from typing import Optional

import boto3
from botocore.exceptions import ClientError

from app.config import settings


def _client():
    return boto3.client(
        "s3",
        endpoint_url=settings.ALETCLOUD_STORAGE_ENDPOINT,
        region_name=settings.ALETCLOUD_STORAGE_REGION,
        aws_access_key_id=settings.ALETCLOUD_STORAGE_ACCESS_KEY,
        aws_secret_access_key=settings.ALETCLOUD_STORAGE_SECRET_KEY,
    )


def _key(school_id: int, category: str, filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"{school_id}/{category}/{uuid.uuid4().hex}.{ext}"


def upload_file(
    school_id: int,
    category: str,
    filename: str,
    content: bytes,
    content_type: Optional[str] = None,
) -> str:
    """
    Upload a file and return its public URL.
    category: e.g. "logos", "student-photos", "student-documents"
    """
    key = _key(school_id, category, filename)
    extra = {"ContentType": content_type} if content_type else {}

    _client().put_object(
        Bucket=settings.ALETCLOUD_STORAGE_BUCKET,
        Key=key,
        Body=content,
        ACL="public-read",
        **extra,
    )

    return f"{settings.ALETCLOUD_STORAGE_PUBLIC_URL}/{key}"


def delete_file(url: str) -> bool:
    """Delete a file by its public URL. Returns True if deleted."""
    if not url or not url.startswith(settings.ALETCLOUD_STORAGE_PUBLIC_URL):
        return False
    key = url[len(settings.ALETCLOUD_STORAGE_PUBLIC_URL) + 1:]
    try:
        _client().delete_object(Bucket=settings.ALETCLOUD_STORAGE_BUCKET, Key=key)
        return True
    except ClientError:
        return False