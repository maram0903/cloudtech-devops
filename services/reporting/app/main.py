import logging
import os
import threading
import time
from pathlib import Path

from cloudtech_common.app import create_app

from . import aggregator
from .routes import router

log = logging.getLogger("reporting")


def _snapshot_loop(interval: int) -> None:
    time.sleep(20)  # laisse aux autres services le temps de démarrer
    while True:
        try:
            aggregator.snapshot()
        except Exception:  # noqa: BLE001
            log.exception("Instantané d'indicateurs impossible")
        time.sleep(interval)


def startup() -> None:
    interval = int(os.getenv("SNAPSHOT_INTERVAL_SECONDS", "600"))
    threading.Thread(target=_snapshot_loop, args=(interval,), name="snapshots", daemon=True).start()


app = create_app(
    title="CloudTech 360 — Reporting Service",
    description="Agrégation et exposition des indicateurs : projets, incidents, disponibilité, délais de résolution.",
    migrations_dir=Path(__file__).resolve().parent.parent / "migrations",
    on_startup=startup,
)
app.include_router(router)
