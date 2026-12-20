from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from cloudtech_common.app import ctx
from cloudtech_common.errors import BadRequest, Conflict, NotFound
from cloudtech_common.pagination import PageParams, paginate, where
from cloudtech_common.security import CurrentUser, require, require_internal

from .schemas import AuditIn, DepartmentIn, DepartmentOut, DepartmentUpdate, SettingIn, SettingOut
from .settings_rules import validate_setting

router = APIRouter()


# ---------------------------------------------------------------- Départements
@router.get("/departments", response_model=list[DepartmentOut], tags=["départements"], summary="Lister les départements")
def list_departments(include_inactive: bool = False, _: CurrentUser = Depends(require("departments:read"))):
    sql = "SELECT * FROM departments" + ("" if include_inactive else " WHERE is_active") + " ORDER BY name"
    return ctx.db.fetch_all(sql)


@router.post("/departments", response_model=DepartmentOut, status_code=201, tags=["départements"], summary="Créer un département")
def create_department(body: DepartmentIn, actor: CurrentUser = Depends(require("departments:manage"))):
    try:
        row = ctx.db.fetch_one(
            "INSERT INTO departments(code, name, description, head_name, location) VALUES (%s,%s,%s,%s,%s) RETURNING *",
            (body.code, body.name.strip(), body.description, body.head_name, body.location))
    except UniqueViolation:
        raise Conflict("Un département avec ce code ou ce nom existe déjà")
    ctx.bus.audit(actor, "create", "department", row["id"], {"code": row["code"]})
    return row


@router.get("/departments/{dep_id}", response_model=DepartmentOut, tags=["départements"], summary="Consulter un département")
def get_department(dep_id: int, _: CurrentUser = Depends(require("departments:read"))):
    row = ctx.db.fetch_one("SELECT * FROM departments WHERE id = %s", (dep_id,))
    if not row:
        raise NotFound("Département", dep_id)
    return row


@router.patch("/departments/{dep_id}", response_model=DepartmentOut, tags=["départements"], summary="Modifier un département")
def update_department(dep_id: int, body: DepartmentUpdate, actor: CurrentUser = Depends(require("departments:manage"))):
    data = body.model_dump(exclude_unset=True)
    if not data:
        return get_department(dep_id, actor)
    sets = ", ".join(f"{k} = %s" for k in data)
    try:
        row = ctx.db.fetch_one(f"UPDATE departments SET {sets}, updated_at = now() WHERE id = %s RETURNING *",
                               list(data.values()) + [dep_id])
    except UniqueViolation:
        raise Conflict("Un département porte déjà ce nom")
    if not row:
        raise NotFound("Département", dep_id)
    ctx.bus.audit(actor, "update", "department", dep_id, data)
    return row


@router.delete("/departments/{dep_id}", status_code=204, tags=["départements"], summary="Archiver un département")
def archive_department(dep_id: int, actor: CurrentUser = Depends(require("departments:manage"))):
    if ctx.db.execute("UPDATE departments SET is_active = false, updated_at = now() WHERE id = %s", (dep_id,)) == 0:
        raise NotFound("Département", dep_id)
    ctx.bus.audit(actor, "archive", "department", dep_id)


# ---------------------------------------------------------------- Paramètres
@router.get("/settings", response_model=list[SettingOut], tags=["paramètres"], summary="Lister les paramètres généraux")
def list_settings(_: CurrentUser = Depends(require("departments:read"))):
    return ctx.db.fetch_all("SELECT * FROM settings ORDER BY category, key")


@router.put("/settings/{key}", response_model=SettingOut, tags=["paramètres"], summary="Modifier un paramètre")
def update_setting(key: str, body: SettingIn, actor: CurrentUser = Depends(require("settings:manage"))):
    if not ctx.db.fetch_one("SELECT key FROM settings WHERE key = %s", (key,)):
        raise NotFound("Paramètre", key)
    error = validate_setting(key, body.value)
    if error:
        raise BadRequest(error)
    row = ctx.db.fetch_one(
        "UPDATE settings SET value = %s, updated_at = now(), updated_by = %s WHERE key = %s RETURNING *",
        (Jsonb(body.value), actor.email, key))
    ctx.bus.audit(actor, "update", "setting", key, {"value": body.value})
    return row


# ---------------------------------------------------------------- Audit
@router.get("/audit", tags=["audit"], summary="Journal d'audit (paginé, filtrable)")
def list_audit(
    p: PageParams = Depends(),
    service: Optional[str] = None,
    action: Optional[str] = None,
    actor: Optional[str] = Query(None, max_length=160),
    since: Optional[datetime] = None,
    _: CurrentUser = Depends(require("audit:read")),
):
    clauses, params = [], []
    if service:
        clauses.append("service = %s"); params.append(service)
    if action:
        clauses.append("action = %s"); params.append(action)
    if actor:
        clauses.append("actor_email ILIKE %s"); params.append(f"%{actor}%")
    if since:
        clauses.append("ts >= %s"); params.append(since)
    w = where(clauses)
    total = ctx.db.fetch_one("SELECT count(*) AS n FROM audit_events" + w, params)["n"]
    rows = ctx.db.fetch_all("SELECT * FROM audit_events" + w + " ORDER BY ts DESC LIMIT %s OFFSET %s",
                            params + [p.size, p.offset])
    return paginate(rows, total, p)


def store_audit(event: AuditIn, conn=None) -> None:
    sql = ("INSERT INTO audit_events(service, actor_id, actor_email, action, entity, entity_id, details) "
           "VALUES (%s,%s,%s,%s,%s,%s,%s)")
    params = (event.service, event.actor_id, event.actor_email or "system", event.action, event.entity,
              event.entity_id, Jsonb(event.details))
    if conn is None:
        ctx.db.execute(sql, params)
    else:
        conn.execute(sql, params)


# ---------------------------------------------------------------- Interne
@router.post("/internal/audit", status_code=202, tags=["interne"], dependencies=[Depends(require_internal)])
def internal_audit(event: AuditIn):
    store_audit(event)
    return {"accepted": True}


@router.get("/internal/departments/{dep_id}", tags=["interne"], dependencies=[Depends(require_internal)])
def internal_department(dep_id: int):
    row = ctx.db.fetch_one("SELECT id, code, name, is_active FROM departments WHERE id = %s", (dep_id,))
    if not row:
        raise NotFound("Département", dep_id)
    return row


@router.get("/internal/settings/{key}", tags=["interne"], dependencies=[Depends(require_internal)])
def internal_setting(key: str):
    row = ctx.db.fetch_one("SELECT key, value FROM settings WHERE key = %s", (key,))
    if not row:
        raise NotFound("Paramètre", key)
    return row
