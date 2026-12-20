"""Sécurité : validation JWT, révocation (Redis), RBAC et appels internes.

Le JWT est émis par l'Auth Service et validé localement par chaque service
(secret partagé HS256). Les jetons révoqués (logout) sont listés dans Redis.
Chaque opération sensible déclare la permission requise : refus par défaut.
"""
import hmac
import time
import uuid
from dataclasses import dataclass, field
from typing import Callable, Optional

import jwt
from fastapi import Depends, Header, Request

from .config import get_settings
from .errors import Forbidden, Unauthorized

REVOKED_PREFIX = "auth:revoked:"


@dataclass
class CurrentUser:
    id: int
    email: str
    name: str
    role: str
    permissions: set[str] = field(default_factory=set)
    jti: str = ""
    exp: int = 0

    def has(self, *perms: str) -> bool:
        return all(p in self.permissions for p in perms)

    def has_any(self, *perms: str) -> bool:
        return any(p in self.permissions for p in perms)


def create_token(user_id: int, email: str, name: str, role: str, permissions: list[str]) -> tuple[str, int]:
    s = get_settings()
    now = int(time.time())
    exp = now + s.jwt_expires_minutes * 60
    payload = {
        "sub": str(user_id), "email": email, "name": name, "role": role,
        "perms": sorted(permissions), "iat": now, "exp": exp, "jti": uuid.uuid4().hex,
        "iss": "cloudtech360-auth",
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm), exp


def decode_token(token: str) -> CurrentUser:
    s = get_settings()
    try:
        data = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm],
                          options={"require": ["exp", "sub", "jti"]}, issuer="cloudtech360-auth")
    except jwt.ExpiredSignatureError:
        raise Unauthorized("Session expirée, veuillez vous reconnecter")
    except jwt.PyJWTError:
        raise Unauthorized("Jeton invalide")
    return CurrentUser(
        id=int(data["sub"]), email=data.get("email", ""), name=data.get("name", ""),
        role=data.get("role", ""), permissions=set(data.get("perms", [])),
        jti=data["jti"], exp=int(data["exp"]),
    )


def _bearer(authorization: Optional[str]) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise Unauthorized()
    return authorization.split(" ", 1)[1].strip()


def get_current_user(request: Request, authorization: Optional[str] = Header(default=None)) -> CurrentUser:
    user = decode_token(_bearer(authorization))
    redis = getattr(request.app.state, "redis", None)
    if redis is not None:
        try:
            if redis.exists(REVOKED_PREFIX + user.jti):
                raise Unauthorized("Session révoquée")
        except Unauthorized:
            raise
        except Exception:  # Redis indisponible : on n'empêche pas la validation du JWT signé
            pass
    request.state.user = user
    return user


def require(*perms: str) -> Callable[..., CurrentUser]:
    """Dépendance FastAPI : exige toutes les permissions listées."""
    def _dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not user.has(*perms):
            raise Forbidden(f"Permission requise : {', '.join(perms)}")
        return user
    return _dep


def require_any(*perms: str) -> Callable[..., CurrentUser]:
    def _dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not user.has_any(*perms):
            raise Forbidden(f"Une des permissions suivantes est requise : {', '.join(perms)}")
        return user
    return _dep


def require_internal(x_internal_token: Optional[str] = Header(default=None)) -> None:
    """Protège les routes /internal/* réservées aux appels interservices."""
    expected = get_settings().internal_api_key
    if not x_internal_token or not hmac.compare_digest(x_internal_token, expected):
        raise Forbidden("Route interne : jeton de service requis")
