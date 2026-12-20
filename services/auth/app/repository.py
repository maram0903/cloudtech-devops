"""Accès aux tables du schéma auth (seul ce service y écrit)."""
from typing import Optional

from cloudtech_common.app import ctx
from cloudtech_common.pagination import where

USER_SELECT = """
SELECT u.id, u.email, u.full_name, r.name AS role, r.label AS role_label,
       u.is_active, u.created_at, u.last_login_at, u.password_hash
FROM users u JOIN roles r ON r.id = u.role_id
"""


def public(user: dict) -> dict:
    return {k: v for k, v in user.items() if k != "password_hash"}


def get_user_by_email(email: str) -> Optional[dict]:
    return ctx.db.fetch_one(USER_SELECT + " WHERE u.email = %s", (email.lower(),))


def get_user(user_id: int) -> Optional[dict]:
    return ctx.db.fetch_one(USER_SELECT + " WHERE u.id = %s", (user_id,))


def role_permissions(role: str) -> list[str]:
    rows = ctx.db.fetch_all(
        """SELECT p.code FROM permissions p
           JOIN role_permissions rp ON rp.permission_id = p.id
           JOIN roles r ON r.id = rp.role_id WHERE r.name = %s ORDER BY p.code""",
        (role,),
    )
    return [r["code"] for r in rows]


def role_id(name: str) -> Optional[int]:
    row = ctx.db.fetch_one("SELECT id FROM roles WHERE name = %s", (name,))
    return row["id"] if row else None


def list_users(search: Optional[str], role: Optional[str], active: Optional[bool], limit: int, offset: int):
    clauses, params = [], []
    if search:
        clauses.append("(lower(u.full_name) LIKE %s OR u.email LIKE %s)")
        like = f"%{search.lower()}%"
        params += [like, like]
    if role:
        clauses.append("r.name = %s")
        params.append(role)
    if active is not None:
        clauses.append("u.is_active = %s")
        params.append(active)
    w = where(clauses)
    total = ctx.db.fetch_one(
        "SELECT count(*) AS n FROM users u JOIN roles r ON r.id = u.role_id" + w, params)["n"]
    rows = ctx.db.fetch_all(USER_SELECT + w + " ORDER BY u.full_name LIMIT %s OFFSET %s",
                            params + [limit, offset])
    return [public(r) for r in rows], total
