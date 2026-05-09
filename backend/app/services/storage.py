"""S3-compatible storage service (production: AWS S3, local: MinIO)."""
import asyncio
import io
from functools import lru_cache
from typing import Optional

import boto3
import httpx
import structlog
from botocore.exceptions import ClientError

from app.core.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


class StorageService:
    """Upload/download files from S3-compatible object storage."""

    def __init__(self):
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
        )
        self._bucket_images = settings.s3_bucket_images

    async def upload_bytes(
        self,
        data: bytes,
        key: str,
        content_type: str = "image/jpeg",
    ) -> str:
        """Upload bytes to S3, return public URL."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, self._upload_sync, data, key, content_type
        )

    def _upload_sync(self, data: bytes, key: str, content_type: str) -> str:
        try:
            self._client.put_object(
                Bucket=self._bucket_images,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
        except ClientError as exc:
            logger.error("s3_upload_error", key=key, exc=str(exc))
            raise
        return f"{settings.s3_endpoint_url}/{self._bucket_images}/{key}"

    def download_bytes_sync(self, url: str) -> bytes:
        """Download image bytes — handles both S3 URLs and public HTTP URLs."""
        if url.startswith(settings.s3_endpoint_url):
            key = url.split(f"{self._bucket_images}/")[1]
            response = self._client.get_object(Bucket=self._bucket_images, Key=key)
            return response["Body"].read()
        else:
            # Public URL (e.g., from URL upload)
            import requests
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            return resp.content

    async def download_bytes(self, url: str) -> bytes:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.download_bytes_sync, url)
