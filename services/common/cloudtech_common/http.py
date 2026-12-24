"""Client HTTP interservices : délai d'attente, tentatives et erreurs maîtrisées.

Avec Dapr, l'appel passe par l'API d'invocation du sidecar. Les délais par tentative et les
reprises sont alors ceux de la politique Resiliency (infra/dapr/resources/resiliency.yaml) :
le client n'applique qu'un délai global et ne réessaie que si le sidecar lui-même est injoignable.
"""
import logging
import time
from typing import Any, Optional

import httpx

from .config import get_settings
from .dapr import app_id, sidecar_headers
from .errors import ApiError, DependencyUnavailable
from .tracing import current_correlation_id

log = logging.getLogger("http")


class ServiceClient:
    def __init__(self, name: str, base_url: str, timeout: Optional[float] = None, retries: Optional[int] = None,
                 via_dapr: bool = False):
        s = get_settings()
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout if timeout is not None else s.http_timeout_seconds
        self.retries = retries if retries is not None else s.http_retries
        self.headers = {"X-Internal-Token": s.internal_api_key, "X-Caller": s.service_name}
        self.via_dapr = via_dapr
        if via_dapr:
            self.headers |= sidecar_headers()
            self.timeout = self.timeout * (self.retries + 1) + 1  # budget global, reprises Dapr comprises

    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        url = f"{self.base_url}{path}"
        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                with httpx.Client(timeout=self.timeout, headers=self.headers) as client:
                    resp = client.request(method, url, headers={"X-Request-ID": current_correlation_id()}, **kwargs)
                if resp.status_code >= 500:
                    raise httpx.HTTPStatusError("server error", request=resp.request, response=resp)
                if resp.status_code >= 400:
                    # Erreur fonctionnelle : on la propage telle quelle, sans retry
                    try:
                        body = resp.json()
                        err = body.get("error", {})
                    except Exception:  # noqa: BLE001
                        body, err = {}, {}
                    if self.via_dapr and isinstance(body, dict) and "errorCode" in body:
                        # Refus du sidecar (jeton, politique d'accès…), pas du service appelé : un 401 ne doit
                        # pas remonter jusqu'à l'utilisateur, dont la session serait fermée à tort.
                        log.error("Appel refusé par le sidecar Dapr",
                                  extra={"ctx": {"target": self.name, "status": resp.status_code,
                                                 "errorCode": body["errorCode"]}})
                        raise DependencyUnavailable(self.name, {"reason": body["errorCode"]})
                    raise ApiError(resp.status_code, err.get("code", "UPSTREAM_ERROR"),
                                   err.get("message", f"Erreur {self.name}"), err.get("details"))
                return resp.json() if resp.content else None
            except ApiError:
                raise
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_exc = exc
                log.warning("Appel interservice échoué",
                            extra={"ctx": {"target": self.name, "path": path, "attempt": attempt + 1,
                                           "error": type(exc).__name__}})
                if self.via_dapr and not isinstance(exc, httpx.ConnectError):
                    break  # les reprises ont déjà été faites par le sidecar
                if attempt < self.retries:
                    time.sleep(0.3 * (2 ** attempt))
        raise DependencyUnavailable(self.name, {"reason": type(last_exc).__name__ if last_exc else "unknown"})

    def get(self, path: str, **kw: Any) -> Any:
        return self.request("GET", path, **kw)

    def post(self, path: str, **kw: Any) -> Any:
        return self.request("POST", path, **kw)


def client_for(name: str, timeout: Optional[float] = None, retries: Optional[int] = None) -> ServiceClient:
    s = get_settings()
    if s.dapr_enabled:
        url = f"{s.dapr_http_endpoint.rstrip('/')}/v1.0/invoke/{app_id(name)}/method"
        return ServiceClient(name, url, timeout=timeout, retries=retries, via_dapr=True)
    url = getattr(s, f"{name}_service_url")
    return ServiceClient(name, url, timeout=timeout, retries=retries)
