"""Petit stockage clé/valeur avec durée de vie (cache, marqueurs temporaires).

Avec Dapr : API state store (chaque service a son propre espace de clés, préfixé par son app-id).
Sans Dapr : Redis en direct. Les valeurs sont sérialisées en JSON dans les deux cas.
"""
import json
from typing import Any, Protocol
from urllib.parse import quote

import redis

from .config import get_settings
from .dapr import sidecar


class StateStore(Protocol):
    def get(self, key: str) -> Any: ...
    def set(self, key: str, value: Any, ttl: int) -> None: ...
    def delete(self, key: str) -> None: ...


class RedisState:
    def __init__(self, r: redis.Redis):
        self.redis = r

    def get(self, key: str) -> Any:
        raw = self.redis.get(key)
        return json.loads(raw) if raw else None

    def set(self, key: str, value: Any, ttl: int) -> None:
        self.redis.setex(key, ttl, json.dumps(value, default=str))

    def delete(self, key: str) -> None:
        self.redis.delete(key)


class DaprState:
    def __init__(self) -> None:
        self.path = f"/v1.0/state/{get_settings().dapr_statestore_name}"

    def get(self, key: str) -> Any:
        resp = sidecar().get(f"{self.path}/{quote(key, safe='')}")
        resp.raise_for_status()
        return resp.json() if resp.content else None  # 204 : clé absente ou expirée

    def set(self, key: str, value: Any, ttl: int) -> None:
        body = json.dumps([{"key": key, "value": value, "metadata": {"ttlInSeconds": str(ttl)}}], default=str)
        sidecar().post(self.path, content=body, headers={"Content-Type": "application/json"}).raise_for_status()

    def delete(self, key: str) -> None:
        sidecar().delete(f"{self.path}/{quote(key, safe='')}").raise_for_status()


def create_state(r: redis.Redis) -> StateStore:
    return DaprState() if get_settings().dapr_enabled else RedisState(r)
