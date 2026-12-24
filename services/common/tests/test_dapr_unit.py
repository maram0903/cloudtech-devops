"""Intégration Dapr de la bibliothèque partagée (sidecar simulé, sans réseau)."""
import json

import httpx
import pytest
from fastapi import FastAPI

from cloudtech_common import dapr, events, http, state
from cloudtech_common.config import get_settings
from cloudtech_common.errors import ApiError, DependencyUnavailable, install_error_handlers


@pytest.fixture
def sidecar(monkeypatch):
    """Active Dapr et remplace le sidecar par `calls` (requêtes reçues) et `replies` (réponses à servir)."""
    for k, v in {"DAPR_ENABLED": "true", "DAPR_HTTP_ENDPOINT": "http://dapr:3500", "DAPR_API_TOKEN": "vers-sidecar",
                 "APP_API_TOKEN": "vers-app", "SERVICE_NAME": "incident"}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    dapr.sidecar.cache_clear()

    class Fake:
        calls: list[httpx.Request] = []
        replies: list = []
    fake = Fake()
    fake.calls, fake.replies = [], []

    def handler(request: httpx.Request) -> httpx.Response:
        fake.calls.append(request)
        reply = fake.replies.pop(0) if fake.replies else httpx.Response(204)
        if isinstance(reply, Exception):
            raise reply
        return reply

    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr("time.sleep", lambda _: None)
    yield fake
    get_settings.cache_clear()
    dapr.sidecar.cache_clear()


@pytest.fixture
def app(sidecar):
    app = FastAPI()
    install_error_handlers(app)
    app.include_router(events.dapr_router)
    app.state.bus = events.create_bus(None)
    return app


# ------------------------------------------------------------------ Invocation
def test_invocation_uses_app_id_and_both_tokens(sidecar):
    sidecar.replies = [httpx.Response(200, json={"id": 1})]
    assert http.client_for("incident").get("/internal/stats", params={"a": "b"}) == {"id": 1}
    req = sidecar.calls[0]
    assert str(req.url) == "http://dapr:3500/v1.0/invoke/incident-service/method/internal/stats?a=b"
    assert req.headers["dapr-api-token"] == "vers-sidecar"
    assert req.headers["x-internal-token"] == get_settings().internal_api_key


def test_business_error_is_propagated(sidecar):
    sidecar.replies = [httpx.Response(404, json={"error": {"code": "NOT_FOUND", "message": "Introuvable"}})]
    with pytest.raises(ApiError) as exc:
        http.client_for("employee").get("/internal/employees/9")
    assert (exc.value.status, exc.value.code) == (404, "NOT_FOUND")


def test_sidecar_401_does_not_reach_the_user_as_401(sidecar):
    sidecar.replies = [httpx.Response(401, json={"errorCode": "ERR_API_TOKEN", "message": "invalid"})]
    with pytest.raises(DependencyUnavailable) as exc:
        http.client_for("employee").get("/x")
    assert exc.value.status == 503


def test_5xx_is_not_retried_by_the_application(sidecar):
    sidecar.replies = [httpx.Response(500)] * 3
    with pytest.raises(DependencyUnavailable):
        http.client_for("employee").get("/x")
    assert len(sidecar.calls) == 1


def test_unreachable_sidecar_is_retried(sidecar):
    sidecar.replies = [httpx.ConnectError("refusé"), httpx.Response(200, json=[])]
    assert http.client_for("employee").get("/x") == []


def test_without_dapr_calls_stay_direct(monkeypatch):
    monkeypatch.setenv("DAPR_ENABLED", "false")
    get_settings.cache_clear()
    client = http.client_for("auth")
    get_settings.cache_clear()
    assert client.base_url == "http://auth-service:8000" and client.via_dapr is False


# ------------------------------------------------------------------ Publication
def test_publish_sends_envelope_to_typed_topic(sidecar):
    bus = events.create_bus(None)
    assert bus.publish("incident.created", {"incident_id": 4, "token": "x"}) is True
    req = sidecar.calls[0]
    assert req.url.path == "/v1.0/publish/cloudtech-pubsub/cloudtech.incident.created"
    msg = json.loads(req.content)
    assert msg["type"] == "incident.created" and msg["source"] == "incident" and msg["eventId"]
    assert msg["payload"] == {"incident_id": 4, "token": "[masqué]"}


def test_publish_retries_with_same_event_id_then_gives_up(sidecar):
    sidecar.replies = [httpx.Response(500)] * 3
    assert events.create_bus(None).publish("audit", {}) is False
    assert len({json.loads(c.content)["eventId"] for c in sidecar.calls}) == 1 and len(sidecar.calls) == 3


# ------------------------------------------------------------------ Réception
def call(app, method: str, path: str, token="vers-app", body=None) -> httpx.Response:
    import asyncio

    async def _run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://app") as c:
            return await c.request(method, path, json=body, headers={"dapr-api-token": token} if token else {})
    return asyncio.run(_run())


@pytest.mark.parametrize("token", [None, "faux", "vers-sidecar"])
def test_dapr_routes_reject_anyone_but_the_sidecar(app, token):
    assert call(app, "GET", "/dapr/subscribe", token).status_code == 403
    assert call(app, "POST", "/dapr/events", token, {"data": {"type": "audit"}}).status_code == 403


def test_dapr_routes_are_closed_when_no_token_is_configured(app, monkeypatch):
    monkeypatch.setenv("APP_API_TOKEN", "")
    get_settings.cache_clear()
    assert call(app, "GET", "/dapr/subscribe", "").status_code == 403


def test_subscriptions_are_declared_with_dead_letter(app):
    app.state.bus.subscribe(["task.assigned", "audit"], lambda e: None)
    subs = call(app, "GET", "/dapr/subscribe").json()
    assert [s["topic"] for s in subs] == ["cloudtech.audit", "cloudtech.task.assigned"]
    assert {s["deadLetterTopic"] for s in subs} == {"cloudtech.deadletter"}


def test_event_is_delivered_with_its_correlation_id(app):
    seen = []
    app.state.bus.subscribe(["audit"], lambda e: seen.append((e["eventId"], events.current_correlation_id())))
    r = call(app, "POST", "/dapr/events", body={"data": {"type": "audit", "eventId": "e1", "correlationId": "req-7"}})
    assert r.json() == {"status": "SUCCESS"} and seen == [("e1", "req-7")]


def test_failing_handler_asks_for_redelivery(app):
    def boom(_):
        raise DependencyUnavailable("auth")
    app.state.bus.subscribe(["audit"], boom)
    assert call(app, "POST", "/dapr/events", body={"data": {"type": "audit"}}).status_code == 500


@pytest.mark.parametrize("body", [{}, {"data": "texte"}, {"data": {"type": "inconnu"}}, []])
def test_unusable_event_is_dropped(app, body):
    r = call(app, "POST", "/dapr/events", body=body)
    assert r.status_code == 200 and r.json() == {"status": "DROP"}


# ------------------------------------------------------------------ État
def test_state_round_trip(sidecar):
    st = state.create_state(None)
    st.set("monitoring:pinned:3", True, 3600)
    assert json.loads(sidecar.calls[0].content) == [
        {"key": "monitoring:pinned:3", "value": True, "metadata": {"ttlInSeconds": "3600"}}]
    sidecar.replies = [httpx.Response(200, json=True), httpx.Response(204)]
    assert st.get("monitoring:pinned:3") is True
    assert st.get("absente") is None
