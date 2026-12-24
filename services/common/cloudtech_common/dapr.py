"""Accès à l'API HTTP du sidecar Dapr (activé par DAPR_ENABLED=true).

Trois briques sont utilisées :
  - invocation de service : /v1.0/invoke/<app-id>/method/<chemin>   (voir http.py)
  - Pub/Sub               : /v1.0/publish/<composant>/<topic>       (voir events.py)
  - state store           : /v1.0/state/<composant>                 (voir state.py)

Deux jetons distincts protègent les échanges (en-tête `dapr-api-token`) :
  - DAPR_API_TOKEN : l'application s'authentifie auprès de son sidecar ;
  - APP_API_TOKEN  : le sidecar s'authentifie auprès de l'application (routes /dapr/*).
"""
import hmac
import logging
import time
from functools import lru_cache
from typing import Optional

import httpx
from fastapi import Header

from .config import get_settings
from .errors import Forbidden

log = logging.getLogger("dapr")

TOKEN_HEADER = "dapr-api-token"


def app_id(service: str) -> str:
    """Nom court (« incident ») → identifiant Dapr (« incident-service »)."""
    return f"{service}-service"


def sidecar_headers() -> dict[str, str]:
    token = get_settings().dapr_api_token
    return {TOKEN_HEADER: token} if token else {}


@lru_cache
def sidecar() -> httpx.Client:
    """Client HTTP partagé vers le sidecar (httpx.Client est utilisable depuis plusieurs threads)."""
    s = get_settings()
    return httpx.Client(base_url=s.dapr_http_endpoint.rstrip("/"), timeout=s.http_timeout_seconds,
                        headers=sidecar_headers())


def sidecar_ready(timeout: float = 0.5) -> bool:
    """Le sidecar et ses composants sont prêts (indépendamment de l'état de l'application)."""
    try:
        return sidecar().get("/v1.0/healthz/outbound", timeout=timeout).is_success
    except httpx.HTTPError:
        return False


def wait_for_sidecar(max_seconds: float = 60.0) -> bool:
    """À appeler par les tâches de fond qui publient ou invoquent dès le démarrage.

    Le sidecar démarre après l'application : sans cette attente, leurs premiers événements seraient perdus.
    """
    if not get_settings().dapr_enabled:
        return True
    deadline = time.monotonic() + max_seconds
    while not sidecar_ready():
        if time.monotonic() >= deadline:
            log.warning("Sidecar Dapr toujours indisponible", extra={"ctx": {"waited_s": max_seconds}})
            return False
        time.sleep(1)
    return True


def require_sidecar(dapr_api_token: Optional[str] = Header(default=None)) -> None:
    """Réserve les routes /dapr/* au sidecar. Sans APP_API_TOKEN configuré, tout est refusé."""
    expected = get_settings().app_api_token
    if not expected or not dapr_api_token or not hmac.compare_digest(dapr_api_token.encode(), expected.encode()):
        raise Forbidden("Route réservée au sidecar Dapr")
