"""
Pydantic request/response schemas for all API endpoints.
Keeps route handlers clean and provides automatic OpenAPI docs.
"""
from datetime import datetime
from typing import Optional, List, Any, Dict
from pydantic import BaseModel, EmailStr, field_validator, ConfigDict
from core.security import UserRole
from models.dataset import DatasetStatus
from models.analysis import JobStatus


# ── Auth Schemas ──────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class RefreshRequest(BaseModel):
    refresh_token: str


# ── User Schemas ──────────────────────────────────────────────────

class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    role: UserRole = UserRole.ANALYST

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    password: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    is_verified: bool
    created_at: datetime
    last_login_at: Optional[datetime]


class UserListResponse(BaseModel):
    users: List[UserResponse]
    total: int


# ── Dataset Schemas ───────────────────────────────────────────────

class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    original_filename: str
    file_extension: str
    file_size_bytes: int
    status: DatasetStatus
    row_count: Optional[int]
    column_count: Optional[int]
    profile_json: Optional[Dict[str, Any]]
    created_at: datetime


class DatasetListResponse(BaseModel):
    datasets: List[DatasetResponse]
    total: int


# ── Analysis Schemas ──────────────────────────────────────────────

class AnalysisRequest(BaseModel):
    dataset_id: str
    problem_statement: str

    @field_validator("problem_statement")
    @classmethod
    def validate_statement(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 10:
            raise ValueError("Problem statement must be at least 10 characters")
        if len(v) > 2000:
            raise ValueError("Problem statement must be under 2000 characters")
        return v


class AnalysisJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    problem_statement: str
    status: JobStatus
    current_step: Optional[str]
    progress_pct: int
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration_seconds: Optional[float]
    created_at: datetime


class FollowUpRequest(BaseModel):
    question: str

    @field_validator("question")
    @classmethod
    def validate_question(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 5:
            raise ValueError("Question must be at least 5 characters")
        return v


# ── Report Schemas ────────────────────────────────────────────────

class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    title: str
    executive_summary: Optional[str]
    findings_json: Optional[Dict[str, Any]]
    recommendations_json: Optional[Dict[str, Any]]
    is_shared: bool
    created_at: datetime


class ReportDownloadResponse(BaseModel):
    report_id: str
    pdf_url: Optional[str]
    html_url: Optional[str]
    expires_at: datetime


# ── Audit Schemas ─────────────────────────────────────────────────

class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: Optional[str]
    user_email: Optional[str]
    action: str
    resource_type: Optional[str]
    resource_id: Optional[str]
    ip_address: Optional[str]
    success: bool
    created_at: datetime


# ── Health Schemas ────────────────────────────────────────────────

class ServiceStatus(BaseModel):
    name: str
    status: str  # "ok" | "degraded" | "down"
    detail: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    services: List[ServiceStatus]
