"""Règles métier des incidents : cycle de vie et calcul du SLA (pures, testables)."""
from datetime import datetime, timedelta, timezone
from typing import Optional

TRANSITIONS: dict[str, set[str]] = {
    "open": {"in_progress", "resolved"},
    "in_progress": {"open", "resolved"},
    "resolved": {"in_progress", "closed"},
    "closed": set(),
}

STATUS_LABELS = {"open": "Ouvert", "in_progress": "En cours", "resolved": "Résolu", "closed": "Clôturé"}


def can_transition(current: str, target: str) -> bool:
    return target in TRANSITIONS.get(current, set())


def due_dates(created: datetime, response_minutes: int, resolution_minutes: int) -> tuple[datetime, datetime]:
    return created + timedelta(minutes=response_minutes), created + timedelta(minutes=resolution_minutes)


def sla_state(incident: dict, now: Optional[datetime] = None) -> dict:
    """État du SLA : ok / at_risk (< 25 % du délai restant) / breached ; respecté ou non une fois résolu."""
    now = now or datetime.now(timezone.utc)
    due: datetime = incident["resolution_due_at"]
    end: Optional[datetime] = incident.get("resolved_at") or incident.get("closed_at")
    response_breached = (incident.get("acknowledged_at") or now) > incident["response_due_at"]
    if end:
        return {"state": "met" if end <= due else "breached", "remaining_minutes": None,
                "response_breached": response_breached}
    total = (due - incident["created_at"]).total_seconds()
    remaining = (due - now).total_seconds()
    if remaining < 0:
        state = "breached"
    elif total > 0 and remaining / total < 0.25:
        state = "at_risk"
    else:
        state = "ok"
    return {"state": state, "remaining_minutes": int(remaining // 60), "response_breached": response_breached}
