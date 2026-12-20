import logging
import os
from pathlib import Path

from cloudtech_common.app import create_app, ctx
from cloudtech_common.config import get_settings

from . import engine, probe
from .routes import router

log = logging.getLogger("monitoring")

# Services fictifs de démonstration, alimentés par le simulateur (pas de sonde réelle)
DEMO_SERVICES = [
    ("Routeur de cœur R1", "network", "10.0.0.1", "Support N2", 80),
    ("Messagerie Exchange", "api", "https://mail.cloudtech360.local", "Support N2", 900),
    ("Stockage NAS", "storage", "nas-01.cloudtech360.local", "Exploitation", 300),
    ("Bus RabbitMQ", "queue", "mq-01.cloudtech360.local:5672", "Squad Plateforme", 100),
    ("PostgreSQL Production", "database", "pg-prod-01.cloudtech360.local:5432", "Exploitation", 150),
    ("Cache Redis", "cache", "redis-prod-01.cloudtech360.local:6379", "Exploitation", 50),
]


def startup() -> None:
    s = get_settings()
    # Les microservices de la plateforme sont toujours sondés réellement
    probe.seed_platform_services()
    if s.seed_demo_data and ctx.db.fetch_one(
            "SELECT count(*) AS n FROM monitored_services WHERE probe_url IS NULL")["n"] == 0:
        with ctx.db.tx() as conn:
            for name, typ, endpoint, team, lat in DEMO_SERVICES:
                conn.execute("INSERT INTO monitored_services(name, type, endpoint, owner_team, latency_threshold_ms, "
                             "status) VALUES (%s,%s,%s,%s,%s,'up')", (name, typ, endpoint, team, lat))
        engine.backfill_history()
        log.info("Services de démonstration simulés créés")
    interval = int(os.getenv("SIMULATOR_INTERVAL_SECONDS", "30"))
    if interval > 0:
        engine.start_simulator(interval)
    probe_interval = int(os.getenv("PROBE_INTERVAL_SECONDS", "15"))
    if probe_interval > 0:
        probe.start_prober(probe_interval)


app = create_app(
    title="CloudTech 360 — Monitoring Service",
    description="Inventaire des services supervisés, sondes réelles, mesures, règles d'alerte et escalade vers l'Incident Service.",
    migrations_dir=Path(__file__).resolve().parent.parent / "migrations",
    on_startup=startup,
)
app.include_router(router)
