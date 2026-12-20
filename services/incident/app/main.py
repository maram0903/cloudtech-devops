import logging
from pathlib import Path

from cloudtech_common.app import create_app, ctx
from cloudtech_common.config import get_settings

from .routes import router

log = logging.getLogger("incident")

# titre, sévérité, statut, service, âge (heures), durée de résolution (h), assigné (id, nom), rapporteur (id, nom)
DEMO = [
    ("Lenteurs sur le portail web clients", "high", "in_progress", "Portail Web Clients", 3, None,
     (3, "Youssef Gharbi"), (5, "Salma Jaziri")),
    ("Échec des sauvegardes nocturnes du NAS", "medium", "open", "Stockage NAS", 9, None, None, (2, "Karim Trabelsi")),
    ("Certificat TLS de la messagerie expirant", "low", "open", "Messagerie Exchange", 30, None, None, (6, "Mehdi Chaabane")),
    ("Perte de paquets sur le routeur R1", "critical", "resolved", "Routeur de cœur R1", 50, 2.5,
     (3, "Youssef Gharbi"), (None, "Supervision automatique")),
    ("Saturation disque PostgreSQL", "high", "closed", "PostgreSQL Production", 120, 5,
     (4, "Nour Haddad"), (None, "Supervision automatique")),
    ("Accès VPN impossible pour l'équipe RH", "medium", "resolved", None, 200, 30, (4, "Nour Haddad"), (5, "Salma Jaziri")),
    ("Imprimante du 2e étage hors service", "low", "closed", None, 260, 20, (4, "Nour Haddad"), (6, "Mehdi Chaabane")),
]


def seed() -> None:
    if not get_settings().seed_demo_data or ctx.db.fetch_one("SELECT count(*) AS n FROM incidents")["n"]:
        return
    with ctx.db.tx() as conn:
        for title, sev, status, svc, age, res_h, assignee, reporter in DEMO:
            sla = conn.execute("SELECT * FROM sla_rules WHERE severity=%s", (sev,)).fetchone()
            inc = conn.execute(
                """INSERT INTO incidents(title, description, severity, status, source, service_name, assignee_user_id,
                     assignee_name, reporter_user_id, reporter_name, created_at, response_due_at, resolution_due_at,
                     acknowledged_at, resolved_at, closed_at, resolution_note)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                     now() - make_interval(hours => %s),
                     now() - make_interval(hours => %s) + make_interval(mins => %s),
                     now() - make_interval(hours => %s) + make_interval(mins => %s),
                     CASE WHEN %s THEN now() - make_interval(hours => %s) + interval '12 minutes' END,
                     CASE WHEN %s THEN now() - make_interval(hours => %s) + make_interval(mins => %s) END,
                     CASE WHEN %s = 'closed' THEN now() - make_interval(hours => %s) + make_interval(mins => %s) END,
                     CASE WHEN %s THEN 'Cause identifiée et corrigée, service rétabli.' END)
                   RETURNING id""",
                (title, f"Incident de démonstration concernant {svc or 'le poste de travail'}.", sev, status,
                 "monitoring" if reporter[0] is None else "manual", svc,
                 assignee[0] if assignee else None, assignee[1] if assignee else None, reporter[0], reporter[1],
                 age, age, sla["response_minutes"], age, sla["resolution_minutes"],
                 assignee is not None, age,
                 res_h is not None, age, int((res_h or 0) * 60),
                 status, age, int((res_h or 0) * 60) + 60,
                 res_h is not None)).fetchone()
            conn.execute("INSERT INTO incident_comments(incident_id, author_name, body, kind, created_at) "
                         "VALUES (%s,'Système',%s,'system', now() - make_interval(hours => %s))",
                         (inc["id"], f"Incident déclaré par {reporter[1]}", age))
            if assignee:
                conn.execute("INSERT INTO incident_comments(incident_id, author_user_id, author_name, body, created_at) "
                             "VALUES (%s,%s,%s,%s, now() - make_interval(hours => %s) + interval '20 minutes')",
                             (inc["id"], assignee[0], assignee[1], "Je prends en charge, analyse en cours.", age))
    log.info("Incidents de démonstration créés")


app = create_app(
    title="CloudTech 360 — Incident Service",
    description="Création et suivi des incidents : sévérité, responsable, commentaires, cycle de vie et SLA.",
    migrations_dir=Path(__file__).resolve().parent.parent / "migrations",
    on_startup=seed,
)
app.include_router(router)
