import logging
from pathlib import Path

from psycopg.types.json import Jsonb

from cloudtech_common.app import create_app, ctx
from cloudtech_common.config import get_settings
from cloudtech_common.events import claim_event

from .routes import router, store_audit
from .schemas import AuditIn
from .settings_rules import DEFAULT_SETTINGS

log = logging.getLogger("admin")

DEMO_DEPARTMENTS = [
    ("DSI", "Direction des Systèmes d'Information", "Infrastructure, réseau et exploitation", "Karim Trabelsi", "Tunis — Siège"),
    ("DEV", "Ingénierie logicielle", "Développement des produits et plateformes", "Ines Mansour", "Tunis — Lac 2"),
    ("SEC", "Cybersécurité", "Sécurité opérationnelle et conformité", "Walid Ferchichi", "Tunis — Siège"),
    ("RH", "Ressources humaines", "Recrutement, formation et administration du personnel", "Leila Ayari", "Tunis — Siège"),
    ("FIN", "Finance", "Comptabilité, budget et achats", "Hatem Sassi", "Sfax"),
]


def startup() -> None:
    ctx.db.execute("DELETE FROM processed_events WHERE processed_at < now() - interval '7 days'")
    with ctx.db.tx() as conn:
        for key, value, label, cat in DEFAULT_SETTINGS:
            conn.execute("INSERT INTO settings(key, value, label, category) VALUES (%s,%s,%s,%s) "
                         "ON CONFLICT (key) DO NOTHING", (key, Jsonb(value), label, cat))
    if get_settings().seed_demo_data and ctx.db.fetch_one("SELECT count(*) AS n FROM departments")["n"] == 0:
        with ctx.db.tx() as conn:
            for d in DEMO_DEPARTMENTS:
                conn.execute("INSERT INTO departments(code, name, description, head_name, location) "
                             "VALUES (%s,%s,%s,%s,%s)", d)
        log.info("Départements de démonstration créés")

    # Les autres services publient leurs événements d'audit sur le bus : on les persiste ici.
    def on_audit(event: dict) -> None:
        payload = event.get("payload", {})
        with ctx.db.tx() as conn:
            if not claim_event(conn, event):
                return  # doublon : déjà journalisé
            store_audit(AuditIn(service=event.get("source", "unknown"), **payload), conn=conn)

    ctx.bus.subscribe(["audit"], on_audit)


app = create_app(
    title="CloudTech 360 — Administration Service",
    description="Départements, paramètres généraux et journal d'audit centralisé.",
    migrations_dir=Path(__file__).resolve().parent.parent / "migrations",
    on_startup=startup,
)
app.include_router(router)
