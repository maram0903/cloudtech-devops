"""Sondes réelles : le Monitoring Service interroge le /health de chaque microservice.

Pour chaque service sondé, on mesure :
  - disponibilité : la sonde reçoit HTTP 200 (503 = base ou Redis indisponible → service down) ;
  - latence : temps de réponse HTTP mesuré depuis le Monitoring Service.
Le résultat alimente la même chaîne que les mesures injectées : état du service, historique,
alertes (SERVICE_DOWN, HIGH_LATENCY) et création d'incident pour les alertes critiques.

Limite connue : le CPU et la mémoire ne sont pas mesurés ici (il faudrait l'API Docker ou
cAdvisor). Ils restent disponibles pour chaque service via son endpoint /metrics (Prometheus).
"""
import logging
import threading
import time

import httpx
from prometheus_client import Gauge

from cloudtech_common.app import ctx
from cloudtech_common.config import get_settings
from cloudtech_common.dapr import wait_for_sidecar

from . import engine

log = logging.getLogger("monitoring.probe")

PROBE_TIMEOUT_SECONDS = 2.0
# Au lancement de la plateforme, un service jamais vu disponible est probablement encore en train de démarrer :
# pendant ce délai, son échec n'ouvre ni alerte ni incident. Un service déjà vu disponible n'est pas concerné.
STARTUP_GRACE_SECONDS = 120.0
_started_at = time.monotonic()
_seen_available: set[str] = set()

# Les microservices de la plateforme (CDC §5.1) et la passerelle, sondés en permanence
PLATFORM_SERVICES = [
    ("Passerelle Nginx", "frontend_url"),
    ("Auth Service", "auth_service_url"),
    ("Administration Service", "admin_service_url"),
    ("Employee Service", "employee_service_url"),
    ("Project Service", "project_service_url"),
    ("Monitoring Service", "monitoring_service_url"),
    ("Incident Service", "incident_service_url"),
    ("Notification Service", "notification_service_url"),
    ("Reporting Service", "reporting_service_url"),
]

SERVICE_AVAILABLE = Gauge("cloudtech_service_available", "Disponibilité sondée (1 = OK, 0 = KO)", ["service"])
SERVICE_LATENCY = Gauge("cloudtech_service_latency_ms", "Latence de la dernière sonde (ms)", ["service"])


def platform_targets() -> list[tuple[str, str]]:
    s = get_settings()
    return [(name, getattr(s, attr).rstrip("/") + "/health") for name, attr in PLATFORM_SERVICES]


def seed_platform_services() -> None:
    """Enregistre les services de la plateforme comme cibles réelles (idempotent)."""
    with ctx.db.tx() as conn:
        for name, url in platform_targets():
            conn.execute(
                "INSERT INTO monitored_services(name, type, endpoint, environment, owner_team, "
                "latency_threshold_ms, probe_url) VALUES (%s, 'api', %s, 'production', 'Squad Plateforme', 300, %s) "
                "ON CONFLICT (name) DO UPDATE SET probe_url = EXCLUDED.probe_url",
                (name, url, url),
            )


def probe(url: str) -> tuple[bool, int]:
    """Interroge une URL. Retourne (disponible, latence en ms)."""
    start = time.perf_counter()
    try:
        response = httpx.get(url, timeout=PROBE_TIMEOUT_SECONDS)
        ok = response.status_code == 200
    except httpx.HTTPError:
        ok = False
    return ok, round((time.perf_counter() - start) * 1000)


def is_starting(name: str, ok: bool) -> bool:
    """Vrai si l'échec de la sonde s'explique par le démarrage de la plateforme."""
    if ok:
        _seen_available.add(name)
        return False
    return name not in _seen_available and time.monotonic() - _started_at < STARTUP_GRACE_SECONDS


def run_once() -> None:
    services = ctx.db.fetch_all("SELECT * FROM monitored_services WHERE is_active AND probe_url IS NOT NULL")
    for service in services:
        ok, latency = probe(service["probe_url"])
        if is_starting(service["name"], ok):
            continue
        engine.record(service, ok, None, None, latency if ok else None)
        SERVICE_AVAILABLE.labels(service["name"]).set(1 if ok else 0)
        if ok:
            SERVICE_LATENCY.labels(service["name"]).set(latency)
        log.debug("Sonde", extra={"ctx": {"service": service["name"], "ok": ok, "ms": latency}})


def start_prober(interval: int) -> None:
    def _loop() -> None:
        wait_for_sidecar()  # une panne détectée au démarrage doit pouvoir être publiée et escaladée
        while True:
            try:
                run_once()
                # Aussi ici : le simulateur, qui fait ce rattrapage, est désactivé en production
                engine.retry_pending_escalations()
            except Exception:  # noqa: BLE001
                log.exception("Erreur de la sonde")
            time.sleep(interval)

    threading.Thread(target=_loop, name="prober", daemon=True).start()
    log.info("Sondes réelles démarrées", extra={"ctx": {"interval_s": interval}})
