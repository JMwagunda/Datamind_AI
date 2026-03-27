"""
Security unit tests — password hashing, JWT, RBAC.
"""
import pytest
import time
from core.security import (
    hash_password, verify_password,
    create_access_token, create_refresh_token, decode_token,
    UserRole, has_permission,
)


def test_password_hash_and_verify():
    plain = "SecurePass123!"
    hashed = hash_password(plain)
    assert hashed != plain
    assert verify_password(plain, hashed)
    assert not verify_password("WrongPass!", hashed)


def test_different_hashes_same_password():
    """bcrypt uses salts — same password should produce different hashes."""
    h1 = hash_password("SamePass1!")
    h2 = hash_password("SamePass1!")
    assert h1 != h2


def test_access_token_decode():
    token = create_access_token("user-123", UserRole.ANALYST)
    payload = decode_token(token)
    assert payload["sub"] == "user-123"
    assert payload["role"] == "analyst"
    assert payload["type"] == "access"


def test_refresh_token_type():
    token = create_refresh_token("user-123", UserRole.ADMIN)
    payload = decode_token(token)
    assert payload["type"] == "refresh"


def test_invalid_token_raises():
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        decode_token("not.a.valid.token")
    assert exc.value.status_code == 401


def test_tampered_token_raises():
    from fastapi import HTTPException
    token = create_access_token("user-abc", UserRole.VIEWER)
    tampered = token[:-5] + "XXXXX"
    with pytest.raises(HTTPException):
        decode_token(tampered)


class TestRBAC:
    def test_admin_has_all_permissions(self):
        assert has_permission(UserRole.ADMIN, "manage_users")
        assert has_permission(UserRole.ADMIN, "upload_datasets")
        assert has_permission(UserRole.ADMIN, "view_audit_logs")

    def test_analyst_cannot_manage_users(self):
        assert not has_permission(UserRole.ANALYST, "manage_users")
        assert not has_permission(UserRole.ANALYST, "view_audit_logs")

    def test_analyst_can_upload(self):
        assert has_permission(UserRole.ANALYST, "upload_datasets")
        assert has_permission(UserRole.ANALYST, "run_analysis")

    def test_viewer_limited_access(self):
        assert has_permission(UserRole.VIEWER, "view_shared_reports")
        assert not has_permission(UserRole.VIEWER, "upload_datasets")
        assert not has_permission(UserRole.VIEWER, "run_analysis")
