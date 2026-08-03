import fakeredis

from bank_research_ai.cache.answer_cache import AnswerCache
from bank_research_ai.cache.session_store import SessionStore


class FakeResilient:
    def __init__(self):
        self.client = fakeredis.FakeRedis(decode_responses=True)

    def get(self, key):
        return self.client.get(key)

    def setex(self, key, ttl, value):
        return self.client.setex(key, ttl, value)

    def delete(self, key):
        return bool(self.client.delete(key))


def test_answer_cache_and_sessions():
    redis = FakeResilient()
    cache = AnswerCache(redis, 60)
    assert cache.put("key", {"answer": "value"})
    assert cache.get("key") == {"answer": "value"}
    sessions = SessionStore(redis, 60)
    sessions.append("s1", {"role": "user", "content": "hello"})
    assert sessions.get("s1")[0]["content"] == "hello"
    assert sessions.delete("s1")
