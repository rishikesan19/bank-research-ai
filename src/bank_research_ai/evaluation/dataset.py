"""Evaluation JSONL loading."""

import json
from pathlib import Path


def load_questions(path: Path = Path("data/evaluation/questions.jsonl")) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]
