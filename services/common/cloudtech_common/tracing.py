"""Identifiant de corrélation propagé à travers une requête et ses appels interservices.

Le middleware HTTP le fixe à partir de l'en-tête X-Request-ID (ou en crée un).
Il est repris dans les événements publiés (correlationId) et dans les appels REST sortants.
"""
import uuid
from contextvars import ContextVar

correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


def current_correlation_id() -> str:
    return correlation_id.get() or uuid.uuid4().hex[:16]
