"""Tests unitaires : jetons opaques, politique de réinitialisation et enveloppe d'événement."""
from datetime import datetime, timezone

from app.mailer import reset_link
from app.schemas import ResetIn
from app.tokens import hash_token, new_token
from cloudtech_common.events import SCHEMA_VERSION, build_envelope, strip_secrets

import pytest
from pydantic import ValidationError


def test_opaque_tokens_are_unique_and_long():
    a, b = new_token(), new_token()
    assert a != b and len(a) >= 40


def test_token_hash_is_stable_and_never_the_raw_value():
    raw = new_token()
    assert hash_token(raw) == hash_token(raw)
    assert hash_token(raw) != raw and len(hash_token(raw)) == 64


def test_reset_link_points_to_the_app():
    assert reset_link("abc").startswith("http://localhost:3000/reinitialiser-mot-de-passe?token=abc")


def test_reset_rejects_weak_password():
    with pytest.raises(ValidationError):
        ResetIn(token="x" * 30, new_password="faible")


def test_envelope_has_all_contract_fields():
    env = build_envelope("incident.created", "incident", {"reference": "INC-1"},
                         correlation_id="req-42", event_id="fixed-id",
                         now=datetime(2026, 12, 17, tzinfo=timezone.utc))
    assert env["eventId"] == "fixed-id"
    assert env["type"] == "incident.created"
    assert env["version"] == SCHEMA_VERSION == 1
    assert env["source"] == "incident"
    assert env["correlationId"] == "req-42"
    assert env["timestamp"] == env["ts"] and env["timestamp"].startswith("2026-12-17")
    assert env["payload"] == {"reference": "INC-1"}


def test_envelope_generates_unique_event_ids():
    assert build_envelope("audit", "auth", {})["eventId"] != build_envelope("audit", "auth", {})["eventId"]


def test_secrets_are_masked_recursively():
    payload = {"email": "a@b.c", "password": "Secret123", "details": {"refresh_token": "abc", "ok": 1},
               "items": [{"token": "t"}]}
    cleaned = strip_secrets(payload)
    assert cleaned["password"] == "[masqué]"
    assert cleaned["details"]["refresh_token"] == "[masqué]"
    assert cleaned["details"]["ok"] == 1
    assert cleaned["items"][0]["token"] == "[masqué]"
    assert cleaned["email"] == "a@b.c"
