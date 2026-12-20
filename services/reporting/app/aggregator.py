"""Agrégation des indicateurs : appels parallèles aux /internal/stats de chaque service.

Un service indisponible ne bloque pas le tableau de bord : sa section est
marquée `unavailable` et les autres indicateurs restent affichés.
"""
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from cloudtech_common.app import ctx
from cloudtech_common.errors import ApiError
from cloudtech_common.http import client_for

log = logging.getLogger("reporting.aggregator")

SOURCES = ["auth", "employee", "project", "monitoring", "incident", "notification"]
CACHE_KEY = "reporting:overview"
CACHE_TTL = 20


def _fetch(name: str) -> tuple[str, dict | None]:
    try:
        return name, client_for(name, timeout=2.5, retries=1).get("/internal/stats")
    except ApiError as exc:
        log.warning("Source de reporting indisponible", extra={"ctx": {"source": name, "error": exc.code}})
        return name, None


def compute() -> dict:
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        results = dict(pool.map(_fetch, SOURCES))
    return summarize(results)


def summarize(results: dict[str, dict | None]) -> dict:
    """Pure : construit la vue synthétique à partir des statistiques brutes."""
    def g(src, key, default=None):
        return (results.get(src) or {}).get(key, default)

    proj_status = g("project", "projects_by_status", {}) or {}
    inc_status = g("incident", "incidents_by_status", {}) or {}
    svc_status = g("monitoring", "services_by_status", {}) or {}
    kpis = {
        "users_active": g("auth", "users_total"),
        "employees_total": g("employee", "employees_total"),
        "teams_total": g("employee", "teams_total"),
        "projects_active": proj_status.get("active") if results.get("project") else None,
        "projects_total": g("project", "projects_total"),
        "projects_late": g("project", "projects_late"),
        "tasks_overdue": g("project", "tasks_overdue"),
        "tasks_done_last_7d": g("project", "tasks_done_last_7d"),
        "incidents_open": (inc_status.get("open", 0) + inc_status.get("in_progress", 0)) if results.get("incident") else None,
        "incidents_total": g("incident", "incidents_total"),
        "mttr_minutes": g("incident", "mttr_minutes"),
        "mtta_minutes": g("incident", "mtta_minutes"),
        "sla_compliance": g("incident", "sla_compliance"),
        "services_total": g("monitoring", "services_total"),
        "services_down": svc_status.get("down", 0) if results.get("monitoring") else None,
        "services_degraded": svc_status.get("degraded", 0) if results.get("monitoring") else None,
        "availability_24h": g("monitoring", "availability_24h"),
        "alerts_open": sum((g("monitoring", "open_alerts_by_severity", {}) or {}).values()) if results.get("monitoring") else None,
        "notifications_unread": g("notification", "notifications_unread"),
    }
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": {k: ("ok" if v is not None else "unavailable") for k, v in results.items()},
        "kpis": kpis,
        "breakdowns": {
            "projects_by_status": proj_status,
            "tasks_by_status": g("project", "tasks_by_status", {}),
            "incidents_by_status": inc_status,
            "incidents_open_by_severity": g("incident", "open_by_severity", {}),
            "services_by_status": svc_status,
            "alerts_by_severity": g("monitoring", "open_alerts_by_severity", {}),
            "employees_by_department": g("employee", "employees_by_department", []),
            "users_by_role": g("auth", "users_by_role", {}),
        },
        "series": {
            "incidents_trend_14d": g("incident", "trend_14d", []),
            "availability_by_service": g("monitoring", "availability_by_service", []),
        },
    }


def overview(force: bool = False) -> dict:
    if not force:
        try:
            cached = ctx.redis.get(CACHE_KEY)
            if cached:
                data = json.loads(cached)
                data["cached"] = True
                return data
        except Exception:  # noqa: BLE001
            pass
    data = compute()
    try:
        ctx.redis.setex(CACHE_KEY, CACHE_TTL, json.dumps(data, default=str))
    except Exception:  # noqa: BLE001
        pass
    data["cached"] = False
    return data


def snapshot() -> None:
    data = overview(force=True)
    ctx.db.execute("INSERT INTO kpi_snapshots(payload) VALUES (%s)", (Jsonb({"kpis": data["kpis"]}),))
    ctx.db.execute("DELETE FROM kpi_snapshots WHERE ts < now() - interval '90 days'")
