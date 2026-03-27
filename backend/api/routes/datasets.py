"""
Dataset routes: upload, list, get, delete.
"""
import io
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from core.database import get_db
from core.storage import storage
from core.config import settings
from models.user import User
from models.dataset import Dataset, DatasetStatus
from api.schemas import DatasetResponse, DatasetListResponse
from api.middleware.auth_middleware import get_current_user
from api.middleware.audit_middleware import log_action

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/datasets", tags=["Datasets"])

ALLOWED_MIME_TYPES = {
    "text/csv",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/json",
    "application/octet-stream",  # parquet files
}


@router.post("/upload", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a dataset file (CSV, XLSX, JSON, Parquet).
    The file is stored in MinIO. Metadata is saved to the database.
    Background profiling begins after upload.
    """
    # Validate extension
    filename = file.filename or "upload"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"File type '.{ext}' not allowed. Allowed: {settings.allowed_extensions}",
        )

    # Read file and check size
    file_bytes = await file.read()
    file_size = len(file_bytes)

    if file_size > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size {file_size / 1024 / 1024:.1f}MB exceeds limit of {settings.max_upload_size_mb}MB",
        )

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Uploaded file is empty",
        )

    # Upload to MinIO
    storage_key = storage.upload_dataset(
        file_data=file_bytes,
        original_filename=filename,
        user_id=current_user.id,
    )

    # Save metadata to DB
    dataset = Dataset(
        user_id=current_user.id,
        name=name.strip(),
        original_filename=filename,
        file_extension=ext,
        file_size_bytes=file_size,
        storage_key=storage_key,
        status=DatasetStatus.PENDING,
    )
    db.add(dataset)
    await db.flush()

    await log_action(
        db, "dataset.upload",
        user_id=current_user.id,
        user_email=current_user.email,
        resource_type="dataset",
        resource_id=dataset.id,
        request=request,
        extra_data={"filename": filename, "size_bytes": file_size, "extension": ext},
    )

    logger.info(f"Dataset uploaded: {dataset.id} by user {current_user.id}")
    return dataset


@router.get("", response_model=DatasetListResponse)
async def list_datasets(
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List the current user's datasets (paginated)."""
    from sqlalchemy import and_

    base_query = select(Dataset).where(
        and_(Dataset.user_id == current_user.id, Dataset.is_deleted == False)
    )

    total_result = await db.execute(
        select(func.count()).select_from(base_query.subquery())
    )
    total = total_result.scalar()

    result = await db.execute(
        base_query.order_by(Dataset.created_at.desc()).offset(skip).limit(limit)
    )
    datasets = result.scalars().all()

    return DatasetListResponse(datasets=list(datasets), total=total)


@router.get("/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(
    dataset_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific dataset by ID (must belong to current user)."""
    result = await db.execute(
        select(Dataset).where(
            Dataset.id == dataset_id,
            Dataset.user_id == current_user.id,
            Dataset.is_deleted == False,
        )
    )
    dataset = result.scalar_one_or_none()

    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    return dataset


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dataset(
    dataset_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Soft-delete a dataset (marks as deleted, does not remove from storage immediately)."""
    result = await db.execute(
        select(Dataset).where(
            Dataset.id == dataset_id,
            Dataset.user_id == current_user.id,
            Dataset.is_deleted == False,
        )
    )
    dataset = result.scalar_one_or_none()

    if not dataset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    dataset.is_deleted = True

    await log_action(
        db, "dataset.delete",
        user_id=current_user.id,
        user_email=current_user.email,
        resource_type="dataset",
        resource_id=dataset_id,
        request=request,
    )
