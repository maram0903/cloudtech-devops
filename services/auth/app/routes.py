import time
from typing import Optional

from fastapi import APIRouter, Depends, Query
from psycopg.errors import UniqueViolation

from cloudtech_common.app import ctx
from cloudtech_common.errors import BadRequest, Conflict, Forbidden, NotFound, Unauthorized
from cloudtech_common.pagination import PageParams, paginate
from cloudtech_common.security import (REVOKED_PREFIX, CurrentUser, create_token, get_current_user,
                                       require, require_internal)

from . import repository as repo
from .passwords import hash_password, verify_password
from .mailer import send_password_reset
from .rbac import PERMISSIONS
from .schemas import (DirectoryEntry, ForgotIn, LoginIn, LogoutIn, MeOut, PermissionOut, RefreshIn, ResetIn,
                      RoleOut, RolePermissionsIn, TokenOut, UserCreate, UserOut, UserUpdate)
from .tokens import (consume_reset_token, create_reset_token, issue_refresh_token, revoke_all_user_tokens,
                     revoke_refresh_token, rotate_refresh_token)

router = APIRouter()

MAX_FAILED_ATTEMPTS = 5
LOCK_WINDOW_MINUTES = 10


# ---------------------------------------------------------------- Session
def _issue_session(user: dict) -> dict:
    """Émet un JWT d'accès (courte durée) et un refresh token (rotation à chaque renouvellement)."""
    perms = repo.role_permissions(user["role"])
    token, exp = create_token(user["id"], user["email"], user["full_name"], user["role"], perms)
    return {
        "access_token": token,
        "refresh_token": issue_refresh_token(user["id"]),
        "expires_in": exp - int(time.time()),
        "user": {**repo.public(user), "permissions": perms},
    }


@router.post("/login", response_model=TokenOut, tags=["session"], summary="Connexion (émet un JWT et un refresh token)")
def login(body: LoginIn):
    email = body.email.lower()
    recent = ctx.db.fetch_one(
        """SELECT count(*) AS n FROM login_attempts
           WHERE email = %s AND success = false AND created_at > now() - make_interval(mins => %s)""",
        (email, LOCK_WINDOW_MINUTES),
    )["n"]
    if recent >= MAX_FAILED_ATTEMPTS:
        raise Unauthorized("Trop de tentatives échouées, réessayez dans quelques minutes")

    user = repo.get_user_by_email(email)
    ok = bool(user and user["is_active"] and verify_password(body.password, user["password_hash"]))
    ctx.db.execute("INSERT INTO login_attempts(email, success) VALUES (%s, %s)", (email, ok))
    if not ok:
        raise Unauthorized("Identifiants invalides")

    ctx.db.execute("UPDATE users SET last_login_at = now() WHERE id = %s", (user["id"],))
    ctx.bus.publish("audit", {"actor_id": user["id"], "actor_email": user["email"],
                              "action": "login", "entity": "session", "entity_id": None, "details": {}})
    return _issue_session(user)


@router.post("/refresh", response_model=TokenOut, tags=["session"],
             summary="Renouveler la session (rotation du refresh token)")
def refresh(body: RefreshIn):
    user_id = rotate_refresh_token(body.refresh_token)
    if user_id is None:
        raise Unauthorized("Session expirée, veuillez vous reconnecter")
    user = repo.get_user(user_id)
    if not user or not user["is_active"]:
        raise Unauthorized("Compte désactivé")
    return _issue_session(user)


@router.post("/logout", status_code=204, tags=["session"],
             summary="Déconnexion (révoque le JWT et, si fourni, le refresh token)")
def logout(body: Optional[LogoutIn] = None, user: CurrentUser = Depends(get_current_user)):
    ttl = max(1, user.exp - int(time.time()))
    try:
        ctx.redis.setex(REVOKED_PREFIX + user.jti, ttl, "1")
    except Exception:  # noqa: BLE001
        pass
    if body and body.refresh_token:
        revoke_refresh_token(body.refresh_token)
    ctx.bus.audit(user, "logout", "session")


# ---------------------------------------------------------------- Mot de passe oublié
@router.post("/password/forgot", status_code=202, tags=["mot de passe"],
             summary="Demander un lien de réinitialisation (réponse identique qu'un compte existe ou non)")
