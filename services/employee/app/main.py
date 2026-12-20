import logging
from pathlib import Path

from cloudtech_common.app import create_app, ctx
from cloudtech_common.config import get_settings

from .routes import router

log = logging.getLogger("employee")

SKILLS = [("Python", "technique"), ("React", "technique"), ("Docker", "devops"), ("Kubernetes", "devops"),
          ("PostgreSQL", "technique"), ("Réseaux IP", "infrastructure"), ("Linux", "infrastructure"),
          ("Sécurité offensive", "sécurité"), ("Gestion de projet", "management"), ("Communication", "soft skill")]

# (user_id, prénom, nom, email, poste, département, équipe, date d'embauche)
EMPLOYEES = [
    (1, "Mouna", "Maram", "admin@cloudtech360.demo", "Administratrice plateforme", 1, "Exploitation", "2019-03-04"),
    (2, "Karim", "Trabelsi", "manager@cloudtech360.demo", "Directeur des SI", 1, "Exploitation", "2017-09-11"),
    (3, "Youssef", "Gharbi", "tech@cloudtech360.demo", "Ingénieur systèmes & réseaux", 1, "Support N2", "2021-01-18"),
    (4, "Nour", "Haddad", "tech2@cloudtech360.demo", "Technicienne support", 1, "Support N2", "2022-06-01"),
    (5, "Salma", "Jaziri", "employee@cloudtech360.demo", "Développeuse full-stack", 2, "Squad Plateforme", "2023-02-13"),
    (6, "Mehdi", "Chaabane", "mehdi@cloudtech360.demo", "Analyste sécurité", 3, "SOC", "2022-10-03"),
    (None, "Ines", "Mansour", "ines.mansour@cloudtech360.demo", "Responsable ingénierie", 2, "Squad Plateforme", "2018-05-21"),
    (None, "Rami", "Belhadj", "rami.belhadj@cloudtech360.demo", "Ingénieur DevOps", 2, "Squad Plateforme", "2021-11-08"),
    (None, "Leila", "Ayari", "leila.ayari@cloudtech360.demo", "Chargée RH", 4, None, "2020-04-14"),
    (None, "Walid", "Ferchichi", "walid.ferchichi@cloudtech360.demo", "RSSI", 3, "SOC", "2016-07-01"),
]
TEAMS = [("Exploitation", "Exploitation et disponibilité des services", 1),
         ("Support N2", "Prise en charge des incidents techniques", 1),
         ("Squad Plateforme", "Développement de la plateforme CloudTech 360", 2),
         ("SOC", "Centre opérationnel de sécurité", 3)]


def seed() -> None:
    if not get_settings().seed_demo_data or ctx.db.fetch_one("SELECT count(*) AS n FROM employees")["n"]:
        return
    with ctx.db.tx() as conn:
        team_ids = {}
        for name, desc, dep in TEAMS:
            team_ids[name] = conn.execute("INSERT INTO teams(name, description, department_id) VALUES (%s,%s,%s) "
                                          "RETURNING id", (name, desc, dep)).fetchone()["id"]
        skill_ids = [conn.execute("INSERT INTO skills(name, category) VALUES (%s,%s) ON CONFLICT (name) DO UPDATE "
                                  "SET category = EXCLUDED.category RETURNING id", s).fetchone()["id"] for s in SKILLS]
        for i, (uid, fn, ln, email, title, dep, team, hired) in enumerate(EMPLOYEES):
            eid = conn.execute(
                "INSERT INTO employees(user_id, first_name, last_name, email, job_title, department_id, team_id, "
                "hire_date, phone) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                (uid, fn, ln, email, title, dep, team_ids.get(team), hired, f"+216 71 000 {100 + i}"),
            ).fetchone()["id"]
            for k in range(3):
                conn.execute("INSERT INTO employee_skills VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                             (eid, skill_ids[(i + k * 3) % len(skill_ids)], 5 - k))
        conn.execute("UPDATE teams SET lead_employee_id = 2 WHERE name = 'Exploitation'")
        conn.execute("UPDATE teams SET lead_employee_id = 3 WHERE name = 'Support N2'")
        conn.execute("UPDATE teams SET lead_employee_id = 7 WHERE name = 'Squad Plateforme'")
        conn.execute("UPDATE teams SET lead_employee_id = 10 WHERE name = 'SOC'")
    log.info("Employés de démonstration créés")


app = create_app(
    title="CloudTech 360 — Employee Service",
    description="Fiches employés, équipes et compétences.",
    migrations_dir=Path(__file__).resolve().parent.parent / "migrations",
    on_startup=seed,
)
app.include_router(router)
