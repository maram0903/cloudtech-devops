import logging
from pathlib import Path

from cloudtech_common.app import create_app, ctx
from cloudtech_common.config import get_settings

from . import dispatcher
from .routes import router

log = logging.getLogger("notification")

WELCOME = [
    (1, "system", "info", "Bienvenue sur CloudTech 360", "Votre espace d'administration est prêt.", "/"),
    (2, "system", "info", "Bienvenue sur CloudTech 360", "Suivez vos projets et indicateurs depuis le tableau de bord.", "/"),
    (3, "incident", "warning", "Incident INC-1001 assigné", "Lenteurs sur le portail web clients", "/incidents/1"),
    (3, "system", "info", "Bienvenue sur CloudTech 360", "Consultez les alertes depuis l'espace Supervision.", "/supervision"),
    (4, "system", "info", "Bienvenue sur CloudTech 360", "Consultez les alertes depuis l'espace Supervision.", "/supervision"),
    (5, "task", "info", "Nouvelle tâche assignée", "Intégrer le tableau de bord de supervision", "/projets/1"),
    (5, "system", "info", "Bienvenue sur CloudTech 360", "Retrouvez vos tâches dans « Mon espace ».", "/mon-espace"),
    (6, "task", "info", "Nouvelle tâche assignée", "Rédiger les procédures d'escalade", "/projets/3"),
]


def startup() -> None:
    ctx.db.execute("DELETE FROM processed_events WHERE processed_at < now() - interval '7 days'")
    if get_settings().seed_demo_data and ctx.db.fetch_one("SELECT count(*) AS n FROM notifications")["n"] == 0:
        with ctx.db.tx() as conn:
            for n in WELCOME:
                conn.execute("INSERT INTO notifications(user_id, category, level, title, message, link) "
                             "VALUES (%s,%s,%s,%s,%s,%s)", n)
        log.info("Notifications de démonstration créées")
    ctx.bus.subscribe(["incident.created", "incident.assigned", "incident.status_changed", "alert.created",
                       "task.assigned"], dispatcher.handle)


app = create_app(
    title="CloudTech 360 — Notification Service",
    description="Centralisation des notifications (événements Redis), statut de lecture et préférences.",
    migrations_dir=Path(__file__).resolve().parent.parent / "migrations",
    on_startup=startup,
)
app.include_router(router)
