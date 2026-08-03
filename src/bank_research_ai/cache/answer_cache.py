"""Exact-answer cache with dataset/model/prompt invalidation dimensions."""

import hashlib
import json
import re
from pathlib import Path

from bank_research_ai.cache.redis_client import ResilientRedis


def normalise_question(question: str) -> str:
    return re.sub(r"\s+", " ", question.strip().lower())


def build_cache_key(
    *,
    question: str,
    companies: list[str],
    years: list[int],
    retrieval_config: dict,
    model_id: str,
    prompt_version: str,
    collection_version: str,
) -> str:
    payload = {
        "question": normalise_question(question),
        "companies": sorted(companies),
        "years": sorted(years),
        "retrieval": retrieval_config,
        "model": model_id,
        "prompt": prompt_version,
        "collection": collection_version,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return f"bank-research:answer:{digest}"


class AnswerCache:
    def __init__(self, redis_client: ResilientRedis, ttl: int):
        self.redis = redis_client
        self.ttl = ttl

    def get(self, key: str) -> dict | None:
        value = self.redis.get(key)
        return json.loads(value) if value else None

    def put(self, key: str, value: dict) -> bool:
        return self.redis.setex(key, self.ttl, json.dumps(value))


def collection_version(metadata_path: Path, points_count: int | None) -> str:
    """Version cache entries from the registered corpus plus indexed point count."""
    document_hashes = []
    if metadata_path.exists():
        for line in metadata_path.read_text("utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                if item.get("validation_status") == "validated" and item.get("sha256"):
                    document_hashes.append(item["sha256"])
    material = json.dumps(
        {"documents": sorted(document_hashes), "points_count": points_count},
        sort_keys=True,
    )
    return hashlib.sha256(material.encode()).hexdigest()[:16]
