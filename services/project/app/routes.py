from typing import Optional

from fastapi import APIRouter, Depends, Query
from psycopg.errors import UniqueViolation

from cloudtech_common.app import ctx
from cloudtech_common.errors import BadRequest, Conflict, Forbidden, NotFound
from cloudtech_common.http import client_for
from cloudtech_common.pagination import PageParams, paginate, where
from cloudtech_common.security import CurrentUser, get_current_user, require, require_any, require_internal

from .logic import can_edit_task, is_overdue, progress
from .schemas import MemberIn, ProjectIn, ProjectUpdate, TaskIn, TaskOut, TaskUpdate

router = APIRouter()

PROJECT_SELECT = """
SELECT p.*,
  (SELECT count(*) FROM tasks t WHERE t.project_id = p.id) AS task_count,
  (SELECT count(*) FROM tasks t WHERE t.project_id = p.id AND t.status = 'done') AS done_count,
  (SELECT count(*) FROM project_members m WHERE m.project_id = p.id) AS member_count,
  COALESCE((SELECT array_agg(t.status) FROM tasks t WHERE t.project_id = p.id), '{}') AS _statuses
FROM projects p
"""
TASK_SELECT = """
SELECT t.*, p.code AS project_code, p.name AS project_name
FROM tasks t JOIN projects p ON p.id = t.project_id
"""


def _decorate(p: dict) -> dict:
    p["progress"] = progress(list(p.pop("_statuses", []) or []))
    p["overdue"] = is_overdue(p.get("due_date"), p["status"])
    return p


def _project(pid: int) -> dict:
    row = ctx.db.fetch_one(PROJECT_SELECT + " WHERE p.id = %s", (pid,))
    if not row:
        raise NotFound("Projet", pid)
    return _decorate(row)


def _task(tid: int) -> dict:
    row = ctx.db.fetch_one(TASK_SELECT + " WHERE t.id = %s", (tid,))
    if not row:
        raise NotFound("Tâche", tid)
    return row


def _employee(emp_id: int) -> dict:
    """Résolution de l'employé via l'Employee Service (timeout + retry gérés par le client)."""
    emp = client_for("employee").get(f"/internal/employees/{emp_id}")
    if emp.get("status") == "inactive":
        raise BadRequest("Impossible d'affecter un employé inactif")
    return emp


def _notify_assignment(task: dict, emp: dict, actor: CurrentUser) -> None:
    if emp.get("user_id") and emp["user_id"] != actor.id:
        ctx.bus.publish("task.assigned", {
            "user_id": emp["user_id"], "task_id": task["id"], "title": task["title"],
            "project_id": task["project_id"], "assigned_by": actor.name,
        })


# ---------------------------------------------------------------- Projets
@router.get("/projects", tags=["projets"], summary="Lister les projets (paginé, filtres)")
def list_projects(
    p: PageParams = Depends(),
    search: Optional[str] = Query(None, max_length=80),
    status: Optional[str] = None,
    priority: Optional[str] = None,
    mine: bool = False,
    user: CurrentUser = Depends(require_any("projects:read", "tasks:update")),
):
    clauses, params = [], []
    # Sans projects:read, l'utilisateur ne voit que les projets auxquels il est affecté.
    if mine or not user.has("projects:read"):
        clauses.append("(EXISTS (SELECT 1 FROM project_members m WHERE m.project_id = p.id AND m.user_id = %s) "
                       "OR p.owner_user_id = %s)")
        params += [user.id, user.id]
    if search:
        clauses.append("(lower(p.name) LIKE %s OR lower(p.code) LIKE %s)")
        params += [f"%{search.lower()}%"] * 2
    if status:
        clauses.append("p.status = %s"); params.append(status)
    if priority:
        clauses.append("p.priority = %s"); params.append(priority)
    w = where(clauses)
    total = ctx.db.fetch_one("SELECT count(*) AS n FROM projects p" + w, params)["n"]
    rows = ctx.db.fetch_all(
        PROJECT_SELECT + w + " ORDER BY CASE p.status WHEN 'active' THEN 0 WHEN 'planned' THEN 1 "
        "WHEN 'on_hold' THEN 2 ELSE 3 END, p.due_date NULLS LAST LIMIT %s OFFSET %s", params + [p.size, p.offset])
    return paginate([_decorate(r) for r in rows], total, p)


