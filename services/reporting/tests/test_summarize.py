from app.aggregator import summarize


def test_partial_results_are_flagged_and_do_not_crash():
    out = summarize({
        "auth": {"users_total": 6, "users_by_role": {"admin": 1}},
        "project": {"projects_by_status": {"active": 2, "planned": 1}, "projects_total": 3, "tasks_overdue": 1},
        "incident": None,
        "monitoring": {"services_by_status": {"up": 7, "down": 1}, "open_alerts_by_severity": {"critical": 1, "warning": 2},
                       "availability_24h": 99.2},
        "employee": None,
        "notification": None,
    })
    assert out["sources"]["incident"] == "unavailable"
    assert out["sources"]["project"] == "ok"
    k = out["kpis"]
    assert k["projects_active"] == 2 and k["services_down"] == 1 and k["alerts_open"] == 3
    assert k["incidents_open"] is None and k["employees_total"] is None


def test_open_incidents_sum_open_and_in_progress():
    out = summarize({"incident": {"incidents_by_status": {"open": 2, "in_progress": 3, "closed": 9}}})
    assert out["kpis"]["incidents_open"] == 5
