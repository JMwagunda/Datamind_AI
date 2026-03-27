"""
Report routes: list, retrieve, download, share.
"""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from core.database import get_db
from core.storage import storage
from models.user import User
from models.analysis import Report, AnalysisJob
from api.schemas import ReportResponse, ReportDownloadResponse
from api.middleware.auth_middleware import get_current_user
from api.middleware.audit_middleware import log_action

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=list[ReportResponse])
async def list_reports(
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List the current user's reports."""
    result = await db.execute(
        select(Report)
        .where(Report.user_id == current_user.id)
        .order_by(Report.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a specific report."""
    result = await db.execute(
        select(Report).where(
            Report.id == report_id,
            Report.user_id == current_user.id,
        )
    )
    report = result.scalar_one_or_none()

    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    return report


@router.get("/{report_id}/download", response_model=ReportDownloadResponse)
async def get_download_urls(
    report_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate pre-signed download URLs for report files (valid 1 hour)."""
    result = await db.execute(
        select(Report).where(
            Report.id == report_id,
            Report.user_id == current_user.id,
        )
    )
    report = result.scalar_one_or_none()

    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    pdf_url = None
    html_url = None

    if report.pdf_storage_key:
        pdf_url = storage.get_report_download_url(report.pdf_storage_key)
    if report.html_storage_key:
        html_url = storage.get_report_download_url(report.html_storage_key)

    await log_action(
        db, "report.downloaded",
        user_id=current_user.id,
        user_email=current_user.email,
        resource_type="report",
        resource_id=report_id,
        request=request,
    )

    return ReportDownloadResponse(
        report_id=report_id,
        pdf_url=pdf_url,
        html_url=html_url,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )


@router.patch("/{report_id}/share")
async def toggle_share(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Toggle public sharing for a report."""
    result = await db.execute(
        select(Report).where(
            Report.id == report_id,
            Report.user_id == current_user.id,
        )
    )
    report = result.scalar_one_or_none()

    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    report.is_shared = not report.is_shared

    return {"report_id": report_id, "is_shared": report.is_shared}
