"""Transformation des événements métier en notifications ciblées."""
import logging
from typing import Iterable, Optional

from cloudtech_common.app import ctx
from cloudtech_common.errors import ApiError
from cloudtech_common.events import claim_event
from cloudtech_common.http import client_for

log = logging.getLogger("notification.dispatch")

SEVERITY_LEVEL = {"critical": "critical", "high": "warning", "medium": "warning", "low": "info",
                  "warning": "warning", "info": "info"}


def build(event: dict) -> Optional[dict]:
    """Événement → (destinataires, contenu). Pure, testable. Retourne None si non pertinent."""
    t, p = event.get("type"), event.get("payload", {})
    if t == "incident.created":
        origin = "détecté par la supervision" if p.get("source") == "monitoring" else "déclaré"
        return {"audience": {"roles": ["technician"], "exclude": p.get("exclude_user_id")},
                "category": "incident", "level": SEVERITY_LEVEL.get(p.get("severity"), "info"),
                "title": f"Nouvel incident {p.get('reference')} ({p.get('severity')})",
                "message": f"{p.get('title')} — {origin}.", "link": f"/incidents/{p.get('incident_id')}"}
    if t == "incident.assigned":
        return {"audience": {"user_ids": [p.get("user_id")]}, "category": "incident", "level": "warning",
                "title": f"Incident {p.get('reference')} assigné",
                "message": f"{p.get('assigned_by')} vous a assigné : {p.get('title')}",
                "link": f"/incidents/{p.get('incident_id')}"}
    if t == "incident.status_changed":
        labels = {"open": "rouvert", "in_progress": "en cours", "resolved": "résolu", "closed": "clôturé"}
        return {"audience": {"user_ids": p.get("notify_user_ids", [])}, "category": "incident",
                "level": "success" if p.get("status") in ("resolved", "closed") else "info",
                "title": f"Incident {p.get('reference')} {labels.get(p.get('status'), p.get('status'))}",
                "message": p.get("title", ""), "link": f"/incidents/{p.get('incident_id')}"}
    if t == "alert.created":
        suffix = f" — incident {p['incident_ref']} ouvert" if p.get("incident_ref") else ""
        return {"audience": {"roles": ["technician"]}, "category": "alert",
                "level": SEVERITY_LEVEL.get(p.get("severity"), "warning"),
                "title": f"Alerte {p.get('severity')} : {p.get('service_name')}",
                "message": f"{p.get('message')}{suffix}", "link": "/supervision"}
    if t == "task.assigned":
        return {"audience": {"user_ids": [p.get("user_id")]}, "category": "task", "level": "info",
                "title": "Nouvelle tâche assignée", "message": f"{p.get('assigned_by')} vous a confié : {p.get('title')}",
                "link": f"/projets/{p.get('project_id')}"}
    return None


def resolve_audience(audience: dict) -> list[int]:
    ids: set[int] = {int(u) for u in audience.get("user_ids", []) if u}
    roles = audience.get("roles")
    if roles:
        try:
            users = client_for("auth").get("/internal/users", params={"role": ",".join(roles)})
            ids |= {u["id"] for u in users}
        except ApiError as exc:
            log.warning("Annuaire indisponible, notification non distribuée", extra={"ctx": {"error": exc.code}})
    ids.discard(audience.get("exclude"))
    return sorted(ids)


def deliver(user_ids: Iterable[int], category: str, level: str, title: str, message: str,
            link: Optional[str] = None, conn=None) -> int:
    ids = list(user_ids)
    if not ids:
        return 0
    muted = {r["user_id"] for r in ctx.db.fetch_all(
        f"SELECT user_id FROM preferences WHERE user_id = ANY(%s) AND NOT {category}", (ids,))}
    targets = [u for u in ids if u not in muted]

    def _insert(c) -> None:
        for uid in targets:
            c.execute("INSERT INTO notifications(user_id, category, level, title, message, link) "
                      "VALUES (%s,%s,%s,%s,%s,%s)", (uid, category, level, title[:200], message, link))

    if conn is not None:
        _insert(conn)
    else:
        with ctx.db.tx() as c:
            _insert(c)
    return len(targets)


def handle(event: dict) -> None:
    spec = build(event)
    if not spec:
        return
    # L'annuaire est interrogé hors transaction (appel HTTP), puis claim et écritures sont atomiques.
    user_ids = resolve_audience(spec["audience"])
    with ctx.db.tx() as conn:
        if not claim_event(conn, event):
            log.info("Événement déjà traité, ignoré", extra={"ctx": {"eventId": event.get("eventId")}})
            return
        n = deliver(user_ids, spec["category"], spec["level"], spec["title"],
                    spec["message"], spec.get("link"), conn=conn)
    log.info("Notifications distribuées", extra={"ctx": {"event": event.get("type"), "count": n}})