def password_forgot(body: ForgotIn):
    user = repo.get_user_by_email(body.email)
    if user and user["is_active"]:
        raw = create_reset_token(user["id"])
        send_password_reset(user["email"], raw)
        ctx.bus.publish("audit", {"actor_id": user["id"], "actor_email": user["email"],
                                  "action": "password_reset_requested", "entity": "user",
                                  "entity_id": str(user["id"]), "details": {}})
    return {"message": "Si un compte existe pour cette adresse, un lien de réinitialisation a été envoyé."}


@router.post("/password/reset", status_code=204, tags=["mot de passe"],
             summary="Définir un nouveau mot de passe avec le lien reçu")
def password_reset(body: ResetIn):
    user_id = consume_reset_token(body.token)
    if user_id is None:
        raise BadRequest("Lien invalide, expiré ou déjà utilisé")
    ctx.db.execute("UPDATE users SET password_hash = %s, updated_at = now() WHERE id = %s",
                   (hash_password(body.new_password), user_id))
    # Toutes les sessions longues sont coupées ; les JWT en cours expirent d'ici peu (CDC §10.1).
    revoke_all_user_tokens(user_id)
    user = repo.get_user(user_id)
    ctx.bus.publish("audit", {"actor_id": user_id, "actor_email": user["email"], "action": "password_reset",
                              "entity": "user", "entity_id": str(user_id), "details": {}})


@router.get("/me", response_model=MeOut, tags=["session"], summary="Profil de l'utilisateur connecté")
def me(user: CurrentUser = Depends(get_current_user)):
    row = repo.get_user(user.id)
    if not row or not row["is_active"]:
        raise Unauthorized("Compte désactivé")
    return {**repo.public(row), "permissions": repo.role_permissions(row["role"])}


# ---------------------------------------------------------------- Utilisateurs
@router.get("/users", tags=["utilisateurs"], summary="Lister les comptes (paginé)")
def list_users(
    p: PageParams = Depends(),
    search: Optional[str] = Query(None, max_length=80),
    role: Optional[str] = None,
    active: Optional[bool] = None,
    _: CurrentUser = Depends(require("users:read")),
):
    items, total = repo.list_users(search, role, active, p.size, p.offset)
    return paginate(items, total, p)


@router.get("/users/directory", response_model=list[DirectoryEntry], tags=["utilisateurs"],
            summary="Annuaire minimal (pour les sélecteurs d'assignation)")
def directory(role: Optional[str] = None, _: CurrentUser = Depends(get_current_user)):
    sql = ("SELECT u.id, u.full_name, u.email, r.name AS role FROM users u JOIN roles r ON r.id = u.role_id "
           "WHERE u.is_active")
    params: list = []
    if role:
        sql += " AND r.name = ANY(%s)"
        params.append(role.split(","))
    return ctx.db.fetch_all(sql + " ORDER BY u.full_name", params)


@router.post("/users", response_model=UserOut, status_code=201, tags=["utilisateurs"], summary="Créer un compte")
def create_user(body: UserCreate, actor: CurrentUser = Depends(require("users:manage"))):
    rid = repo.role_id(body.role)
    try:
        row = ctx.db.fetch_one(
            "INSERT INTO users(email, full_name, password_hash, role_id) VALUES (%s,%s,%s,%s) RETURNING id",
            (body.email.lower(), body.full_name.strip(), hash_password(body.password), rid),
        )
    except UniqueViolation:
        raise Conflict("Un compte existe déjà avec cet e-mail")
    ctx.bus.audit(actor, "create", "user", row["id"], {"email": body.email.lower(), "role": body.role})
    return repo.public(repo.get_user(row["id"]))


@router.get("/users/{user_id}", response_model=UserOut, tags=["utilisateurs"], summary="Consulter un compte")
def get_user(user_id: int, _: CurrentUser = Depends(require("users:read"))):
    row = repo.get_user(user_id)
    if not row:
        raise NotFound("Utilisateur", user_id)
    return repo.public(row)


