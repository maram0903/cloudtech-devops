"""Événements asynchrones via Redis Pub/Sub.

Canal unique `cloudtech.events`. Enveloppe normalisée (CDC §7.3) :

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

import redis

from .config import get_settings
from .tracing import current_correlation_id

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
