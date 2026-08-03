"""TTL-backed chat sessions."""

import json

from bank_research_ai.cache.redis_client import ResilientRedis


class SessionStore:
    def __init__(self, redis_client: ResilientRedis, ttl: int):
        self.redis = redis_client
        self.ttl = ttl

    def _key(self, session_id: str) -> str:
        return f"bank-research:session:{session_id}"

    def get(self, session_id: str) -> list[dict]:
        raw = self.redis.get(self._key(session_id))
        return json.loads(raw) if raw else []

    def append(self, session_id: str, message: dict) -> None:
        history = self.get(session_id)
        history.append(message)
        self.redis.setex(self._key(session_id), self.ttl, json.dumps(history))

    def delete(self, session_id: str) -> bool:
        return self.redis.delete(self._key(session_id))
