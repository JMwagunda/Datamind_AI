"""
Dataset ORM model — tracks uploaded files and their metadata.
"""
import uuid
from datetime import datetime
from typing import Optional
from enum import Enum

from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey, JSON, Enum as SAEnum, func, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base


class DatasetStatus(str, Enum):
    PENDING   = "pending"       # Uploaded, not yet profiled
    PROFILING = "profiling"     # Intake agent running
    READY     = "ready"         # Profiled, ready for analysis
    ERROR     = "error"         # Failed during processing


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_extension: Mapped[str] = mapped_column(String(20), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)  # MinIO object key

    status: Mapped[DatasetStatus] = mapped_column(
        SAEnum(DatasetStatus), nullable=False, default=DatasetStatus.PENDING
    )

    # Profile data (populated after Intake Agent runs)
    row_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    column_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    profile_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    schema_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Soft delete
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    user: Mapped["User"] = relationship("User", backref="datasets")
    jobs: Mapped[list["AnalysisJob"]] = relationship(
        "AnalysisJob", back_populates="dataset", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Dataset id={self.id} name={self.name} status={self.status}>"
