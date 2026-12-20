import logging
from datetime import date, timedelta
from pathlib import Path

from cloudtech_common.app import create_app, ctx
from cloudtech_common.config import get_settings

from .routes import router

log = logging.getLogger("project")

D = date.today()
# code, nom, description, statut, priorité, début (j), échéance (j), département
PROJECTS = [
    ("CT360", "Plateforme CloudTech 360", "Conception et livraison de la plateforme d'administration et de supervision.",
     "active", "high", -60, 45, 2),
    ("NETUP", "Modernisation du cœur de réseau", "Remplacement des routeurs de cœur et migration vers une architecture redondante.",
     "active", "critical", -30, 20, 1),
    ("SOC24", "SOC 24/7", "Mise en place d'une surveillance sécurité continue avec procédures d'escalade.",
     "planned", "medium", 10, 120, 3),
    ("HRMS", "Portail RH", "Dématérialisation des demandes de congés et des entretiens annuels.",
     "on_hold", "low", -90, -5, 4),
    ("BKP", "Plan de sauvegarde 3-2-1", "Refonte des sauvegardes avec copie hors site et tests de restauration.",
     "completed", "high", -150, -20, 1),
]
# projet, titre, statut, priorité, échéance (j), employé assigné (id, user_id, nom)
TASKS = [
    ("CT360", "Définir les contrats d'API des 8 microservices", "done", "high", -30, (7, None, "Ines Mansour")),
    ("CT360", "Développer le service d'authentification JWT", "done", "critical", -15, (5, 5, "Salma Jaziri")),
    ("CT360", "Intégrer le tableau de bord de supervision", "in_progress", "high", 5, (5, 5, "Salma Jaziri")),
    ("CT360", "Écrire les Dockerfiles et le docker-compose", "review", "medium", 3, (8, None, "Rami Belhadj")),
    ("CT360", "Tests de bout en bout des parcours métier", "todo", "medium", 20, (5, 5, "Salma Jaziri")),
    ("NETUP", "Inventaire des équipements de cœur", "done", "medium", -20, (3, 3, "Youssef Gharbi")),
    ("NETUP", "Plan de bascule et fenêtre de maintenance", "in_progress", "critical", 2, (3, 3, "Youssef Gharbi")),
    ("NETUP", "Mise à jour de la documentation réseau", "todo", "low", -2, (4, 4, "Nour Haddad")),
    ("SOC24", "Rédiger les procédures d'escalade", "todo", "medium", 30, (6, 6, "Mehdi Chaabane")),
    ("HRMS", "Recueillir les besoins des managers", "in_progress", "low", -10, (9, None, "Leila Ayari")),
    ("BKP", "Tester la restauration complète", "done", "high", -25, (3, 3, "Youssef Gharbi")),
]
MEMBERS = {
    "CT360": [(7, None, "Ines Mansour", "Cheffe de projet"), (5, 5, "Salma Jaziri", "Développeuse"),
              (8, None, "Rami Belhadj", "DevOps")],
    "NETUP": [(2, 2, "Karim Trabelsi", "Sponsor"), (3, 3, "Youssef Gharbi", "Référent technique"),
              (4, 4, "Nour Haddad", "Support")],
    "SOC24": [(10, None, "Walid Ferchichi", "Sponsor"), (6, 6, "Mehdi Chaabane", "Analyste")],
    "HRMS": [(9, None, "Leila Ayari", "Référente métier")],
    "BKP": [(3, 3, "Youssef Gharbi", "Responsable")],
}


def seed() -> None:
    if not get_settings().seed_demo_data or ctx.db.fetch_one("SELECT count(*) AS n FROM projects")["n"]:
        return
    with ctx.db.tx() as conn:
        ids = {}
        for code, name, desc, status, prio, s, e, dep in PROJECTS:
            ids[code] = conn.execute(
                "INSERT INTO projects(code, name, description, status, priority, start_date, due_date, department_id, "
                "owner_user_id, owner_name) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,2,'Karim Trabelsi') RETURNING id",
                (code, name, desc, status, prio, D + timedelta(days=s), D + timedelta(days=e), dep)).fetchone()["id"]
        for code, members in MEMBERS.items():
            for emp_id, uid, name, role in members:
                conn.execute("INSERT INTO project_members(project_id, employee_id, user_id, member_name, role) "
                             "VALUES (%s,%s,%s,%s,%s)", (ids[code], emp_id, uid, name, role))
        for code, title, status, prio, due, (emp_id, uid, name) in TASKS:
            conn.execute(
                "INSERT INTO tasks(project_id, title, status, priority, due_date, assignee_employee_id, "
                "assignee_user_id, assignee_name, completed_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,"
                " CASE WHEN %s = 'done' THEN now() - interval '3 days' END)",
                (ids[code], title, status, prio, D + timedelta(days=due), emp_id, uid, name, status))
    log.info("Projets de démonstration créés")


app = create_app(
    title="CloudTech 360 — Project Service",
    description="Projets, tâches, priorités, échéances et affectations.",
    migrations_dir=Path(__file__).resolve().parent.parent / "migrations",
    on_startup=seed,
)
app.include_router(router)
