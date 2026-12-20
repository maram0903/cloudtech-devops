from typing import Optional

from fastapi import APIRouter, Depends, Query

from cloudtech_common.app import ctx
from cloudtech_common.errors import BadRequest, NotFound
from cloudtech_common.http import client_for
from cloudtech_common.pagination import PageParams, paginate, where
from cloudtech_common.security import CurrentUser, require, require_internal

from .logic import STATUS_LABELS, can_transition, sla_state
from .schemas import AssignIn, CommentIn, FromAlertIn, IncidentIn, IncidentUpdate, SlaRuleIn, StatusIn

router = APIRouter()


def _with_sla(row: dict) -> dict:
    row["sla"] = sla_state(row)
    return row


def _incident(iid: int) -> dict:
    row = ctx.db.fetch_one("SELECT * FROM incidents WHERE id = %s", (iid,))
    if not row:
        raise NotFound("Incident", iid)
    return _with_sla(row)


def _insert(conn, title, description, severity, source, alert_id, service_name, reporter_id, reporter_name) -> dict:
    sla = conn.execute("SELECT * FROM sla_rules WHERE severity = %s", (severity,)).fetchone()
    return conn.execute(
        """INSERT INTO incidents(title, description, severity, source, alert_id, service_name, reporter_user_id,
                                 reporter_name, response_due_at, resolution_due_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s, now() + make_interval(mins => %s), now() + make_interval(mins => %s))
           RETURNING *""",
        (title, description, severity, source, alert_id, service_name, reporter_id, reporter_name,
         sla["response_minutes"], sla["resolution_minutes"])).fetchone()


def _system_comment(conn, iid: int, text: str, actor: Optional[CurrentUser] = None) -> None:
    conn.execute("INSERT INTO incident_comments(incident_id, author_user_id, author_name, body, kind) "
                 "VALUES (%s,%s,%s,%s,'system')", (iid, actor.id if actor else None,
                                                    actor.name if actor else "Système", text))


# ---------------------------------------------------------------- Incidents
@router.get("/incidents", tags=["incidents"], summary="Lister les incidents (paginé, filtres)")
def list_incidents(
    p: PageParams = Depends(),
    status: Optional[str] = Query(None, description="Un ou plusieurs états séparés par des virgules"),
    severity: Optional[str] = None,
    assignee_user_id: Optional[int] = None,
    mine: bool = False,
    unassigned: bool = False,
    search: Optional[str] = Query(None, max_length=80),
    user: CurrentUser = Depends(require("incidents:read")),
):
    clauses, params = [], []
    if status:
        clauses.append("status = ANY(%s)"); params.append(status.split(","))
    if severity:
        clauses.append("severity = %s"); params.append(severity)
    if assignee_user_id or mine:
        clauses.append("assignee_user_id = %s"); params.append(user.id if mine else assignee_user_id)
    if unassigned:
        clauses.append("assignee_user_id IS NULL")
    if search:
        clauses.append("(lower(title) LIKE %s OR lower(reference) LIKE %s OR lower(coalesce(service_name,'')) LIKE %s)")
        params += [f"%{search.lower()}%"] * 3
    w = where(clauses)
    total = ctx.db.fetch_one("SELECT count(*) AS n FROM incidents" + w, params)["n"]
    rows = ctx.db.fetch_all(
        "SELECT * FROM incidents" + w + " ORDER BY CASE status WHEN 'open' THEN 0 WHEN 'in_progress' THEN 1 "
        "WHEN 'resolved' THEN 2 ELSE 3 END, CASE severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1 "
        "WHEN 'medium' THEN 2 ELSE 3 END, created_at DESC LIMIT %s OFFSET %s", params + [p.size, p.offset])
    return paginate([_with_sla(r) for r in rows], total, p)


@router.post("/incidents", status_code=201, tags=["incidents"], summary="Déclarer un incident")
def create_incident(body: IncidentIn, actor: CurrentUser = Depends(require("incidents:write"))):
    with ctx.db.tx() as conn:
        inc = _insert(conn, body.title.strip(), body.description, body.severity, "manual", None,
                      body.service_name, actor.id, actor.name)
        _system_comment(conn, inc["id"], f"Incident déclaré par {actor.name}", actor)
    ctx.bus.audit(actor, "create", "incident", inc["reference"], {"severity": body.severity})
    ctx.bus.publish("incident.created", {"incident_id": inc["id"], "reference": inc["reference"],
                                         "title": inc["title"], "severity": inc["severity"],
                                         "source": "manual", "exclude_user_id": actor.id})
    return _incident(inc["id"])


@router.get("/incidents/{iid}", tags=["incidents"], summary="Détail avec commentaires et SLA")
def get_incident(iid: int, _: CurrentUser = Depends(require("incidents:read"))):
    inc = _incident(iid)
    inc["comments"] = ctx.db.fetch_all(
        "SELECT * FROM incident_comments WHERE incident_id = %s ORDER BY created_at, id", (iid,))
    return inc


