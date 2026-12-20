from typing import Optional

from fastapi import APIRouter, Depends, Query
from psycopg.errors import UniqueViolation

from cloudtech_common.app import ctx
from cloudtech_common.errors import Conflict, NotFound
from cloudtech_common.pagination import PageParams, paginate, where
from cloudtech_common.security import CurrentUser, require, require_internal

from . import engine
from .schemas import AlertUpdate, MetricIn, ServiceIn, ServiceUpdate, SimulateIn

router = APIRouter()

SERVICE_SELECT = """
SELECT s.*,
  (SELECT row_to_json(m) FROM (SELECT cpu_percent, memory_percent, latency_ms, available, ts
     FROM metrics WHERE service_id = s.id ORDER BY ts DESC LIMIT 1) m) AS last_metric,
  (SELECT round(100.0 * avg(CASE WHEN available THEN 1 ELSE 0 END), 2) FROM metrics
     WHERE service_id = s.id AND ts > now() - interval '24 hours') AS availability_24h,
  (SELECT count(*) FROM alerts a WHERE a.service_id = s.id AND a.status <> 'resolved') AS open_alerts
FROM monitored_services s
"""


def _service(sid: int) -> dict:
    row = ctx.db.fetch_one(SERVICE_SELECT + " WHERE s.id = %s", (sid,))
    if not row:
        raise NotFound("Service supervisé", sid)
    return row


# ---------------------------------------------------------------- Services supervisés
@router.get("/services", tags=["services"], summary="Inventaire des services supervisés")
def list_services(
    status: Optional[str] = None, type: Optional[str] = None, search: Optional[str] = Query(None, max_length=80),
    _: CurrentUser = Depends(require("monitoring:read")),
):
    clauses, params = ["s.is_active"], []
    if status:
        clauses.append("s.status = %s"); params.append(status)
    if type:
        clauses.append("s.type = %s"); params.append(type)
    if search:
        clauses.append("lower(s.name) LIKE %s"); params.append(f"%{search.lower()}%")
    return ctx.db.fetch_all(SERVICE_SELECT + where(clauses) +
                            " ORDER BY CASE s.status WHEN 'down' THEN 0 WHEN 'degraded' THEN 1 ELSE 2 END, s.name", params)


@router.post("/services", status_code=201, tags=["services"], summary="Ajouter un service supervisé")
def create_service(body: ServiceIn, actor: CurrentUser = Depends(require("monitoring:write"))):
    try:
        row = ctx.db.fetch_one(
            "INSERT INTO monitored_services(name, type, endpoint, environment, owner_team, cpu_threshold, "
            "memory_threshold, latency_threshold_ms) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (body.name.strip(), body.type, body.endpoint, body.environment, body.owner_team, body.cpu_threshold,
             body.memory_threshold, body.latency_threshold_ms))
    except UniqueViolation:
        raise Conflict("Un service supervisé porte déjà ce nom")
    ctx.bus.audit(actor, "create", "monitored_service", row["id"], {"name": body.name})
    return _service(row["id"])


@router.get("/services/{sid}", tags=["services"], summary="Consulter un service supervisé")
def get_service(sid: int, _: CurrentUser = Depends(require("monitoring:read"))):
    return _service(sid)


@router.patch("/services/{sid}", tags=["services"], summary="Modifier les seuils d'un service")
def update_service(sid: int, body: ServiceUpdate, actor: CurrentUser = Depends(require("monitoring:write"))):
    _service(sid)
    data = body.model_dump(exclude_unset=True)
    if data:
        sets = ", ".join(f"{k} = %s" for k in data)
        ctx.db.execute(f"UPDATE monitored_services SET {sets} WHERE id = %s", list(data.values()) + [sid])
        ctx.bus.audit(actor, "update", "monitored_service", sid, data)
    return _service(sid)


@router.get("/services/{sid}/metrics", tags=["mesures"], summary="Historique des mesures d'un service")
def service_metrics(sid: int, hours: int = Query(6, ge=1, le=168),
                    _: CurrentUser = Depends(require("monitoring:read"))):
    _service(sid)
    return ctx.db.fetch_all(
        "SELECT ts, cpu_percent, memory_percent, latency_ms, available FROM metrics "
        "WHERE service_id = %s AND ts > now() - make_interval(hours => %s) ORDER BY ts", (sid, hours))


@router.post("/services/{sid}/metrics", status_code=201, tags=["mesures"],
             summary="Injecter une mesure (déclenche l'évaluation des règles d'alerte)")
