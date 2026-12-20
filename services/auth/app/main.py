from pathlib import Path

from cloudtech_common.app import create_app

from . import seed
from .routes import router

app = create_app(
    title="CloudTech 360 — Auth Service",
    description="Connexion/déconnexion, émission et validation des JWT, comptes, rôles et permissions (RBAC).",
    migrations_dir=Path(__file__).resolve().parent.parent / "migrations",
    on_startup=seed.run,
)
app.include_router(router)
