"""Tests unitaires des sondes réelles (sans réseau ni base)."""
import httpx
import pytest

from app import probe


def test_platform_targets_cover_every_microservice():
    targets = dict(probe.platform_targets())
    assert len(targets) == 9  # 8 microservices + passerelle
    assert all(url.endswith("/health") for url in targets.values())
    assert "Auth Service" in targets and "Reporting Service" in targets


def test_probe_reports_available_on_http_200(monkeypatch):
    monkeypatch.setattr(probe.httpx, "get", lambda url, timeout: httpx.Response(200, request=httpx.Request("GET", url)))
    ok, latency = probe.probe("http://auth-service:8000/health")
    assert ok is True and latency >= 0


@pytest.mark.parametrize("status", [503, 500, 404])
def test_probe_reports_unavailable_on_non_200(monkeypatch, status):
    monkeypatch.setattr(probe.httpx, "get", lambda url, timeout: httpx.Response(status, request=httpx.Request("GET", url)))
    ok, latency = probe.probe("http://auth-service:8000/health")
    assert ok is False


def test_probe_reports_unavailable_on_connection_error(monkeypatch):
    def boom(url, timeout):
        raise httpx.ConnectError("refusé")
    monkeypatch.setattr(probe.httpx, "get", boom)
    ok, latency = probe.probe("http://auth-service:8000/health")
    assert ok is False and latency >= 0


def test_failure_during_startup_is_ignored_until_service_was_seen(monkeypatch):
    monkeypatch.setattr(probe, "_seen_available", set())
    monkeypatch.setattr(probe, "_started_at", probe.time.monotonic())
    assert probe.is_starting("Auth Service", ok=False) is True
    assert probe.is_starting("Auth Service", ok=True) is False
    assert probe.is_starting("Auth Service", ok=False) is False  # vraie panne : signalée tout de suite


def test_failure_is_reported_once_startup_grace_is_over(monkeypatch):
    monkeypatch.setattr(probe, "_seen_available", set())
    monkeypatch.setattr(probe, "_started_at", probe.time.monotonic() - probe.STARTUP_GRACE_SECONDS - 1)
    assert probe.is_starting("Auth Service", ok=False) is False
