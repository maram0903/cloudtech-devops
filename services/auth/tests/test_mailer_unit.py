"""Mailer d'authentification : contenu du message et envoi SMTP (sans serveur réel)."""
from types import SimpleNamespace

from app import mailer


def _settings(**overrides):
    base = dict(password_reset_delivery="smtp", smtp_host="smtp.test", smtp_port=587, smtp_user="u",
                smtp_password="p", smtp_from="CloudTech <no-reply@test>", smtp_starttls=True,
                public_app_url="http://app.test", password_reset_minutes=30)
    base.update(overrides)
    return SimpleNamespace(**base)


def test_message_contains_link_and_no_password(monkeypatch):
    monkeypatch.setattr(mailer, "get_settings", lambda: _settings())
    msg = mailer.build_reset_message("ali@test.tn", "TOKEN123")
    body = msg.get_content()
    assert "http://app.test/reinitialiser-mot-de-passe?token=TOKEN123" in body
    assert msg["To"] == "ali@test.tn" and "réinitialisation" in msg["Subject"]


def test_smtp_mode_sends_with_starttls_and_login(monkeypatch):
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def starttls(self):
            calls.append(("starttls",))

        def login(self, user, password):
            calls.append(("login", user))

        def send_message(self, msg):
            calls.append(("send", msg["To"]))

    monkeypatch.setattr(mailer, "get_settings", lambda: _settings())
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    mailer.send_password_reset("ali@test.tn", "TOKEN123")
    assert calls == [("connect", "smtp.test", 587), ("starttls",), ("login", "u"), ("send", "ali@test.tn")]


def test_off_mode_sends_nothing(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("aucun envoi attendu")
    monkeypatch.setattr(mailer, "get_settings", lambda: _settings(password_reset_delivery="off"))
    monkeypatch.setattr(mailer.smtplib, "SMTP", boom)
    mailer.send_password_reset("ali@test.tn", "TOKEN123")
