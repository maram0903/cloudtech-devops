"""Règles métier pures (testables sans base)."""
from datetime import date
from typing import Optional

from cloudtech_common.security import CurrentUser

ASSIGNEE_EDITABLE_FIELDS = {"status"}


def can_edit_task(user: CurrentUser, task_assignee_user_id: Optional[int], fields: set[str]) -> bool:
    """Un gestionnaire de projet modifie tout ; un assigné ne peut changer que l'état de SA tâche."""
    if user.has("projects:write"):
        return True
    if user.has("tasks:update") and task_assignee_user_id == user.id:
        return fields <= ASSIGNEE_EDITABLE_FIELDS
    return False


def progress(task_statuses: list[str]) -> int:
    """Avancement d'un projet en % (done = 100 %, review = 75 %, in_progress = 40 %)."""
    if not task_statuses:
        return 0
    weights = {"todo": 0, "in_progress": 40, "review": 75, "done": 100}
    return round(sum(weights.get(s, 0) for s in task_statuses) / len(task_statuses))


def is_overdue(due: Optional[date], status: str, today: Optional[date] = None) -> bool:
    today = today or date.today()
    return bool(due and due < today and status not in ("done", "completed", "cancelled"))
