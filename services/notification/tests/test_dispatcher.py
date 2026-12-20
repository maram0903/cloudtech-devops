from app.dispatcher import build


def test_incident_created_targets_technicians_and_excludes_author():
    spec = build({"type": "incident.created", "payload": {"incident_id": 4, "reference": "INC-1004",
                                                          "title": "Panne", "severity": "critical",
                                                          "exclude_user_id": 3}})
    assert spec["audience"] == {"roles": ["technician"], "exclude": 3}
    assert spec["level"] == "critical" and spec["link"] == "/incidents/4"


def test_assignment_targets_single_user():
    spec = build({"type": "incident.assigned", "payload": {"user_id": 7, "reference": "INC-1", "title": "x",
                                                           "assigned_by": "Karim", "incident_id": 1}})
    assert spec["audience"] == {"user_ids": [7]}


def test_task_assigned():
    spec = build({"type": "task.assigned", "payload": {"user_id": 5, "title": "Tâche", "project_id": 2,
                                                       "assigned_by": "Karim"}})
    assert spec["category"] == "task" and spec["link"] == "/projets/2"


def test_resolved_status_is_success():
    spec = build({"type": "incident.status_changed", "payload": {"status": "resolved", "notify_user_ids": [5],
                                                                 "reference": "INC-1", "incident_id": 1}})
    assert spec["level"] == "success" and spec["audience"]["user_ids"] == [5]


def test_unknown_event_ignored():
    assert build({"type": "audit", "payload": {}}) is None
