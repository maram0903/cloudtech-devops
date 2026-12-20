from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from cloudtech_common.app import ctx
from cloudtech_common.errors import NotFound
from cloudtech_common.pagination import PageParams, paginate, where
from cloudtech_common.security import CurrentUser, require, require_internal

from .dispatcher import deliver, resolve_audience

router = APIRouter()

Category = Literal["incident", "alert", "task", "system"]
Level = Literal["info", "success", "warning", "critical"]


class PreferencesIn(BaseModel):
    incident: bool = True
    alert: bool = True
    task: bool = True
    system: bool = True
    email_digest: bool = False


class BroadcastIn(BaseModel):
    roles: list[Literal["admin", "manager", "technician", "employee"]] = Field(min_length=1)
    title: str = Field(min_length=3, max_length=200)
    message: str = Field(default="", max_length=2000)
    level: Level = "info"


class InternalNotifyIn(BaseModel):
    user_ids: list[int] = []
    roles: list[str] = []
    category: Category = "system"
    level: Level = "info"
    title: str = Field(max_length=200)
    message: str = ""
    link: Optional[str] = None


@router.get("/notifications", tags=["notifications"], summary="Mes notifications (paginé)")
def list_notifications(p: PageParams = Depends(), unread_only: bool = False, category: Optional[Category] = None,
                       user: CurrentUser = Depends(require("notifications:read"))):
    clauses, params = ["user_id = %s"], [user.id]
    if unread_only:
        clauses.append("NOT is_read")
    if category:
        clauses.append("category = %s"); params.append(category)
    w = where(clauses)
    total = ctx.db.fetch_one("SELECT count(*) AS n FROM notifications" + w, params)["n"]
    rows = ctx.db.fetch_all("SELECT * FROM notifications" + w + " ORDER BY created_at DESC LIMIT %s OFFSET %s",
                            params + [p.size, p.offset])
    return paginate(rows, total, p)


@router.get("/notifications/unread-count", tags=["notifications"], summary="Nombre de notifications non lues")
def unread_count(user: CurrentUser = Depends(require("notifications:read"))):
    return {"unread": ctx.db.fetch_one("SELECT count(*) AS n FROM notifications WHERE user_id=%s AND NOT is_read",
                                       (user.id,))["n"]}


@router.post("/notifications/{nid}/read", tags=["notifications"], summary="Marquer une notification comme lue")
def mark_read(nid: int, user: CurrentUser = Depends(require("notifications:read"))):
    row = ctx.db.fetch_one("UPDATE notifications SET is_read=true, read_at=coalesce(read_at, now()) "
                           "WHERE id=%s AND user_id=%s RETURNING *", (nid, user.id))
    if not row:
        raise NotFound("Notification", nid)
    return row


@router.post("/notifications/read-all", tags=["notifications"], summary="Tout marquer comme lu")
def mark_all_read(user: CurrentUser = Depends(require("notifications:read"))):
    n = ctx.db.execute("UPDATE notifications SET is_read=true, read_at=now() WHERE user_id=%s AND NOT is_read",
                       (user.id,))
    return {"updated": n}


@router.get("/preferences", tags=["préférences"], summary="Mes préférences de notification")
def get_preferences(user: CurrentUser = Depends(require("notifications:read"))):
    row = ctx.db.fetch_one("SELECT * FROM preferences WHERE user_id = %s", (user.id,))
    return row or {"user_id": user.id, **PreferencesIn().model_dump()}


@router.put("/preferences", tags=["préférences"], summary="Enregistrer mes préférences")
def set_preferences(body: PreferencesIn, user: CurrentUser = Depends(require("notifications:read"))):
    return ctx.db.fetch_one(
        """INSERT INTO preferences(user_id, incident, alert, task, system, email_digest) VALUES (%s,%s,%s,%s,%s,%s)
           ON CONFLICT (user_id) DO UPDATE SET incident=EXCLUDED.incident, alert=EXCLUDED.alert, task=EXCLUDED.task,
             system=EXCLUDED.system, email_digest=EXCLUDED.email_digest, updated_at=now() RETURNING *""",
        (user.id, body.incident, body.alert, body.task, body.system, body.email_digest))


@router.post("/broadcast", tags=["notifications"], summary="Diffuser une annonce à un ou plusieurs rôles")
def broadcast(body: BroadcastIn, actor: CurrentUser = Depends(require("notifications:broadcast"))):
    ids = resolve_audience({"roles": body.roles})
    n = deliver(ids, "system", body.level, body.title, body.message or f"Annonce de {actor.name}")
    ctx.bus.audit(actor, "broadcast", "notification", None, {"roles": body.roles, "recipients": n})
    return {"recipients": n}


@router.post("/internal/notifications", tags=["interne"], dependencies=[Depends(require_internal)])
def internal_notify(body: InternalNotifyIn):
    ids = resolve_audience({"user_ids": body.user_ids, "roles": body.roles})
    return {"recipients": deliver(ids, body.category, body.level, body.title, body.message, body.link)}


@router.get("/internal/stats", tags=["interne"], dependencies=[Depends(require_internal)])
def internal_stats():
    row = ctx.db.fetch_one("SELECT count(*) AS total, count(*) FILTER (WHERE NOT is_read) AS unread, "
                           "count(*) FILTER (WHERE created_at > now() - interval '24 hours') AS last_24h FROM notifications")
    return {"notifications_total": row["total"], "notifications_unread": row["unread"],
            "notifications_last_24h": row["last_24h"]}
