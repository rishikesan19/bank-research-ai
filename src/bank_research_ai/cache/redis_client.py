"""Redis client that degrades without taking the application down."""

from __future__ import annotations

import redis


class ResilientRedis:
    def __init__(self, url: str):
        self.client = redis.Redis.from_url(url, decode_responses=True)
        self.warning: str | None = None

    def ping(self) -> bool:
        try:
            return bool(self.client.ping())
        except redis.RedisError as exc:
            self.warning = f"Redis unavailable; cache/session features are degraded: {exc}"
            return False

    def get(self, key: str) -> str | None:
        try:
            return self.client.get(key)
        except redis.RedisError as exc:
            self.warning = f"Redis unavailable: {exc}"
            return None

    def setex(self, key: str, ttl: int, value: str) -> bool:
        try:
            return bool(self.client.setex(key, ttl, value))
        except redis.RedisError as exc:
            self.warning = f"Redis unavailable: {exc}"
            return False

    def delete(self, key: str) -> bool:
        try:
            return bool(self.client.delete(key))
        except redis.RedisError as exc:
            self.warning = f"Redis unavailable: {exc}"
            return False
