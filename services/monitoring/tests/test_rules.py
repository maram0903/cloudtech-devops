from app.rules import evaluate, incident_severity

SERVICE = {"name": "API", "latency_threshold_ms": 500, "cpu_threshold": 85, "memory_threshold": 90}


def test_healthy_service_is_up():
    status, found = evaluate(SERVICE, True, 40, 50, 120)
    assert status == "up" and found == []


def test_unavailable_is_critical_down():
    status, found = evaluate(SERVICE, False, None, None, None)
    assert status == "down"
    assert [d.type for d in found] == ["SERVICE_DOWN"] and found[0].severity == "critical"


def test_threshold_breaches_degrade():
    status, found = evaluate(SERVICE, True, 90, 95, 900)
    assert status == "degraded"
    assert {d.type for d in found} == {"HIGH_LATENCY", "HIGH_CPU", "HIGH_MEMORY"}


def test_saturated_cpu_is_critical():
    _, found = evaluate(SERVICE, True, 99, 40, 100)
    assert found[0].type == "HIGH_CPU" and found[0].severity == "critical"


def test_incident_severity_mapping():
    assert incident_severity("critical", "database") == "critical"
    assert incident_severity("critical", "web") == "high"
    assert incident_severity("warning", "api") == "medium"
