from datetime import date

import pytest
from pydantic import ValidationError

from app.logic import can_edit_task, is_overdue, progress
from app.schemas import ProjectIn, TaskIn
from cloudtech_common.security import CurrentUser


def user(uid, *perms):
    return CurrentUser(id=uid, email="x@y.z", name="X", role="r", permissions=set(perms))


def test_manager_can_edit_everything():
    assert can_edit_task(user(1, "projects:write"), 99, {"title", "status"})


def test_assignee_can_only_change_status_of_own_task():
    emp = user(5, "tasks:update")
    assert can_edit_task(emp, 5, {"status"})
    assert not can_edit_task(emp, 5, {"status", "title"})
    assert not can_edit_task(emp, 6, {"status"})


def test_no_permission_denied():
    assert not can_edit_task(user(5), 5, {"status"})


def test_progress_weights():
    assert progress([]) == 0
    assert progress(["done", "done"]) == 100
    assert progress(["todo", "done"]) == 50
    assert progress(["in_progress", "review"]) == 58


def test_overdue():
    today = date(2026, 12, 12)
    assert is_overdue(date(2026, 12, 1), "active", today)
    assert not is_overdue(date(2026, 12, 1), "done", today)
    assert not is_overdue(None, "active", today)


def test_project_dates_validated_and_code_uppercased():
    p = ProjectIn(code="abc-1", name="Projet test")
    assert p.code == "ABC-1"
    with pytest.raises(ValidationError):
        ProjectIn(code="AB", name="Projet", start_date=date(2026, 5, 1), due_date=date(2026, 4, 1))


def test_task_title_and_priority_validated():
    with pytest.raises(ValidationError):
        TaskIn(title="ab")
    with pytest.raises(ValidationError):
        TaskIn(title="Titre valide", priority="urgent")
