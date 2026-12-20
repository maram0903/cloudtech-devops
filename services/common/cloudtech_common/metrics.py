"""Métriques au format Prometheus, exposées sur GET /metrics de chaque service.

Le endpoint /metrics n'est accessible que sur le réseau interne : la passerelle
Nginx le bloque (voir frontend/nginx/default.conf). Prometheus le scrute directement.
"""
import os

import psutil
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

HTTP_REQUESTS = Counter(
    "cloudtech_http_requests_total", "Requêtes HTTP traitées",
    ["service", "method", "route", "status"],
)
HTTP_DURATION = Histogram(
    "cloudtech_http_request_duration_seconds", "Durée des requêtes HTTP en secondes",
    ["service", "route"],
)
PROCESS_CPU = Gauge(
    "cloudtech_process_cpu_percent", "CPU utilisé par le processus (%, peut dépasser 100 sur plusieurs cœurs)",
    ["service"],
)
PROCESS_MEMORY = Gauge(
    "cloudtech_process_memory_mb", "Mémoire résidente du processus (Mo)",
    ["service"],
)

_PROCESS = psutil.Process()
_PROCESS.cpu_percent(None)  # premier appel : initialise la mesure, la valeur suivante est exploitable


def record_request(service: str, method: str, route: str, status: int, seconds: float) -> None:
    HTTP_REQUESTS.labels(service, method, route, str(status)).inc()
    HTTP_DURATION.labels(service, route).observe(seconds)


def _refresh_process_metrics() -> None:
    service = os.getenv("SERVICE_NAME", "unknown")
    PROCESS_CPU.labels(service).set(_PROCESS.cpu_percent(None))
    PROCESS_MEMORY.labels(service).set(_PROCESS.memory_info().rss / (1024 * 1024))


def render_metrics() -> tuple[bytes, str]:
    _refresh_process_metrics()
    return generate_latest(), CONTENT_TYPE_LATEST