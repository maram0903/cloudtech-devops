"""Envoi des messages de l'Auth Service (CDC §4.6).

PASSWORD_RESET_DELIVERY :
- smtp : envoi réel via le serveur SMTP configuré (SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD...)
- log  : le lien est écrit dans les journaux du conteneur (développement uniquement)
- off  : aucun envoi ni journalisation

En développement, utiliser Mailpit (capture sans envoi réel, interface sur le port 8025).
"""
import logging
import smtplib
from email.message import EmailMessage

from cloudtech_common.config import get_settings

log = logging.getLogger("auth.mailer")


def reset_link(raw_token: str) -> str:
    return f"{get_settings().public_app_url.rstrip('/')}/reinitialiser-mot-de-passe?token={raw_token}"


def build_reset_message(to: str, raw_token: str) -> EmailMessage:
    s = get_settings()
    msg = EmailMessage()
    msg["Subject"] = "CloudTech 360 — réinitialisation de votre mot de passe"
    msg["From"] = s.smtp_from
    msg["To"] = to
    msg.set_content(
        "Bonjour,\n\n"
        "Une demande de réinitialisation de mot de passe a été faite pour votre compte CloudTech 360.\n"
        f"Lien valable {s.password_reset_minutes} minutes :\n{reset_link(raw_token)}\n\n"
        "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.\n"
    )
    return msg


def send_password_reset(email: str, raw_token: str) -> None:
    s = get_settings()
    if s.password_reset_delivery == "smtp":
        msg = build_reset_message(email, raw_token)
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=5) as smtp:
            if s.smtp_starttls:
                smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
        return
    if s.password_reset_delivery == "log":
        # Ne jamais activer ce mode en production : le lien donne accès au compte.
        log.warning("Lien de réinitialisation (simulation d'envoi e-mail)",
                    extra={"ctx": {"to": email, "link": reset_link(raw_token)}})
