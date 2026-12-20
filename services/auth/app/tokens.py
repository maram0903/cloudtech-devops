"""Jetons opaques : refresh tokens (avec rotation) et jetons de réinitialisation.

Le jeton brut n'existe que dans la réponse HTTP ; la base ne conserve que son empreinte SHA-256.
Rotation : chaque refresh consomme l'ancien jeton et en émet un nouveau.
Détection de vol : présenter un jeton déjà consommé révoque toute la session de l'utilisateur.
"""
import hashlib
import secrets
from typing import Optional

from cloudtech_common.app import ctx
from cloudtech_common.config import get_settings


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- Refresh tokens
def issue_refresh_token(user_id: int) -> str:
    raw = new_token()
    ctx.db.execute(
        "INSERT INTO refresh_tokens(user_id, token_hash, expires_at) "
        "VALUES (%s, %s, now() + make_interval(days => %s))",
        (user_id, hash_token(raw), get_settings().refresh_expires_days),
    )
    return raw


def rotate_refresh_token(raw: str) -> Optional[int]:
    """Consomme un refresh token valide et renvoie l'identifiant de l'utilisateur, sinon None."""
    with ctx.db.tx() as conn:
        row = conn.execute(
            "SELECT id, user_id, revoked_at, expires_at > now() AS valid "
            "FROM refresh_tokens WHERE token_hash = %s FOR UPDATE",
            (hash_token(raw),),
        ).fetchone()
        if row is None:
            return None
        if row["revoked_at"] is not None:
            # Jeton déjà utilisé : soit rejeu malveillant, soit vol. On coupe toutes les sessions.
            conn.execute("UPDATE refresh_tokens SET revoked_at = now() "
                         "WHERE user_id = %s AND revoked_at IS NULL", (row["user_id"],))
            return None
        if not row["valid"]:
            return None
        conn.execute("UPDATE refresh_tokens SET revoked_at = now() WHERE id = %s", (row["id"],))
        return row["user_id"]


def revoke_refresh_token(raw: str) -> None:
    ctx.db.execute("UPDATE refresh_tokens SET revoked_at = now() "
                   "WHERE token_hash = %s AND revoked_at IS NULL", (hash_token(raw),))


def revoke_all_user_tokens(user_id: int) -> None:
    ctx.db.execute("UPDATE refresh_tokens SET revoked_at = now() "
                   "WHERE user_id = %s AND revoked_at IS NULL", (user_id,))


# ---------------------------------------------------------------- Réinitialisation
def create_reset_token(user_id: int) -> str:
    raw = new_token()
    ctx.db.execute(
        "INSERT INTO password_reset_tokens(user_id, token_hash, expires_at) "
        "VALUES (%s, %s, now() + make_interval(mins => %s))",
        (user_id, hash_token(raw), get_settings().password_reset_minutes),
    )
    return raw


def consume_reset_token(raw: str) -> Optional[int]:
    """Marque le jeton comme utilisé (une seule fois, avant expiration) et renvoie l'utilisateur."""
    row = ctx.db.fetch_one(
        "UPDATE password_reset_tokens SET used_at = now() "
        "WHERE token_hash = %s AND used_at IS NULL AND expires_at > now() RETURNING user_id",
        (hash_token(raw),),
    )
    return row["user_id"] if row else None
