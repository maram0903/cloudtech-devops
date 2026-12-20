"""Moteur de supervision : enregistrement des mesures, alertes, escalade vers l'Incident Service."""
import logging
import random
import threading
import time
from typing import Optional

from cloudtech_common.app import ctx
from cloudtech_common.errors import ApiError
from cloudtech_common.http import client_for

from .rules import ALL_TYPES, evaluate, incident_severity

log = logging.getLogger("monitoring.engine")


def record(service: dict, available: bool, cpu: Optional[float], memory: Optional[float],
           latency: Optional[int]) -> list[dict]:
    """Enregistre une mesure, met à jour l'état et ouvre/résout les alertes. Retourne les nouvelles alertes."""
    status, detections = evaluate(service, available, cpu, memory, latency)
    new_alerts: list[dict] = []
    with ctx.db.tx() as conn:
        conn.execute("INSERT INTO metrics(service_id, cpu_percent, memory_percent, latency_ms, available) "
                     "VALUES (%s,%s,%s,%s,%s)", (service["id"], cpu, memory, latency, available))
        conn.execute("UPDATE monitored_services SET status=%s, last_check_at=now() WHERE id=%s", (status, service["id"]))
        detected = {d.type for d in detections}
        # Résolution automatique des alertes dont la condition a disparu
        for t in ALL_TYPES:
            if t not in detected:
                conn.execute("UPDATE alerts SET status='resolved', resolved_at=now() "
                             "WHERE service_id=%s AND type=%s AND status <> 'resolved'", (service["id"], t))
        for d in detections:
            row = conn.execute(
                "INSERT INTO alerts(service_id, type, severity, message, value) VALUES (%s,%s,%s,%s,%s) "
                "ON CONFLICT (service_id, type) WHERE status <> 'resolved' DO NOTHING RETURNING *",
                (service["id"], d.type, d.severity, d.message, d.value)).fetchone()
            if row:
                new_alerts.append(row)
    for alert in new_alerts:
        _dispatch(alert, service)
    return new_alerts


def _dispatch(alert: dict, service: dict) -> None:
    """Alerte critique → incident (REST synchrone) ; toute alerte → événement pour les techniciens."""
    if alert["severity"] == "critical":
        payload = {
            "alert_id": alert["id"], "service_name": service["name"], "service_type": service["type"],
            "title": f"[{service['name']}] {alert['type'].replace('_', ' ').title()}",
            "description": alert["message"],
            "severity": incident_severity(alert["severity"], service["type"]),
        }
        try:
            inc = client_for("incident").post("/internal/incidents/from-alert", json=payload)
            ctx.db.execute("UPDATE alerts SET incident_id=%s, incident_ref=%s WHERE id=%s",
                           (inc["id"], inc["reference"], alert["id"]))
            alert["incident_id"], alert["incident_ref"] = inc["id"], inc["reference"]
            log.info("Incident créé depuis une alerte", extra={"ctx": {"alert_id": alert["id"], "incident": inc["reference"]}})
        except ApiError as exc:
            # Incident Service indisponible : l'alerte reste ouverte, un rattrapage périodique réessaiera.
            log.warning("Création d'incident impossible, rattrapage ultérieur",
                        extra={"ctx": {"alert_id": alert["id"], "error": exc.code}})
    ctx.bus.publish("alert.created", {
        "alert_id": alert["id"], "service_name": service["name"], "severity": alert["severity"],
        "type": alert["type"], "message": alert["message"], "incident_ref": alert.get("incident_ref"),
    })


def retry_pending_escalations() -> None:
    rows = ctx.db.fetch_all(
        "SELECT a.*, s.name, s.type AS service_type FROM alerts a JOIN monitored_services s ON s.id = a.service_id "
        "WHERE a.severity='critical' AND a.status <> 'resolved' AND a.incident_id IS NULL "
        "AND a.created_at > now() - interval '1 day'")
    for r in rows:
        try:
            inc = client_for("incident", retries=0).post("/internal/incidents/from-alert", json={
                "alert_id": r["id"], "service_name": r["name"], "service_type": r["service_type"],
                "title": f"[{r['name']}] {r['type'].replace('_', ' ').title()}", "description": r["message"],
                "severity": incident_severity("critical", r["service_type"])})
            ctx.db.execute("UPDATE alerts SET incident_id=%s, incident_ref=%s WHERE id=%s",
                           (inc["id"], inc["reference"], r["id"]))
        except ApiError:
            return


# ---------------------------------------------------------------- Simulateur
def _normal_sample(service: dict) -> tuple[bool, float, float, int]:
    base_lat = {"database": 25, "cache": 4, "network": 12, "api": 140, "web": 220, "storage": 60, "queue": 15}
    lat = max(1, int(random.gauss(base_lat.get(service["type"], 100), base_lat.get(service["type"], 100) * 0.25)))
    cpu = min(80.0, max(3.0, random.gauss(38, 12)))
    mem = min(85.0, max(10.0, random.gauss(55, 10)))
    return True, round(cpu, 1), round(mem, 1), lat


def simulator_loop(interval: int) -> None:
    """Génère des mesures normales pour alimenter les graphiques (données simulées, cf. CDC §9)."""
    while True:
        time.sleep(interval)
        try:
            enabled = True
            try:
                setting = client_for("admin", timeout=1.5, retries=0).get("/internal/settings/monitoring.simulator_enabled")
                enabled = bool(setting.get("value", True))
            except ApiError:
                pass
            if enabled:
                services = ctx.db.fetch_all("SELECT * FROM monitored_services WHERE is_active AND probe_url IS NULL")
                for s in services:
                    # Un service mis en panne manuellement reste en panne jusqu'au scénario « recover »
                    if s["status"] in ("down", "degraded") and _is_pinned(s["id"]):
                        continue
                    record(s, *_normal_sample(s))
            ctx.db.execute("DELETE FROM metrics WHERE ts < now() - interval '30 days'")
            retry_pending_escalations()
        except Exception:  # noqa: BLE001
            log.exception("Erreur du simulateur")


def _is_pinned(service_id: int) -> bool:
    try:
        return bool(ctx.redis.exists(f"monitoring:pinned:{service_id}"))
    except Exception:  # noqa: BLE001
        return False


def pin(service_id: int, on: bool) -> None:
    try:
        if on:
            ctx.redis.setex(f"monitoring:pinned:{service_id}", 3600, "1")
        else:
            ctx.redis.delete(f"monitoring:pinned:{service_id}")
    except Exception:  # noqa: BLE001
        pass


def start_simulator(interval: int) -> None:
    threading.Thread(target=simulator_loop, args=(interval,), name="simulator", daemon=True).start()


def backfill_history(hours: int = 24, step_minutes: int = 15) -> None:
    """Historique fictif initial pour que les graphiques ne soient pas vides au premier lancement."""
    services = ctx.db.fetch_all("SELECT * FROM monitored_services WHERE probe_url IS NULL")
    with ctx.db.tx() as conn:
        for s in services:
            for k in range(hours * 60 // step_minutes, 0, -1):
                ok, cpu, mem, lat = _normal_sample(s)
                if s["name"] == "Messagerie Exchange" and k in (40, 41):
                    ok = False
                conn.execute("INSERT INTO metrics(service_id, ts, cpu_percent, memory_percent, latency_ms, available) "
                             "VALUES (%s, now() - make_interval(mins => %s), %s,%s,%s,%s)",
                             (s["id"], k * step_minutes, cpu, mem, lat if ok else None, ok))
