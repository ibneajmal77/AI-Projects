"""Abstract storage client — supports Azure Blob and AWS S3.

Raises RuntimeError on startup if neither backend is configured,
so misconfiguration is caught early rather than at first upload.
"""

import logging
from abc import ABC, abstractmethod

from app.config import settings

logger = logging.getLogger(__name__)


class BaseStorageClient(ABC):
    @abstractmethod
    async def upload(self, path: str, data: bytes, content_type: str) -> str: ...

    @abstractmethod
    async def download(self, path: str) -> bytes: ...

    @abstractmethod
    async def delete(self, path: str) -> None: ...

    @abstractmethod
    async def get_url(self, path: str, expires_seconds: int = 3600) -> str: ...


class AzureBlobStorageClient(BaseStorageClient):
    async def upload(self, path: str, data: bytes, content_type: str) -> str:
        from azure.storage.blob.aio import BlobServiceClient

        async with BlobServiceClient.from_connection_string(
            settings.AZURE_STORAGE_CONNECTION_STRING
        ) as client:
            blob = client.get_blob_client(
                container=settings.AZURE_STORAGE_CONTAINER, blob=path
            )
            await blob.upload_blob(data, content_type=content_type, overwrite=False)
        return f"azure://{settings.AZURE_STORAGE_CONTAINER}/{path}"

    async def download(self, path: str) -> bytes:
        from azure.storage.blob.aio import BlobServiceClient

        async with BlobServiceClient.from_connection_string(
            settings.AZURE_STORAGE_CONNECTION_STRING
        ) as client:
            blob = client.get_blob_client(
                container=settings.AZURE_STORAGE_CONTAINER, blob=path
            )
            stream = await blob.download_blob()
            return await stream.readall()

    async def delete(self, path: str) -> None:
        from azure.storage.blob.aio import BlobServiceClient

        async with BlobServiceClient.from_connection_string(
            settings.AZURE_STORAGE_CONNECTION_STRING
        ) as client:
            blob = client.get_blob_client(
                container=settings.AZURE_STORAGE_CONTAINER, blob=path
            )
            await blob.delete_blob()

    async def get_url(self, path: str, expires_seconds: int = 3600) -> str:
        return f"azure://{settings.AZURE_STORAGE_CONTAINER}/{path}"


class S3StorageClient(BaseStorageClient):
    async def upload(self, path: str, data: bytes, content_type: str) -> str:
        import aioboto3
        session = aioboto3.Session()
        async with session.client(
            "s3",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        ) as s3:
            await s3.put_object(
                Bucket=settings.AWS_S3_BUCKET,
                Key=path,
                Body=data,
                ContentType=content_type,
            )
        return f"s3://{settings.AWS_S3_BUCKET}/{path}"

    async def download(self, path: str) -> bytes:
        import aioboto3
        session = aioboto3.Session()
        async with session.client(
            "s3",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        ) as s3:
            response = await s3.get_object(Bucket=settings.AWS_S3_BUCKET, Key=path)
            return await response["Body"].read()

    async def delete(self, path: str) -> None:
        import aioboto3
        session = aioboto3.Session()
        async with session.client(
            "s3",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        ) as s3:
            await s3.delete_object(Bucket=settings.AWS_S3_BUCKET, Key=path)

    async def get_url(self, path: str, expires_seconds: int = 3600) -> str:
        import aioboto3
        session = aioboto3.Session()
        async with session.client(
            "s3",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        ) as s3:
            return await s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": settings.AWS_S3_BUCKET, "Key": path},
                ExpiresIn=expires_seconds,
            )


class _LocalFileStorageClient(BaseStorageClient):
    """Fallback for local development only — stores files in /tmp/docai-storage/."""

    def __init__(self) -> None:
        import os
        self._base = "/tmp/docai-storage"
        os.makedirs(self._base, exist_ok=True)

    async def upload(self, path: str, data: bytes, content_type: str) -> str:
        import os
        full = os.path.join(self._base, path.replace("/", "_"))
        with open(full, "wb") as f:
            f.write(data)
        return f"local://{full}"

    async def download(self, path: str) -> bytes:
        import os
        full = os.path.join(self._base, path.replace("/", "_"))
        with open(full, "rb") as f:
            return f.read()

    async def delete(self, path: str) -> None:
        import os
        full = os.path.join(self._base, path.replace("/", "_"))
        if os.path.exists(full):
            os.remove(full)

    async def get_url(self, path: str, expires_seconds: int = 3600) -> str:
        return f"local://{path}"


def get_storage_client() -> BaseStorageClient:
    if settings.AZURE_STORAGE_CONNECTION_STRING:
        return AzureBlobStorageClient()

    if settings.AWS_S3_BUCKET and settings.AWS_ACCESS_KEY_ID:
        return S3StorageClient()

    if settings.ENVIRONMENT in ("development", "staging"):
        logger.warning(
            "No cloud storage configured. Using local filesystem fallback (/tmp/docai-storage). "
            "DO NOT use in production."
        )
        return _LocalFileStorageClient()

    raise RuntimeError(
        "No storage backend configured. "
        "Set AZURE_STORAGE_CONNECTION_STRING or AWS_S3_BUCKET + AWS_ACCESS_KEY_ID."
    )
