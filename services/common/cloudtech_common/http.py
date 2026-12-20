"""Client HTTP interservices : délai d'attente, tentatives et erreurs maîtrisées."""
import logging
import time
from typing import Any, Optional

import httpx

from .config import get_settings
from .errors import ApiError, DependencyUnavailable
from .tracing import current_correlation_id

log = logging.getLogger("http")


class ServiceClient:
    def __init__(self, name: str, base_url: str, timeout: Optional[float] = None, retries: Optional[int] = None):
        s = get_settings()
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout if timeout is not None else s.http_timeout_seconds
        self.retries = retries if retries is not None else s.http_retries
        self.headers = {"X-Internal-Token": s.internal_api_key, "X-Caller": s.service_name}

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
                        err = resp.json().get("error", {})
                    except Exception:  # noqa: BLE001
                        err = {}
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
                if attempt < self.retries:
                    time.sleep(0.3 * (2 ** attempt))
        raise DependencyUnavailable(self.name, {"reason": type(last_exc).__name__ if last_exc else "unknown"})

    def get(self, path: str, **kw: Any) -> Any:
        return self.request("GET", path, **kw)

    def post(self, path: str, **kw: Any) -> Any:
        return self.request("POST", path, **kw)


def client_for(name: str, timeout: Optional[float] = None, retries: Optional[int] = None) -> ServiceClient:
    s = get_settings()
    url = getattr(s, f"{name}_service_url")
    return ServiceClient(name, url, timeout=timeout, retries=retries)
