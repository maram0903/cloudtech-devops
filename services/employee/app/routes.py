from typing import Optional

from fastapi import APIRouter, Depends, Query
from psycopg.errors import ForeignKeyViolation, UniqueViolation

from cloudtech_common.app import ctx
from cloudtech_common.errors import BadRequest, Conflict, NotFound
from cloudtech_common.http import client_for
from cloudtech_common.pagination import PageParams, paginate, where
from cloudtech_common.security import CurrentUser, get_current_user, require, require_internal

from .schemas import (EmployeeIn, EmployeeOut, EmployeeUpdate, SkillIn, SkillLevel, SkillOut, TeamIn,
                      TeamOut)

router = APIRouter()

EMP_SELECT = """
SELECT e.*, e.first_name || ' ' || e.last_name AS full_name, t.name AS team_name
FROM employees e LEFT JOIN teams t ON t.id = e.team_id
"""


def _skills(emp_ids: list[int]) -> dict[int, list[dict]]:
    if not emp_ids:
        return {}
    rows = ctx.db.fetch_all(
        "SELECT es.employee_id, s.id, s.name, s.category, es.level FROM employee_skills es "
        "JOIN skills s ON s.id = es.skill_id WHERE es.employee_id = ANY(%s) ORDER BY es.level DESC, s.name",
        (emp_ids,))
    out: dict[int, list[dict]] = {}
    for r in rows:
        out.setdefault(r.pop("employee_id"), []).append(r)
    return out


def _get(emp_id: int) -> dict:
    row = ctx.db.fetch_one(EMP_SELECT + " WHERE e.id = %s", (emp_id,))
    if not row:
        raise NotFound("Employé", emp_id)
    row["skills"] = _skills([emp_id]).get(emp_id, [])
    return row


def _check_department(dep_id: Optional[int]) -> None:
    """Validation via l'API de l'Administration Service (pas d'accès direct à ses tables)."""
    if dep_id is None:
        return
    dep = client_for("admin").get(f"/internal/departments/{dep_id}")
    if not dep.get("is_active"):
        raise BadRequest("Ce département est archivé")


# ---------------------------------------------------------------- Employés
@router.get("/employees", tags=["employés"], summary="Lister les employés (paginé, recherche, filtres)")
def list_employees(
    p: PageParams = Depends(),
    search: Optional[str] = Query(None, max_length=80),
    department_id: Optional[int] = None,
    team_id: Optional[int] = None,
    status: Optional[str] = None,
    _: CurrentUser = Depends(require("employees:read")),
):
    clauses, params = [], []
    if search:
        clauses.append("(lower(e.first_name || ' ' || e.last_name) LIKE %s OR lower(e.email) LIKE %s "
                       "OR lower(e.job_title) LIKE %s)")
        like = f"%{search.lower()}%"
        params += [like, like, like]
    if department_id:
        clauses.append("e.department_id = %s"); params.append(department_id)
    if team_id:
        clauses.append("e.team_id = %s"); params.append(team_id)
    if status:
        clauses.append("e.status = %s"); params.append(status)
    w = where(clauses)
    total = ctx.db.fetch_one("SELECT count(*) AS n FROM employees e" + w, params)["n"]
    rows = ctx.db.fetch_all(EMP_SELECT + w + " ORDER BY e.last_name, e.first_name LIMIT %s OFFSET %s",
                            params + [p.size, p.offset])
    sk = _skills([r["id"] for r in rows])
    for r in rows:
        r["skills"] = sk.get(r["id"], [])
    return paginate(rows, total, p)


@router.get("/employees/me", response_model=EmployeeOut, tags=["employés"], summary="Ma fiche employé")
def my_profile(user: CurrentUser = Depends(get_current_user)):
    row = ctx.db.fetch_one("SELECT id FROM employees WHERE user_id = %s", (user.id,))
    if not row:
        raise NotFound("Fiche employé liée à votre compte")
    return _get(row["id"])