def push_metric(sid: int, body: MetricIn, _: CurrentUser = Depends(require("monitoring:write"))):
    service = _service(sid)
    alerts = engine.record(service, body.available, body.cpu_percent, body.memory_percent, body.latency_ms)
    return {"service": _service(sid), "new_alerts": alerts}


@router.post("/services/{sid}/simulate", tags=["mesures"],
             summary="Simuler un scénario (panne, latence, CPU, rétablissement) — démonstration A4")
def simulate(sid: int, body: SimulateIn, actor: CurrentUser = Depends(require("monitoring:write"))):
    service = _service(sid)
    scenarios = {
        "outage": (False, None, None, None),
        "latency": (True, 45.0, 60.0, service["latency_threshold_ms"] * 3),
        "cpu": (True, 99.0, 70.0, 300),
        "recover": (True, 30.0, 50.0, max(5, service["latency_threshold_ms"] // 8)),
    }
    engine.pin(sid, body.scenario != "recover")
    alerts = engine.record(service, *scenarios[body.scenario])
    ctx.bus.audit(actor, "simulate", "monitored_service", sid, {"scenario": body.scenario})
    return {"service": _service(sid), "new_alerts": alerts}


# ---------------------------------------------------------------- Alertes
@router.get("/alerts", tags=["alertes"], summary="Lister les alertes (paginé)")
def list_alerts(
    p: PageParams = Depends(), status: Optional[str] = None, severity: Optional[str] = None,
    service_id: Optional[int] = None, active_only: bool = False,
    _: CurrentUser = Depends(require("monitoring:read")),
):
    clauses, params = [], []
    if active_only:
        clauses.append("a.status <> 'resolved'")
    for col, val in (("a.status", status), ("a.severity", severity), ("a.service_id", service_id)):
        if val is not None:
            clauses.append(f"{col} = %s"); params.append(val)
    w = where(clauses)
    total = ctx.db.fetch_one("SELECT count(*) AS n FROM alerts a" + w, params)["n"]
    rows = ctx.db.fetch_all(
        "SELECT a.*, s.name AS service_name, s.type AS service_type FROM alerts a "
        "JOIN monitored_services s ON s.id = a.service_id" + w +
        " ORDER BY (a.status = 'resolved'), a.created_at DESC LIMIT %s OFFSET %s", params + [p.size, p.offset])
    return paginate(rows, total, p)


@router.patch("/alerts/{aid}", tags=["alertes"], summary="Acquitter ou résoudre une alerte")
def update_alert(aid: int, body: AlertUpdate, actor: CurrentUser = Depends(require("monitoring:write"))):
    col = "acknowledged_at" if body.status == "acknowledged" else "resolved_at"
    row = ctx.db.fetch_one(f"UPDATE alerts SET status=%s, {col}=now() WHERE id=%s RETURNING *", (body.status, aid))
    if not row:
        raise NotFound("Alerte", aid)
    if body.status == "resolved":
        engine.pin(row["service_id"], False)
    ctx.bus.audit(actor, body.status, "alert", aid)
    return row


# ---------------------------------------------------------------- Interne
@router.get("/internal/stats", tags=["interne"], dependencies=[Depends(require_internal)])
def internal_stats():
    by_status = ctx.db.fetch_all("SELECT status, count(*) AS n FROM monitored_services WHERE is_active GROUP BY status")
    alerts = ctx.db.fetch_all("SELECT severity, count(*) AS n FROM alerts WHERE status <> 'resolved' GROUP BY severity")
    avail = ctx.db.fetch_all(
        "SELECT s.name, round(100.0 * avg(CASE WHEN m.available THEN 1 ELSE 0 END), 2) AS availability, "
        "round(avg(m.latency_ms)) AS avg_latency_ms FROM monitored_services s "
        "JOIN metrics m ON m.service_id = s.id AND m.ts > now() - interval '24 hours' "
        "WHERE s.is_active GROUP BY s.name ORDER BY availability, s.name")
    overall = ctx.db.fetch_one(
        "SELECT round(100.0 * avg(CASE WHEN available THEN 1 ELSE 0 END), 3) AS a FROM metrics "
        "WHERE ts > now() - interval '24 hours'")["a"]
    return {
        "services_total": sum(r["n"] for r in by_status),
        "services_by_status": {r["status"]: r["n"] for r in by_status},
        "open_alerts_by_severity": {r["severity"]: r["n"] for r in alerts},
        "availability_24h": float(overall) if overall is not None else None,
        "availability_by_service": [{"name": r["name"], "availability": float(r["availability"]),
                                     "avg_latency_ms": int(r["avg_latency_ms"] or 0)} for r in avail],
    }