@router.patch("/users/{user_id}", response_model=UserOut, tags=["utilisateurs"], summary="Modifier un compte (rôle, statut, mot de passe)")
def update_user(user_id: int, body: UserUpdate, actor: CurrentUser = Depends(require("users:manage"))):
    if not repo.get_user(user_id):
        raise NotFound("Utilisateur", user_id)
    if user_id == actor.id and (body.is_active is False or (body.role and body.role != "admin")):
        raise BadRequest("Vous ne pouvez pas retirer vos propres droits d'administration")
    sets, params = [], []
    if body.full_name is not None:
        sets.append("full_name = %s"); params.append(body.full_name.strip())
    if body.role is not None:
        sets.append("role_id = %s"); params.append(repo.role_id(body.role))
    if body.is_active is not None:
        sets.append("is_active = %s"); params.append(body.is_active)
    if body.password is not None:
        sets.append("password_hash = %s"); params.append(hash_password(body.password))
    if sets:
        ctx.db.execute(f"UPDATE users SET {', '.join(sets)}, updated_at = now() WHERE id = %s", params + [user_id])
        changed = body.model_dump(exclude_none=True, exclude={"password"})
        if body.password:
            changed["password"] = "modifié"
        ctx.bus.audit(actor, "update", "user", user_id, changed)
    return repo.public(repo.get_user(user_id))


@router.delete("/users/{user_id}", status_code=204, tags=["utilisateurs"], summary="Désactiver un compte")
def deactivate_user(user_id: int, actor: CurrentUser = Depends(require("users:manage"))):
    if user_id == actor.id:
        raise BadRequest("Vous ne pouvez pas désactiver votre propre compte")
    if ctx.db.execute("UPDATE users SET is_active = false, updated_at = now() WHERE id = %s", (user_id,)) == 0:
        raise NotFound("Utilisateur", user_id)
    ctx.bus.audit(actor, "deactivate", "user", user_id)


# ---------------------------------------------------------------- Rôles & permissions
@router.get("/roles", response_model=list[RoleOut], tags=["rôles"], summary="Lister les rôles et leurs permissions")
def list_roles(_: CurrentUser = Depends(require("users:read"))):
    rows = ctx.db.fetch_all(
        """SELECT r.id, r.name, r.label, r.description,
                  COALESCE(array_agg(DISTINCT p.code) FILTER (WHERE p.code IS NOT NULL), '{}') AS permissions,
                  (SELECT count(*) FROM users u WHERE u.role_id = r.id AND u.is_active) AS user_count
           FROM roles r
           LEFT JOIN role_permissions rp ON rp.role_id = r.id
           LEFT JOIN permissions p ON p.id = rp.permission_id
           GROUP BY r.id ORDER BY r.id""")
    return [{**r, "permissions": sorted(r["permissions"])} for r in rows]


@router.get("/permissions", response_model=list[PermissionOut], tags=["rôles"], summary="Référentiel des permissions")
def list_permissions(_: CurrentUser = Depends(require("users:read"))):
    return ctx.db.fetch_all("SELECT code, description FROM permissions ORDER BY code")


@router.put("/roles/{role_id}/permissions", response_model=RoleOut, tags=["rôles"], summary="Définir les permissions d'un rôle")
def set_role_permissions(role_id: int, body: RolePermissionsIn, actor: CurrentUser = Depends(require("roles:manage"))):
    role = ctx.db.fetch_one("SELECT id, name FROM roles WHERE id = %s", (role_id,))
    if not role:
        raise NotFound("Rôle", role_id)
    unknown = set(body.permissions) - set(PERMISSIONS)
    if unknown:
        raise BadRequest("Permissions inconnues", sorted(unknown))
    if role["name"] == "admin":
        raise Forbidden("Les permissions du rôle administrateur ne sont pas modifiables")
    with ctx.db.tx() as conn:
        conn.execute("DELETE FROM role_permissions WHERE role_id = %s", (role_id,))
        for code in set(body.permissions):
            conn.execute(
                "INSERT INTO role_permissions(role_id, permission_id) SELECT %s, id FROM permissions WHERE code = %s",
                (role_id, code))
    ctx.bus.audit(actor, "update_permissions", "role", role["name"], {"permissions": sorted(body.permissions)})
    return next(r for r in list_roles(actor) if r["id"] == role_id)


# ---------------------------------------------------------------- Interne
@router.get("/internal/users", tags=["interne"], dependencies=[Depends(require_internal)],
            summary="Liste des utilisateurs actifs par rôle (appel interservices)")
def internal_users(role: Optional[str] = None):
    return directory(role)


@router.get("/internal/stats", tags=["interne"], dependencies=[Depends(require_internal)])
def internal_stats():
    rows = ctx.db.fetch_all(
        "SELECT r.name AS role, count(u.id) AS n FROM roles r LEFT JOIN users u ON u.role_id = r.id AND u.is_active "
        "GROUP BY r.name")
    return {"users_by_role": {r["role"]: r["n"] for r in rows}, "users_total": sum(r["n"] for r in rows)}