@router.post("/employees", response_model=EmployeeOut, status_code=201, tags=["employés"], summary="Créer une fiche employé")
def create_employee(body: EmployeeIn, actor: CurrentUser = Depends(require("employees:write"))):
    _check_department(body.department_id)
    try:
        row = ctx.db.fetch_one(
            """INSERT INTO employees(user_id, first_name, last_name, email, phone, job_title, department_id,
                                     team_id, hire_date, status)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (body.user_id, body.first_name.strip(), body.last_name.strip(), body.email.lower(), body.phone,
             body.job_title.strip(), body.department_id, body.team_id, body.hire_date, body.status))
    except UniqueViolation:
        raise Conflict("Un employé existe déjà avec cet e-mail ou ce compte utilisateur")
    except ForeignKeyViolation:
        raise BadRequest("Équipe inconnue")
    ctx.bus.audit(actor, "create", "employee", row["id"], {"email": body.email.lower()})
    return _get(row["id"])


@router.get("/employees/{emp_id}", response_model=EmployeeOut, tags=["employés"], summary="Consulter une fiche employé")
def get_employee(emp_id: int, _: CurrentUser = Depends(require("employees:read"))):
    return _get(emp_id)


@router.patch("/employees/{emp_id}", response_model=EmployeeOut, tags=["employés"], summary="Modifier une fiche employé")
def update_employee(emp_id: int, body: EmployeeUpdate, actor: CurrentUser = Depends(require("employees:write"))):
    _get(emp_id)
    data = body.model_dump(exclude_unset=True)
    if "department_id" in data:
        _check_department(data["department_id"])
    if "email" in data and data["email"]:
        data["email"] = data["email"].lower()
    if data:
        sets = ", ".join(f"{k} = %s" for k in data)
        try:
            ctx.db.execute(f"UPDATE employees SET {sets}, updated_at = now() WHERE id = %s",
                           list(data.values()) + [emp_id])
        except UniqueViolation:
            raise Conflict("E-mail ou compte utilisateur déjà associé à un autre employé")
        except ForeignKeyViolation:
            raise BadRequest("Équipe inconnue")
        ctx.bus.audit(actor, "update", "employee", emp_id, {k: str(v) for k, v in data.items()})
    return _get(emp_id)


@router.put("/employees/{emp_id}/skills", response_model=EmployeeOut, tags=["compétences"], summary="Définir les compétences d'un employé")
def set_employee_skills(emp_id: int, body: list[SkillLevel], actor: CurrentUser = Depends(require("employees:write"))):
    _get(emp_id)
    try:
        with ctx.db.tx() as conn:
            conn.execute("DELETE FROM employee_skills WHERE employee_id = %s", (emp_id,))
            for s in body:
                conn.execute("INSERT INTO employee_skills(employee_id, skill_id, level) VALUES (%s,%s,%s)",
                             (emp_id, s.skill_id, s.level))
    except ForeignKeyViolation:
        raise BadRequest("Compétence inconnue")
    except UniqueViolation:
        raise BadRequest("Compétence en double")
    ctx.bus.audit(actor, "update_skills", "employee", emp_id, {"count": len(body)})
    return _get(emp_id)


# ---------------------------------------------------------------- Équipes
TEAM_SELECT = """
SELECT t.id, t.name, t.description, t.department_id, t.lead_employee_id,
       l.first_name || ' ' || l.last_name AS lead_name,
       (SELECT count(*) FROM employees e WHERE e.team_id = t.id) AS member_count
FROM teams t LEFT JOIN employees l ON l.id = t.lead_employee_id
"""


@router.get("/teams", response_model=list[TeamOut], tags=["équipes"], summary="Lister les équipes")
def list_teams(department_id: Optional[int] = None, _: CurrentUser = Depends(require("employees:read"))):
    if department_id:
        return ctx.db.fetch_all(TEAM_SELECT + " WHERE t.department_id = %s ORDER BY t.name", (department_id,))
    return ctx.db.fetch_all(TEAM_SELECT + " ORDER BY t.name")


@router.post("/teams", response_model=TeamOut, status_code=201, tags=["équipes"], summary="Créer une équipe")
def create_team(body: TeamIn, actor: CurrentUser = Depends(require("employees:write"))):
    _check_department(body.department_id)
    try:
        row = ctx.db.fetch_one(
            "INSERT INTO teams(name, description, department_id, lead_employee_id) VALUES (%s,%s,%s,%s) RETURNING id",
            (body.name.strip(), body.description, body.department_id, body.lead_employee_id))
    except UniqueViolation:
        raise Conflict("Une équipe porte déjà ce nom")
    except ForeignKeyViolation:
        raise BadRequest("Responsable d'équipe inconnu")
    ctx.bus.audit(actor, "create", "team", row["id"], {"name": body.name})
    return ctx.db.fetch_one(TEAM_SELECT + " WHERE t.id = %s", (row["id"],))


@router.patch("/teams/{team_id}", response_model=TeamOut, tags=["équipes"], summary="Modifier une équipe")
def update_team(team_id: int, body: TeamIn, actor: CurrentUser = Depends(require("employees:write"))):
    _check_department(body.department_id)
    try:
        n = ctx.db.execute(
            "UPDATE teams SET name=%s, description=%s, department_id=%s, lead_employee_id=%s WHERE id=%s",
            (body.name.strip(), body.description, body.department_id, body.lead_employee_id, team_id))
    except UniqueViolation:
        raise Conflict("Une équipe porte déjà ce nom")
    except ForeignKeyViolation:
        raise BadRequest("Responsable d'équipe inconnu")
    if not n:
        raise NotFound("Équipe", team_id)
    ctx.bus.audit(actor, "update", "team", team_id, {"name": body.name})
    return ctx.db.fetch_one(TEAM_SELECT + " WHERE t.id = %s", (team_id,))


# ---------------------------------------------------------------- Compétences
@router.get("/skills", response_model=list[SkillOut], tags=["compétences"], summary="Référentiel des compétences")
def list_skills(_: CurrentUser = Depends(require("employees:read"))):
    return ctx.db.fetch_all("SELECT id, name, category FROM skills ORDER BY category, name")


@router.post("/skills", response_model=SkillOut, status_code=201, tags=["compétences"], summary="Ajouter une compétence")
def create_skill(body: SkillIn, actor: CurrentUser = Depends(require("employees:write"))):
    try:
        row = ctx.db.fetch_one("INSERT INTO skills(name, category) VALUES (%s,%s) RETURNING id, name, category",
                               (body.name.strip(), body.category))
    except UniqueViolation:
        raise Conflict("Cette compétence existe déjà")
    ctx.bus.audit(actor, "create", "skill", row["id"], {"name": body.name})
    return row


# ---------------------------------------------------------------- Interne
@router.get("/internal/employees/{emp_id}", tags=["interne"], dependencies=[Depends(require_internal)])
def internal_employee(emp_id: int):
    row = ctx.db.fetch_one(
        "SELECT id, user_id, first_name || ' ' || last_name AS full_name, email, status, department_id "
        "FROM employees WHERE id = %s", (emp_id,))
    if not row:
        raise NotFound("Employé", emp_id)
    return row


@router.get("/internal/stats", tags=["interne"], dependencies=[Depends(require_internal)])
def internal_stats():
    by_status = ctx.db.fetch_all("SELECT status, count(*) AS n FROM employees GROUP BY status")
    by_dep = ctx.db.fetch_all("SELECT department_id, count(*) AS n FROM employees WHERE status <> 'inactive' "
                              "GROUP BY department_id ORDER BY n DESC")
    teams = ctx.db.fetch_one("SELECT count(*) AS n FROM teams")["n"]
    return {
        "employees_total": sum(r["n"] for r in by_status),
        "employees_by_status": {r["status"]: r["n"] for r in by_status},
        "employees_by_department": [{"department_id": r["department_id"], "count": r["n"]} for r in by_dep],
        "teams_total": teams,
    }
