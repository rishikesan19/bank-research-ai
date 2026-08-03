"""Standard retrieval metrics."""


def hit_rate(retrieved: list[str], expected: list[str], k: int) -> float:
    return float(bool(set(retrieved[:k]) & set(expected)))


def recall_at_k(retrieved: list[str], expected: list[str], k: int) -> float:
    return len(set(retrieved[:k]) & set(expected)) / len(set(expected)) if expected else 0.0


def reciprocal_rank(retrieved: list[str], expected: list[str]) -> float:
    expected_set = set(expected)
    for rank, value in enumerate(retrieved, 1):
        if value in expected_set:
            return 1 / rank
    return 0.0
