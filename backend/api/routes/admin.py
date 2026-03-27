"""
Admin routes: user management, audit logs, system health.
All routes require UserRole.ADMIN.
"""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update

from core.database import get_db
from core.security import UserRole, hash_password
from models.user import User
from models.audit import AuditLog
from api.schemas import UserCreate, UserResponse, UserListResponse, AuditLogResponse, HealthResponse, ServiceStatus
from api.middleware.auth_middleware import require_role
from api.middleware.audit_middleware import log_action

router = APIRouter(prefix="/admin", tags=["Admin"])
admin_only = Depends(require_role(UserRole.ADMIN))


@router.get("/health", response_model=HealthResponse)
async def health_check(db: AsyncSession = Depends(get_db)):
    """
    System health check. Public endpoint — no auth required.
    Checks: database, MinIO, Ollama.
    """
    services = []

    # Check database
    try:
        await db.execute(select(func.now()))
        services.append(ServiceStatus(name="database", status="ok"))
    except Exception as e:
        services.append(ServiceStatus(name="database", status="down", detail=str(e)))

    # Check MinIO
    try:
        from core.storage import storage
        storage._ensure_buckets()
        services.append(ServiceStatus(name="storage", status="ok"))
    except Exception as e:
        services.append(ServiceStatus(name="storage", status="down", detail=str(e)))

    # Check Ollama
    try:
        import httpx
        from core.config import settings
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(f"{settings.ollama_host}/api/tags")
            if resp.status_code == 200:
                models = [m["name"] for m in resp.json().get("models", [])]
                services.append(ServiceStatus(name="ollama", status="ok", detail=f"Models: {', '.join(models[:3])}"))
            else:
                services.append(ServiceStatus(name="ollama", status="degraded", detail=f"HTTP {resp.status_code}"))
    except Exception as e:
        services.append(ServiceStatus(name="ollama", status="down", detail=str(e)))

    overall = "ok" if all(s.status == "ok" for s in services) else "degraded"

    return HealthResponse(
        status=overall,
        version="1.0.0",
        environment=__import__("core.config", fromlist=["settings"]).settings.environment,
        services=services,
    )


@router.get("/users", response_model=UserListResponse, dependencies=[admin_only])
async def list_users(
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """List all users (admin only)."""
    total_result = await db.execute(select(func.count()).select_from(User))
    total = total_result.scalar()

    result = await db.execute(
        select(User).order_by(User.created_at.desc()).offset(skip).limit(limit)
    )
    users = result.scalars().all()

    return UserListResponse(users=list(users), total=total)


@router.post("/users", response_model=UserResponse, status_code=201, dependencies=[admin_only])
async def create_user(
    data: UserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(require_role(UserRole.ADMIN)),
):
    """Create a new user with specified role (admin only)."""
    existing = await db.execute(select(User).where(User.email == data.email.lower()))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=data.email.lower(),
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        role=data.role,
        is_active=True,
        is_verified=True,  # Admin-created users are pre-verified
    )
    db.add(user)
    await db.flush()

    await log_action(db, "admin.user.created",
        user_id=current_admin.id, user_email=current_admin.email,
        resource_type="user", resource_id=user.id, request=request,
        extra_data={"new_user_email": user.email, "role": user.role.value}
    )
    return user


@router.patch("/users/{user_id}/deactivate", dependencies=[admin_only])
async def deactivate_user(
    user_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(require_role(UserRole.ADMIN)),
):
    """Deactivate a user account."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_admin.id:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own account")

    user.is_active = False
    await log_action(db, "admin.user.deactivated",
        user_id=current_admin.id, user_email=current_admin.email,
        resource_type="user", resource_id=user_id, request=request
    )
    return {"message": f"User {user.email} deactivated"}


@router.get("/audit-logs", response_model=list[AuditLogResponse], dependencies=[admin_only])
async def get_audit_logs(
    skip: int = 0,
    limit: int = 100,
    action: str = None,
    db: AsyncSession = Depends(get_db),
):
    """View audit logs (admin only). Supports filtering by action type."""
    query = select(AuditLog).order_by(AuditLog.created_at.desc()).offset(skip).limit(limit)
    if action:
        query = query.where(AuditLog.action.ilike(f"%{action}%"))

    result = await db.execute(query)
    return result.scalars().all()
