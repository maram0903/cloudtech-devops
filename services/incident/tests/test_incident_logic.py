from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.logic import can_transition, due_dates, sla_state
from app.schemas import IncidentIn

T0 = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("src,dst,ok", [
    ("open", "in_progress", True), ("open", "resolved", True), ("open", "closed", False),
    ("in_progress", "resolved", True), ("resolved", "closed", True), ("resolved", "in_progress", True),
    ("closed", "open", False), ("closed", "in_progress", False),
])
def test_transitions(src, dst, ok):
    assert can_transition(src, dst) is ok


def _inc(**kw):
    resp, res = due_dates(T0, 15, 240)
    base = {"created_at": T0, "response_due_at": resp, "resolution_due_at": res,
            "acknowledged_at": None, "resolved_at": None, "closed_at": None}
    base.update(kw)
    return base


def test_sla_ok_at_risk_breached():
    assert sla_state(_inc(), T0 + timedelta(minutes=30))["state"] == "ok"
    assert sla_state(_inc(), T0 + timedelta(minutes=200))["state"] == "at_risk"
    assert sla_state(_inc(), T0 + timedelta(minutes=300))["state"] == "breached"


def test_sla_met_or_breached_once_resolved():
    assert sla_state(_inc(resolved_at=T0 + timedelta(hours=1)))["state"] == "met"
    assert sla_state(_inc(resolved_at=T0 + timedelta(hours=5)))["state"] == "breached"


def test_response_sla():
    s = sla_state(_inc(acknowledged_at=T0 + timedelta(minutes=10)), T0 + timedelta(minutes=60))
    assert s["response_breached"] is False
    assert sla_state(_inc(), T0 + timedelta(minutes=60))["response_breached"] is True


def test_incident_input_validation():
    with pytest.raises(ValidationError):
        IncidentIn(title="abc")
    with pytest.raises(ValidationError):
        IncidentIn(title="Titre correct", severity="urgent")