@router.patch("/incidents/{iid}", tags=["incidents"], summary="Modifier titre, description ou sévérité")
def update_incident(iid: int, body: IncidentUpdate, actor: CurrentUser = Depends(require("incidents:write"))):
    current = _incident(iid)
    if current["status"] == "closed":
        raise BadRequest("Un incident clôturé n'est plus modifiable")
    data = body.model_dump(exclude_unset=True)
    if data:
        sets = ", ".join(f"{k} = %s" for k in data)
        with ctx.db.tx() as conn:
            conn.execute(f"UPDATE incidents SET {sets}, updated_at = now() WHERE id = %s", list(data.values()) + [iid])
            if "severity" in data and data["severity"] != current["severity"]:
                sla = conn.execute("SELECT * FROM sla_rules WHERE severity=%s", (data["severity"],)).fetchone()
                conn.execute("UPDATE incidents SET response_due_at = created_at + make_interval(mins => %s), "
                             "resolution_due_at = created_at + make_interval(mins => %s) WHERE id = %s",
                             (sla["response_minutes"], sla["resolution_minutes"], iid))
                _system_comment(conn, iid, f"Sévérité modifiée : {current['severity']} → {data['severity']}", actor)
        ctx.bus.audit(actor, "update", "incident", current["reference"], data)
    return _incident(iid)


@router.post("/incidents/{iid}/status", tags=["incidents"], summary="Changer l'état (cycle de vie contrôlé)")
def change_status(iid: int, body: StatusIn, actor: CurrentUser = Depends(require("incidents:write"))):
    inc = _incident(iid)
    if not can_transition(inc["status"], body.status):
        raise BadRequest(f"Transition interdite : {STATUS_LABELS[inc['status']]} → {STATUS_LABELS[body.status]}")
    if body.status == "resolved" and not (body.note and body.note.strip()):
        raise BadRequest("Une note de résolution est obligatoire")
    stamps = {
        "in_progress": ", acknowledged_at = COALESCE(acknowledged_at, now())",
        "resolved": ", resolved_at = now(), resolution_note = %s",
        "closed": ", closed_at = now()",
        "open": ", resolved_at = NULL",
    }
    extra = stamps.get(body.status, "")
    params: list = [body.status] + ([body.note] if body.status == "resolved" else []) + [iid]
    with ctx.db.tx() as conn:
        if inc["status"] == "resolved" and body.status == "in_progress":
            conn.execute("UPDATE incidents SET resolved_at = NULL WHERE id = %s", (iid,))
        conn.execute(f"UPDATE incidents SET status = %s, updated_at = now(){extra} WHERE id = %s", params)
        msg = f"État : {STATUS_LABELS[inc['status']]} → {STATUS_LABELS[body.status]}"
        _system_comment(conn, iid, msg + (f" — {body.note}" if body.note else ""), actor)
    ctx.bus.audit(actor, "status", "incident", inc["reference"], {"from": inc["status"], "to": body.status})
    ctx.bus.publish("incident.status_changed", {
        "incident_id": iid, "reference": inc["reference"], "title": inc["title"], "status": body.status,
        "notify_user_ids": [u for u in {inc["reporter_user_id"], inc["assignee_user_id"]} if u and u != actor.id],
    })
    return get_incident(iid, actor)


@router.post("/incidents/{iid}/assign", tags=["incidents"], summary="Assigner / prendre en charge")
def assign(iid: int, body: AssignIn, actor: CurrentUser = Depends(require("incidents:assign"))):
    inc = _incident(iid)
    if inc["status"] in ("resolved", "closed"):
        raise BadRequest("Impossible d'assigner un incident résolu ou clôturé")
    if body.user_id is None or body.user_id == actor.id:
        uid, name = actor.id, actor.name
    else:
        techs = client_for("auth").get("/internal/users", params={"role": "technician,admin"})
        match = next((u for u in techs if u["id"] == body.user_id), None)
        if not match:
            raise BadRequest("L'utilisateur choisi n'est pas un technicien actif")
        uid, name = match["id"], match["full_name"]
    with ctx.db.tx() as conn:
        conn.execute("UPDATE incidents SET assignee_user_id=%s, assignee_name=%s, updated_at=now(), "
                     "status = CASE WHEN status='open' THEN 'in_progress' ELSE status END, "
                     "acknowledged_at = COALESCE(acknowledged_at, now()) WHERE id=%s", (uid, name, iid))
        _system_comment(conn, iid, f"Assigné à {name}" if uid != actor.id else f"Pris en charge par {name}", actor)
    ctx.bus.audit(actor, "assign", "incident", inc["reference"], {"assignee": name})
    if uid != actor.id:
        ctx.bus.publish("incident.assigned", {"incident_id": iid, "reference": inc["reference"],
                                              "title": inc["title"], "user_id": uid, "assigned_by": actor.name})
    return get_incident(iid, actor)