@router.post("/projects", status_code=201, tags=["projets"], summary="Créer un projet")
def create_project(body: ProjectIn, actor: CurrentUser = Depends(require("projects:write"))):
    try:
        row = ctx.db.fetch_one(
            """INSERT INTO projects(code, name, description, status, priority, start_date, due_date, department_id,
                                    owner_user_id, owner_name)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (body.code, body.name.strip(), body.description, body.status, body.priority, body.start_date,
             body.due_date, body.department_id, actor.id, actor.name))
    except UniqueViolation:
        raise Conflict("Un projet utilise déjà ce code")
    ctx.bus.audit(actor, "create", "project", row["id"], {"code": body.code})
    return _project(row["id"])


@router.get("/projects/{pid}", tags=["projets"], summary="Détail d'un projet avec tâches et membres")
def get_project(pid: int, user: CurrentUser = Depends(require_any("projects:read", "tasks:update"))):
    proj = _project(pid)
    members = ctx.db.fetch_all("SELECT * FROM project_members WHERE project_id = %s ORDER BY member_name", (pid,))
    if not user.has("projects:read") and proj["owner_user_id"] != user.id \
            and not any(m["user_id"] == user.id for m in members):
        raise Forbidden("Vous n'êtes pas affecté à ce projet")
    proj["members"] = members
    proj["tasks"] = ctx.db.fetch_all(TASK_SELECT + " WHERE t.project_id = %s ORDER BY t.status, t.due_date NULLS LAST, t.id",
                                     (pid,))
    return proj


@router.patch("/projects/{pid}", tags=["projets"], summary="Modifier un projet")
def update_project(pid: int, body: ProjectUpdate, actor: CurrentUser = Depends(require("projects:write"))):
    current = _project(pid)
    data = body.model_dump(exclude_unset=True)
    start = data.get("start_date", current["start_date"])
    due = data.get("due_date", current["due_date"])
    if start and due and due < start:
        raise BadRequest("L'échéance doit être postérieure à la date de début")
    if data:
        sets = ", ".join(f"{k} = %s" for k in data)
        ctx.db.execute(f"UPDATE projects SET {sets}, updated_at = now() WHERE id = %s", list(data.values()) + [pid])
        ctx.bus.audit(actor, "update", "project", pid, {k: str(v) for k, v in data.items()})
    return _project(pid)


@router.delete("/projects/{pid}", status_code=204, tags=["projets"], summary="Annuler un projet")
def cancel_project(pid: int, actor: CurrentUser = Depends(require("projects:write"))):
    if not ctx.db.execute("UPDATE projects SET status='cancelled', updated_at=now() WHERE id=%s", (pid,)):
        raise NotFound("Projet", pid)
    ctx.bus.audit(actor, "cancel", "project", pid)


# ---------------------------------------------------------------- Affectations
@router.post("/projects/{pid}/members", status_code=201, tags=["affectations"], summary="Affecter un employé au projet")
def add_member(pid: int, body: MemberIn, actor: CurrentUser = Depends(require("projects:write"))):
    _project(pid)
    emp = _employee(body.employee_id)
    try:
        ctx.db.execute(
            "INSERT INTO project_members(project_id, employee_id, user_id, member_name, role, allocation) "
            "VALUES (%s,%s,%s,%s,%s,%s)",
            (pid, emp["id"], emp.get("user_id"), emp["full_name"], body.role, body.allocation))
    except UniqueViolation:
        raise Conflict("Cet employé est déjà affecté au projet")
    ctx.bus.audit(actor, "assign_member", "project", pid, {"employee_id": emp["id"]})
    return ctx.db.fetch_all("SELECT * FROM project_members WHERE project_id = %s ORDER BY member_name", (pid,))


@router.delete("/projects/{pid}/members/{employee_id}", status_code=204, tags=["affectations"], summary="Retirer un membre du projet")
def remove_member(pid: int, employee_id: int, actor: CurrentUser = Depends(require("projects:write"))):
    if not ctx.db.execute("DELETE FROM project_members WHERE project_id=%s AND employee_id=%s", (pid, employee_id)):
        raise NotFound("Affectation")
    ctx.bus.audit(actor, "remove_member", "project", pid, {"employee_id": employee_id})


# ---------------------------------------------------------------- Tâches
@router.get("/tasks", tags=["tâches"], summary="Lister les tâches (filtres)")
def list_tasks(
    p: PageParams = Depends(),
    project_id: Optional[int] = None,
    status: Optional[str] = None,
    assignee_user_id: Optional[int] = None,
    search: Optional[str] = Query(None, max_length=80),
    _: CurrentUser = Depends(require("projects:read")),
):
    clauses, params = [], []
    for col, val in (("t.project_id", project_id), ("t.status", status), ("t.assignee_user_id", assignee_user_id)):
        if val is not None:
            clauses.append(f"{col} = %s"); params.append(val)
    if search:
        clauses.append("lower(t.title) LIKE %s"); params.append(f"%{search.lower()}%")
    w = where(clauses)
    total = ctx.db.fetch_one("SELECT count(*) AS n FROM tasks t" + w, params)["n"]
    rows = ctx.db.fetch_all(TASK_SELECT + w + " ORDER BY t.due_date NULLS LAST, t.id LIMIT %s OFFSET %s",
                            params + [p.size, p.offset])
    return paginate(rows, total, p)


@router.get("/tasks/mine", response_model=list[TaskOut], tags=["tâches"], summary="Mes tâches")
def my_tasks(include_done: bool = False, user: CurrentUser = Depends(get_current_user)):
    sql = TASK_SELECT + " WHERE t.assignee_user_id = %s"
    if not include_done:
        sql += " AND t.status <> 'done'"
    return ctx.db.fetch_all(sql + " ORDER BY t.due_date NULLS LAST, t.priority DESC", (user.id,))


@router.post("/projects/{pid}/tasks", response_model=TaskOut, status_code=201, tags=["tâches"], summary="Créer une tâche dans un projet")
def create_task(pid: int, body: TaskIn, actor: CurrentUser = Depends(require("projects:write"))):
    _project(pid)
    emp = _employee(body.assignee_employee_id) if body.assignee_employee_id else None
    row = ctx.db.fetch_one(
        """INSERT INTO tasks(project_id, title, description, status, priority, due_date, estimate_hours,
                             assignee_employee_id, assignee_user_id, assignee_name, completed_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, CASE WHEN %s = 'done' THEN now() END) RETURNING id""",
        (pid, body.title.strip(), body.description, body.status, body.priority, body.due_date, body.estimate_hours,
         emp and emp["id"], emp and emp.get("user_id"), emp and emp["full_name"], body.status))
    task = _task(row["id"])
    ctx.bus.audit(actor, "create", "task", task["id"], {"project_id": pid})
    if emp:
        _notify_assignment(task, emp, actor)
    return task


@router.patch("/tasks/{tid}", response_model=TaskOut, tags=["tâches"], summary="Modifier une tâche (l'assigné ne peut changer que l'état)")
def update_task(tid: int, body: TaskUpdate, user: CurrentUser = Depends(require_any("projects:write", "tasks:update"))):
    task = _task(tid)
    data = body.model_dump(exclude_unset=True)
    if not can_edit_task(user, task["assignee_user_id"], set(data)):
        raise Forbidden("Vous ne pouvez modifier que l'état des tâches qui vous sont assignées")
    emp = None
    if "assignee_employee_id" in data:
        emp_id = data.pop("assignee_employee_id")
        emp = _employee(emp_id) if emp_id else None
        data.update(assignee_employee_id=emp and emp["id"], assignee_user_id=emp and emp.get("user_id"),
                    assignee_name=emp and emp["full_name"])
    if data:
        sets = ", ".join(f"{k} = %s" for k in data)
        extra = ""
        if "status" in data:
            extra = ", completed_at = CASE WHEN %s = 'done' THEN COALESCE(completed_at, now()) ELSE NULL END"
        params = list(data.values()) + ([data["status"]] if extra else []) + [tid]
        ctx.db.execute(f"UPDATE tasks SET {sets}, updated_at = now(){extra} WHERE id = %s", params)
        ctx.bus.audit(user, "update", "task", tid, {k: str(v) for k, v in data.items()})
    updated = _task(tid)
    if emp and emp.get("user_id") != task["assignee_user_id"]:
        _notify_assignment(updated, emp, user)
    return updated


@router.delete("/tasks/{tid}", status_code=204, tags=["tâches"], summary="Supprimer une tâche")
def delete_task(tid: int, actor: CurrentUser = Depends(require("projects:write"))):
    if not ctx.db.execute("DELETE FROM tasks WHERE id = %s", (tid,)):
        raise NotFound("Tâche", tid)
    ctx.bus.audit(actor, "delete", "task", tid)


# ---------------------------------------------------------------- Interne
@router.get("/internal/stats", tags=["interne"], dependencies=[Depends(require_internal)])
def internal_stats():
    by_status = ctx.db.fetch_all("SELECT status, count(*) AS n FROM projects GROUP BY status")
    tasks = ctx.db.fetch_all("SELECT status, count(*) AS n FROM tasks GROUP BY status")
    overdue = ctx.db.fetch_one(
        "SELECT count(*) AS n FROM tasks WHERE due_date < current_date AND status <> 'done'")["n"]
    late_projects = ctx.db.fetch_one(
        "SELECT count(*) AS n FROM projects WHERE due_date < current_date AND status IN ('planned','active','on_hold')")["n"]
    done_7d = ctx.db.fetch_one(
        "SELECT count(*) AS n FROM tasks WHERE completed_at > now() - interval '7 days'")["n"]
    return {
        "projects_total": sum(r["n"] for r in by_status),
        "projects_by_status": {r["status"]: r["n"] for r in by_status},
        "projects_late": late_projects,
        "tasks_total": sum(r["n"] for r in tasks),
        "tasks_by_status": {r["status"]: r["n"] for r in tasks},
        "tasks_overdue": overdue,
        "tasks_done_last_7d": done_7d,
    }
