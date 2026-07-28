"""
MinIO client wrapper for dataset and report storage.
"""
import io
import uuid
from typing import Optional, BinaryIO
from minio import Minio
from minio.error import S3Error

from core.config import settings


class StorageClient:
    """
    Wraps MinIO SDK with application-level helpers.
    Manages two buckets: datasets (raw uploads) and reports (generated outputs).
    """

    def __init__(self):
        # Parse host from URL for Minio client (strips http://)
        endpoint = settings.minio_url.replace("http://", "").replace("https://", "")
        self.client = Minio(
            endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        self._ensure_buckets()

    def _ensure_buckets(self):
        """Create buckets if they don't exist. Fail softly if MinIO is unavailable."""
        for bucket in [settings.minio_bucket_datasets, settings.minio_bucket_reports]:
            try:
                if not self.client.bucket_exists(bucket):
                    self.client.make_bucket(bucket)
            except Exception:
                break

    # ── Datasets ──────────────────────────────────────────────────

    def upload_dataset(
        self,
        file_data: bytes,
        original_filename: str,
        user_id: str,
    ) -> str:
        """
        Upload a dataset file. Returns the storage object_key.
        Object key format: {user_id}/{uuid}/{filename}
        """
        file_uuid = str(uuid.uuid4())
        object_key = f"{user_id}/{file_uuid}/{original_filename}"

        self.client.put_object(
            bucket_name=settings.minio_bucket_datasets,
            object_name=object_key,
            data=io.BytesIO(file_data),
            length=len(file_data),
            content_type=self._content_type(original_filename),
        )
        return object_key

    def download_dataset(self, object_key: str) -> bytes:
        """Download a dataset file and return raw bytes."""
        response = self.client.get_object(
            bucket_name=settings.minio_bucket_datasets,
            object_name=object_key,
        )
        return response.read()

    def delete_dataset(self, object_key: str):
        """Delete a dataset object."""
        self.client.remove_object(
            bucket_name=settings.minio_bucket_datasets,
            object_name=object_key,
        )

    # ── Reports ───────────────────────────────────────────────────

    def upload_report(
        self,
        file_data: bytes,
        report_id: str,
        file_type: str = "pdf",
    ) -> str:
        """Upload a generated report. Returns the object_key."""
        object_key = f"{report_id}/report.{file_type}"
        self.client.put_object(
            bucket_name=settings.minio_bucket_reports,
            object_name=object_key,
            data=io.BytesIO(file_data),
            length=len(file_data),
            content_type="application/pdf" if file_type == "pdf" else "text/html",
        )
        return object_key

    def get_report_download_url(
        self,
        object_key: str,
        expires_seconds: int = 3600,
    ) -> str:
        """Generate a pre-signed download URL (valid for 1 hour by default)."""
        from datetime import timedelta
        return self.client.presigned_get_object(
            bucket_name=settings.minio_bucket_reports,
            object_name=object_key,
            expires=timedelta(seconds=expires_seconds),
        )

    def download_report(self, object_key: str) -> bytes:
        response = self.client.get_object(
            bucket_name=settings.minio_bucket_reports,
            object_name=object_key,
        )
        return response.read()

    # ── Helpers ───────────────────────────────────────────────────

    @staticmethod
    def _content_type(filename: str) -> str:
        ext = filename.rsplit(".", 1)[-1].lower()
        mapping = {
            "csv": "text/csv",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "xls": "application/vnd.ms-excel",
            "json": "application/json",
            "parquet": "application/octet-stream",
        }
        return mapping.get(ext, "application/octet-stream")


# Module-level singleton
storage = StorageClient()
