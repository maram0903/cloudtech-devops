"""Tests unitaires Auth : mots de passe, JWT, RBAC, validation des entrées."""
import time

import jwt
import pytest
from pydantic import ValidationError

from app.passwords import hash_password, is_strong, verify_password
from app.rbac import PERMISSIONS, ROLES
from app.schemas import UserCreate
from cloudtech_common.config import get_settings
from cloudtech_common.errors import Unauthorized
from cloudtech_common.security import create_token, decode_token


def test_password_hash_roundtrip():
    h = hash_password("Secret123")
    assert h != "Secret123" and h.startswith("$2")
    assert verify_password("Secret123", h)
    assert not verify_password("secret123", h)


@pytest.mark.parametrize("pwd,ok", [("Abcdefg1", True), ("abcdefg1", False), ("ABCDEFG1", False),
                                    ("Abcdefgh", False), ("Ab1", False)])
def test_password_policy(pwd, ok):
    assert is_strong(pwd) is ok


def test_jwt_roundtrip_contains_permissions():
    token, exp = create_token(7, "a@b.c", "Alice", "manager", ["projects:read"])
    user = decode_token(token)
    assert user.id == 7 and user.role == "manager"
    assert user.has("projects:read") and not user.has("users:manage")
    assert exp > time.time()


def test_jwt_tampered_or_expired_rejected():
    token, _ = create_token(1, "a@b.c", "A", "admin", [])
    with pytest.raises(Unauthorized):
        decode_token(token[:-2] + "xx")
    s = get_settings()
    expired = jwt.encode({"sub": "1", "jti": "x", "exp": int(time.time()) - 10, "iss": "cloudtech360-auth"},
                         s.jwt_secret, algorithm=s.jwt_algorithm)
    with pytest.raises(Unauthorized):
        decode_token(expired)


def test_roles_reference_only_known_permissions():
    for role in ROLES.values():
        assert set(role["permissions"]) <= set(PERMISSIONS)
    assert set(ROLES["admin"]["permissions"]) == set(PERMISSIONS)
    assert "users:manage" not in ROLES["technician"]["permissions"]


def test_user_create_validation():
    with pytest.raises(ValidationError):
        UserCreate(email="bad", full_name="X Y", role="admin", password="Abcdefg1")
    with pytest.raises(ValidationError):
        UserCreate(email="a@b.co", full_name="X Y", role="superuser", password="Abcdefg1")
    assert UserCreate(email="a@b.co", full_name="X Y", role="employee", password="Abcdefg1").role == "employee"
