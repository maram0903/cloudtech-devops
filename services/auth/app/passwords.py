"""Hachage robuste des mots de passe (bcrypt) et politique de complexité."""
import re

import bcrypt

_POLICY = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,72}$")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def is_strong(password: str) -> bool:
    """8 à 72 caractères, au moins une minuscule, une majuscule et un chiffre."""
    return bool(_POLICY.match(password))
