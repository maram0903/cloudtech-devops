"""Données de référence (rôles/permissions) et comptes de démonstration fictifs."""
import logging
import os

from cloudtech_common.app import ctx
from cloudtech_common.config import get_settings

from .passwords import hash_password
from .rbac import PERMISSIONS, ROLES

log = logging.getLogger("seed")

# Comptes fictifs — l'ordre fixe les identifiants 1..6 utilisés par les autres seeds.
DEMO_USERS = [
    ("admin@cloudtech360.demo", "MounaMaram", "admin"),
    ("manager@cloudtech360.demo", "Karim Trabelsi", "manager"),
    ("tech@cloudtech360.demo", "Youssef Gharbi", "technician"),
    ("tech2@cloudtech360.demo", "Nour Haddad", "technician"),
    ("employee@cloudtech360.demo", "Salma Jaziri", "employee"),
    ("mehdi@cloudtech360.demo", "Mehdi Chaabane", "employee"),
]


def seed_reference() -> None:
    """Idempotent : crée les permissions/rôles manquants sans écraser les personnalisations."""
    with ctx.db.tx() as conn:
        for code, desc in PERMISSIONS.items():
            conn.execute("INSERT INTO permissions(code, description) VALUES (%s,%s) "
                         "ON CONFLICT (code) DO UPDATE SET description = EXCLUDED.description", (code, desc))
        for name, spec in ROLES.items():
            created = conn.execute(
                "INSERT INTO roles(name, label, description) VALUES (%s,%s,%s) ON CONFLICT (name) DO NOTHING RETURNING id",
                (name, spec["label"], spec["description"])).fetchone()
            if created or name == "admin":
                rid = created["id"] if created else conn.execute(
                    "SELECT id FROM roles WHERE name='admin'").fetchone()["id"]
                for code in spec["permissions"]:
                    conn.execute("INSERT INTO role_permissions(role_id, permission_id) "
                                 "SELECT %s, id FROM permissions WHERE code=%s ON CONFLICT DO NOTHING", (rid, code))


def seed_demo_users() -> None:
    if not get_settings().seed_demo_data:
        return
    if ctx.db.fetch_one("SELECT count(*) AS n FROM users")["n"] > 0:
        return
    password = os.getenv("DEMO_PASSWORD", "CloudTech@2026")
    pwd_hash = hash_password(password)
    with ctx.db.tx() as conn:
        for email, name, role in DEMO_USERS:
            conn.execute("INSERT INTO users(email, full_name, password_hash, role_id) "
                         "SELECT %s, %s, %s, id FROM roles WHERE name=%s", (email, name, pwd_hash, role))
    log.info("Comptes de démonstration créés", extra={"ctx": {"count": len(DEMO_USERS)}})


def run() -> None:
    seed_reference()
    seed_demo_users()