@router.post("/incidents/{iid}/comments", status_code=201, tags=["incidents"], summary="Ajouter un commentaire")
def add_comment(iid: int, body: CommentIn, actor: CurrentUser = Depends(require("incidents:write"))):
    inc = _incident(iid)
    row = ctx.db.fetch_one(
        "INSERT INTO incident_comments(incident_id, author_user_id, author_name, body) VALUES (%s,%s,%s,%s) RETURNING *",
        (iid, actor.id, actor.name, body.body.strip()))
    ctx.db.execute("UPDATE incidents SET updated_at = now() WHERE id = %s", (iid,))
    ctx.bus.audit(actor, "comment", "incident", inc["reference"])
    return row


# ---------------------------------------------------------------- SLA
@router.get("/sla-rules", tags=["sla"], summary="Lister les règles SLA")
def list_sla(_: CurrentUser = Depends(require("incidents:read"))):
    return ctx.db.fetch_all("SELECT * FROM sla_rules ORDER BY response_minutes")


@router.put("/sla-rules/{severity}", tags=["sla"], summary="Modifier une règle SLA")
def update_sla(severity: str, body: SlaRuleIn, actor: CurrentUser = Depends(require("settings:manage"))):
    if body.resolution_minutes < body.response_minutes:
        raise BadRequest("Le délai de résolution doit être supérieur au délai de prise en charge")
    row = ctx.db.fetch_one("UPDATE sla_rules SET response_minutes=%s, resolution_minutes=%s WHERE severity=%s RETURNING *",
                           (body.response_minutes, body.resolution_minutes, severity))
    if not row:
        raise NotFound("Règle SLA", severity)
    ctx.bus.audit(actor, "update", "sla_rule", severity, body.model_dump())
    return row


# ---------------------------------------------------------------- Interne
@router.post("/internal/incidents/from-alert", status_code=201, tags=["interne"],
             dependencies=[Depends(require_internal)], summary="Création d'incident depuis une alerte (idempotent)")
def from_alert(body: FromAlertIn):
    existing = ctx.db.fetch_one("SELECT id, reference FROM incidents WHERE alert_id = %s", (body.alert_id,))
    if existing:
        return existing
    with ctx.db.tx() as conn:
        inc = _insert(conn, body.title, body.description, body.severity, "monitoring", body.alert_id,
                      body.service_name, None, "Supervision automatique")
        _system_comment(conn, inc["id"], f"Incident ouvert automatiquement suite à l'alerte #{body.alert_id}")
    ctx.bus.publish("incident.created", {"incident_id": inc["id"], "reference": inc["reference"],
                                         "title": inc["title"], "severity": inc["severity"], "source": "monitoring"})
    ctx.bus.publish("audit", {"actor_id": None, "actor_email": "monitoring-service", "action": "create_from_alert",
                              "entity": "incident", "entity_id": inc["reference"], "details": {"alert_id": body.alert_id}})
    return {"id": inc["id"], "reference": inc["reference"]}


@router.get("/internal/stats", tags=["interne"], dependencies=[Depends(require_internal)])
def internal_stats():
    by_status = ctx.db.fetch_all("SELECT status, count(*) AS n FROM incidents GROUP BY status")
    by_sev = ctx.db.fetch_all("SELECT severity, count(*) AS n FROM incidents WHERE status IN ('open','in_progress') "
                              "GROUP BY severity")
    mttr = ctx.db.fetch_one("SELECT round(avg(extract(epoch FROM resolved_at - created_at) / 60)) AS m FROM incidents "
                            "WHERE resolved_at IS NOT NULL AND created_at > now() - interval '30 days'")["m"]
    mtta = ctx.db.fetch_one("SELECT round(avg(extract(epoch FROM acknowledged_at - created_at) / 60)) AS m FROM incidents "
                            "WHERE acknowledged_at IS NOT NULL AND created_at > now() - interval '30 days'")["m"]
    sla = ctx.db.fetch_one(
        "SELECT count(*) FILTER (WHERE coalesce(resolved_at, now()) > resolution_due_at) AS breached, count(*) AS total "
        "FROM incidents WHERE created_at > now() - interval '30 days'")
    trend = ctx.db.fetch_all(
        "SELECT to_char(d, 'YYYY-MM-DD') AS day, "
        " (SELECT count(*) FROM incidents i WHERE i.created_at::date = d) AS created, "
        " (SELECT count(*) FROM incidents i WHERE i.resolved_at::date = d) AS resolved "
        "FROM generate_series(current_date - 13, current_date, interval '1 day') AS d ORDER BY d")
    total = sla["total"] or 0
    return {
        "incidents_total": sum(r["n"] for r in by_status),
        "incidents_by_status": {r["status"]: r["n"] for r in by_status},
        "open_by_severity": {r["severity"]: r["n"] for r in by_sev},
        "mttr_minutes": int(mttr) if mttr is not None else None,
        "mtta_minutes": int(mtta) if mtta is not None else None,
        "sla_compliance": round(100 * (total - sla["breached"]) / total, 1) if total else None,
        "trend_14d": trend,
    }
