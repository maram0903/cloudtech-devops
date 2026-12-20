"""Accès PostgreSQL : pool de connexions, retry au démarrage et migrations versionnées.

Chaque service possède son propre schéma (auth, admin, employee, ...) et ses
fichiers de migration `migrations/NNN_description.sql`. Les migrations sont
appliquées dans l'ordre, une seule fois, sous verrou consultatif PostgreSQL
(sûr si plusieurs réplicas démarrent en même temps).
"""
import logging
import time
import zlib
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import Settings

log = logging.getLogger("db")


class Database:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.pool: Optional[ConnectionPool] = None

    def connect(self, attempts: int = 30, delay: float = 2.0) -> None:
        last: Exception | None = None
        for i in range(1, attempts + 1):
            try:
                self._ensure_schema()
                self.pool = ConnectionPool(
                    self.settings.database_dsn,
                    min_size=self.settings.db_pool_min,
                    max_size=self.settings.db_pool_max,
                    kwargs={"row_factory": dict_row, "autocommit": False},
                    open=True,
                    timeout=10,
                )
                self.pool.wait(timeout=10)
                log.info("Connecté à PostgreSQL", extra={"ctx": {"schema": self.settings.db_schema}})
                return
            except Exception as exc:  # noqa: BLE001
                last = exc
                log.warning("PostgreSQL indisponible, nouvelle tentative",
                            extra={"ctx": {"attempt": i, "error": str(exc)[:200]}})
                time.sleep(delay)
        raise RuntimeError(f"Impossible de se connecter à PostgreSQL: {last}")

    def _ensure_schema(self) -> None:
        dsn = self.settings.database_dsn.split(" options=")[0]
        with psycopg.connect(dsn, autocommit=True, connect_timeout=5) as conn:
            conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{self.settings.db_schema}"')

    def close(self) -> None:
        if self.pool:
            self.pool.close()

    @contextmanager
    def tx(self) -> Iterator[psycopg.Connection]:
        """Connexion transactionnelle : commit en sortie, rollback sur exception."""
        assert self.pool, "Base non initialisée"
        with self.pool.connection() as conn:
            with conn.transaction():
                yield conn

    # Raccourcis ---------------------------------------------------------
    def fetch_all(self, sql: str, params: Any = None) -> list[dict]:
        with self.tx() as conn:
            return conn.execute(sql, params).fetchall()

    def fetch_one(self, sql: str, params: Any = None) -> Optional[dict]:
        with self.tx() as conn:
            return conn.execute(sql, params).fetchone()

    def execute(self, sql: str, params: Any = None) -> int:
        with self.tx() as conn:
            return conn.execute(sql, params).rowcount

    def ping(self) -> bool:
        try:
            self.fetch_one("SELECT 1 AS ok")
            return True
        except Exception:  # noqa: BLE001
            return False

    # Migrations ---------------------------------------------------------
    def migrate(self, migrations_dir: Path) -> list[str]:
        schema = self.settings.db_schema
        lock_id = zlib.crc32(f"migrations:{schema}".encode())
        applied: list[str] = []
        with self.tx() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (lock_id,))
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                " version TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
            )
            done = {r["version"] for r in conn.execute("SELECT version FROM schema_migrations").fetchall()}
            for f in sorted(migrations_dir.glob("*.sql")):
                if f.name in done:
                    continue
                conn.execute(f.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migrations(version) VALUES (%s)", (f.name,))
                applied.append(f.name)
        if applied:
            log.info("Migrations appliquées", extra={"ctx": {"versions": applied}})
        return applied
