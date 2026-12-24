"""Événements asynchrones : Dapr Pub/Sub, ou Redis Pub/Sub en développement sans Dapr.

Avec Dapr (DAPR_ENABLED=true), chaque type a son topic `cloudtech.<type>` ; la livraison est garantie
« au moins une fois » : un gestionnaire en erreur est relancé, puis l'événement part dans le topic
`cloudtech.deadletter`. Sans Dapr, un canal unique `cloudtech.events` est utilisé, sans garantie.

Enveloppe normalisée (CDC §7.3), identique dans les deux modes :

  {
    "eventId": "uuid unique (permet aux consommateurs d'ignorer les doublons)",
    "type": "incident.created",
    "version": 1,                    // version du schéma de l'événement
    "source": "incident",            // service producteur
    "timestamp": "2026-12-17T08:00:00+00:00",
    "ts": "...",                     // alias de timestamp (compatibilité)
    "correlationId": "id de la requête d'origine (X-Request-ID)",
    "payload": {...}                 // jamais de mot de passe, jeton ou secret
  }

Types publiés (voir docs/EVENTS.md) : audit, alert.created, incident.created,
incident.assigned, incident.status_changed, task.assigned.
"""
import json
import logging
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Optional

import httpx
import redis
from fastapi import APIRouter, Body, Depends, Request
from fastapi.responses import JSONResponse

from .config import get_settings
from .dapr import require_sidecar, sidecar
from .tracing import correlation_id, current_correlation_id

log = logging.getLogger("events")

SCHEMA_VERSION = 1
# Clés qui ne doivent jamais apparaître dans un événement (masquées récursivement)
SECRET_KEYS = frozenset({
    "password", "new_password", "password_hash", "token", "refresh_token", "access_token",
    "jwt", "secret", "authorization", "api_key", "internal_api_key", "x-internal-token",
})


