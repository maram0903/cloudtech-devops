"""Paramètres généraux par défaut et règles de validation."""
from typing import Any, Optional

DEFAULT_SETTINGS: list[tuple[str, Any, str, str]] = [
    ("company.name", "CloudTech 360", "Nom de l'entreprise", "general"),
    ("company.timezone", "Africa/Tunis", "Fuseau horaire", "general"),
    ("company.language", "fr", "Langue par défaut", "general"),
    ("security.session_minutes", 120, "Durée de session (minutes)", "security"),
    ("security.max_login_attempts", 5, "Tentatives de connexion avant blocage", "security"),
    ("monitoring.metrics_retention_days", 30, "Rétention des mesures (jours)", "monitoring"),
    ("monitoring.simulator_enabled", True, "Simulateur de mesures actif", "monitoring"),
    ("notifications.digest_enabled", False, "Récapitulatif quotidien par e-mail", "notifications"),
]

_RULES = {
    "security.session_minutes": (int, 5, 1440),
    "security.max_login_attempts": (int, 3, 20),
    "monitoring.metrics_retention_days": (int, 1, 365),
    "monitoring.simulator_enabled": (bool, None, None),
    "notifications.digest_enabled": (bool, None, None),
    "company.name": (str, 2, 80),
    "company.timezone": (str, 3, 60),
    "company.language": (str, 2, 5),
}


def validate_setting(key: str, value: Any) -> Optional[str]:
    """Retourne un message d'erreur, ou None si la valeur est acceptable."""
    rule = _RULES.get(key)
    if not rule:
        return None
    typ, lo, hi = rule
    if typ is bool:
        return None if isinstance(value, bool) else "Valeur booléenne attendue"
    if typ is int:
        if isinstance(value, bool) or not isinstance(value, int):
            return "Nombre entier attendu"
        if value < lo or value > hi:
            return f"Valeur attendue entre {lo} et {hi}"
        return None
    if not isinstance(value, str) or not (lo <= len(value.strip()) <= hi):
        return f"Texte de {lo} à {hi} caractères attendu"
    return None
