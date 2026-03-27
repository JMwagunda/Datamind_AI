"""
Audit logging middleware and helper.
Automatically logs all API requests and provides a manual log_action helper.
"""
from typing import Optional
from datetime import datetime, timezone
import logging

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from models.audit import AuditLog

logger = logging.getLogger(__name__)


async def log_action(
    db: AsyncSession,
    action: str,
    user_id: Optional[str] = None,
    user_email: Optional[str] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    request: Optional[Request] = None,
    extra_data: Optional[dict] = None,
    success: bool = True,
    error_detail: Optional[str] = None,
) -> None:
    """
    Write an audit log entry. Call this from route handlers for significant actions.

    Example:
        await log_action(db, "dataset.upload", user_id=user.id,
                         user_email=user.email, resource_type="dataset",
                         resource_id=dataset.id, request=request)
    """
    ip_address = None
    user_agent = None
    if request:
        # Handle X-Forwarded-For for proxied requests
        forwarded = request.headers.get("X-Forwarded-For")
        ip_address = forwarded.split(",")[0].strip() if forwarded else str(request.client.host)
        user_agent = request.headers.get("User-Agent", "")[:500]

    entry = AuditLog(
        user_id=user_id,
        user_email=user_email,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        user_agent=user_agent,
        extra_data=extra_data,
        success=success,
        error_detail=error_detail,
    )
    db.add(entry)
    # Note: session commit handled by get_db() context manager

    # Also log to application logger
    level = logging.INFO if success else logging.WARNING
    logger.log(
        level,
        f"AUDIT | action={action} user={user_email} resource={resource_type}:{resource_id} "
        f"success={success} ip={ip_address}"
    )