def strip_secrets(value: Any) -> Any:
    """Remplace récursivement les valeurs sensibles par « [masqué] »."""
    if isinstance(value, dict):
        return {k: ("[masqué]" if str(k).lower() in SECRET_KEYS else strip_secrets(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [strip_secrets(v) for v in value]
    return value


def build_envelope(event_type: str, source: str, payload: dict[str, Any],
                   correlation_id: Optional[str] = None, event_id: Optional[str] = None,
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """Construit l'enveloppe normalisée (fonction pure, testable sans Redis)."""
    ts = (now or datetime.now(timezone.utc)).isoformat()
    return {
        "eventId": event_id or str(uuid.uuid4()),
        "type": event_type,
        "version": SCHEMA_VERSION,
        "source": source,
        "timestamp": ts,
        "ts": ts,
        "correlationId": correlation_id or current_correlation_id(),
        "payload": strip_secrets(payload),
    }


def claim_event(conn: Any, event: dict) -> bool:
    """Idempotence (CDC §7.3) : enregistre l'eventId dans la transaction courante.

    Retourne True si l'événement n'a pas encore été traité (à traiter maintenant),
    False s'il s'agit d'un doublon. À appeler dans la MÊME transaction que l'écriture
    métier : si l'écriture échoue, l'événement n'est pas marqué comme traité.
    Un événement sans eventId (ancien format) est traité sans contrôle.
    """
    event_id = event.get("eventId")
    if not event_id:
        return True
    row = conn.execute(
        "INSERT INTO processed_events(event_id, event_type) VALUES (%s, %s) "
        "ON CONFLICT (event_id) DO NOTHING RETURNING event_id",
        (event_id, event.get("type")),
    ).fetchone()
    return row is not None


def connect_redis() -> Optional[redis.Redis]:
    s = get_settings()
    try:
        r = redis.Redis.from_url(s.redis_url, decode_responses=True, socket_timeout=3, socket_connect_timeout=3)
        r.ping()
        return r
    except Exception as exc:  # noqa: BLE001
        log.warning("Redis indisponible au démarrage", extra={"ctx": {"error": str(exc)[:120]}})
        return redis.Redis.from_url(s.redis_url, decode_responses=True, socket_timeout=3, socket_connect_timeout=3)


class EventBus:
    def __init__(self, r: redis.Redis):
        self.redis = r
        self.settings = get_settings()

    def publish(self, event_type: str, payload: dict[str, Any]) -> bool:
        msg = build_envelope(event_type, self.settings.service_name, payload)
        try:
            self.redis.publish(self.settings.events_channel, json.dumps(msg, default=str))
            return True
        except Exception as exc:  # noqa: BLE001
            log.warning("Publication d'événement impossible",
                        extra={"ctx": {"type": event_type, "eventId": msg["eventId"], "error": str(exc)[:120]}})
            return False

    def audit(self, actor: Any, action: str, entity: str, entity_id: Any = None, details: Optional[dict] = None) -> None:
        self.publish("audit", {
            "actor_id": getattr(actor, "id", None),
            "actor_email": getattr(actor, "email", None) or "system",
            "action": action, "entity": entity,
            "entity_id": str(entity_id) if entity_id is not None else None,
            "details": details or {},
        })

    def subscribe(self, types: Iterable[str], handler: Callable[[dict], None]) -> threading.Thread:
        """Lance un thread d'écoute avec reconnexion automatique."""
        wanted = set(types)

        def _loop() -> None:
            while True:
                try:
                    pubsub = self.redis.pubsub(ignore_subscribe_messages=True)
                    pubsub.subscribe(self.settings.events_channel)
                    log.info("Abonné aux événements", extra={"ctx": {"types": sorted(wanted)}})
                    while True:
                        msg = pubsub.get_message(timeout=1.0)
                        if not msg:
                            continue
                        try:
                            event = json.loads(msg["data"])
                        except (ValueError, TypeError):
                            continue
                        if event.get("type") in wanted:
                            try:
                                handler(event)
                            except Exception:  # noqa: BLE001
                                log.exception("Erreur dans le gestionnaire d'événement")
                except Exception as exc:  # noqa: BLE001
                    log.warning("Abonnement Redis interrompu, reconnexion",
                                extra={"ctx": {"error": str(exc)[:120]}})
                    time.sleep(3)

        t = threading.Thread(target=_loop, name="event-subscriber", daemon=True)
        t.start()
        return t


# ------------------------------------------------------------------ Dapr
TOPIC_PREFIX = "cloudtech."
DEAD_LETTER_TOPIC = TOPIC_PREFIX + "deadletter"
EVENTS_ROUTE = "/dapr/events"
PUBLISH_ATTEMPTS = 3


class DaprEventBus(EventBus):
    """Même interface que EventBus, mais publication et réception passent par le sidecar."""

    def __init__(self, r: redis.Redis):
        super().__init__(r)
        self.handlers: dict[str, Callable[[dict], None]] = {}

    def publish(self, event_type: str, payload: dict[str, Any]) -> bool:
        msg = build_envelope(event_type, self.settings.service_name, payload)
        path = f"/v1.0/publish/{self.settings.dapr_pubsub_name}/{TOPIC_PREFIX}{event_type}"
        body = json.dumps(msg, default=str)
        error = ""
        for attempt in range(PUBLISH_ATTEMPTS):
            try:
                # Une reprise peut créer un doublon : les consommateurs l'écartent grâce à eventId
                sidecar().post(path, content=body, headers={"Content-Type": "application/json"}).raise_for_status()
                return True
            except httpx.HTTPError as exc:
                error = str(exc)[:120]
                if attempt < PUBLISH_ATTEMPTS - 1:
                    time.sleep(0.2 * (attempt + 1))
        log.warning("Publication d'événement impossible",
                    extra={"ctx": {"type": event_type, "eventId": msg["eventId"], "error": error}})
        return False

    def subscribe(self, types: Iterable[str], handler: Callable[[dict], None]) -> None:
        """Déclare les abonnements : le sidecar les lit sur GET /dapr/subscribe au démarrage."""
        for t in types:
            self.handlers[t] = handler
        log.info("Abonnements Dapr déclarés", extra={"ctx": {"types": sorted(self.handlers)}})

    def subscriptions(self) -> list[dict]:
        return [{"pubsubname": self.settings.dapr_pubsub_name, "topic": TOPIC_PREFIX + t,
                 "route": EVENTS_ROUTE, "deadLetterTopic": DEAD_LETTER_TOPIC} for t in sorted(self.handlers)]


dapr_router = APIRouter(include_in_schema=False, dependencies=[Depends(require_sidecar)])


@dapr_router.get("/dapr/subscribe")
def dapr_subscriptions(request: Request) -> list[dict]:
    return request.app.state.bus.subscriptions()


@dapr_router.post(EVENTS_ROUTE)
def dapr_event(request: Request, cloud_event: Any = Body(default=None)):
    """Réception d'un CloudEvent : `data` contient l'enveloppe CloudTech.

    200 SUCCESS → acquitté ; 500 → relancé par Dapr ; DROP → message inexploitable, jamais relancé.
    """
    event = cloud_event.get("data") if isinstance(cloud_event, dict) else None
    handler = request.app.state.bus.handlers.get(event.get("type")) if isinstance(event, dict) else None
    if handler is None:
        log.warning("Événement Dapr inexploitable, écarté")
        return {"status": "DROP"}
    token = correlation_id.set(event.get("correlationId") or current_correlation_id())
    try:
        handler(event)
    except Exception:  # noqa: BLE001
        log.exception("Erreur dans le gestionnaire d'événement, nouvelle tentative par Dapr",
                      extra={"ctx": {"type": event.get("type"), "eventId": event.get("eventId")}})
        return JSONResponse(status_code=500, content={"status": "RETRY"})
    finally:
        correlation_id.reset(token)
    return {"status": "SUCCESS"}


def create_bus(r: redis.Redis) -> EventBus:
    return DaprEventBus(r) if get_settings().dapr_enabled else EventBus(r)
