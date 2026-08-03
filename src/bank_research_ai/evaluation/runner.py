"""Evaluation runner that never fabricates unavailable ground truth."""

from __future__ import annotations

import csv
from pathlib import Path

from bank_research_ai.evaluation.dataset import load_questions

REPORTS = Path("reports")


def run_evaluation(limit: int | None = None, *, dry_run: bool = True) -> dict:
    questions = load_questions()
    if limit:
        questions = questions[:limit]
    REPORTS.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "question_id": item["question_id"],
            "question_type": item["question_type"],
            "status": "manual_review" if dry_run else "not_run",
            "hit_rate_at_k": "",
            "recall_at_k": "",
            "mrr": "",
            "citation_completeness": "",
            "citation_correctness": "",
            "answer_faithfulness": "",
            "numerical_accuracy": "",
            "abstention_accuracy": "",
            "latency_ms": "",
            "cache_hit": "",
        }
        for item in questions
    ]
    path = REPORTS / "evaluation_results.csv"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else ["question_id"])
        writer.writeheader()
        writer.writerows(rows)
    summary = (
        "# Evaluation Summary\n\n"
        f"- Questions loaded: {len(questions)}\n"
        f"- Mode: {'dataset validation/manual review' if dry_run else 'pipeline run'}\n"
        "- Ground truth was not invented; unresolved expected answers remain null.\n"
        "- Live retrieval and answer metrics require parsed, embedded documents.\n"
    )
    (REPORTS / "evaluation_summary.md").write_text(summary, "utf-8")
    return {"questions": len(questions), "dry_run": dry_run, "results": str(path)}


def latest_results() -> dict:
    summary = REPORTS / "evaluation_summary.md"
    results = REPORTS / "evaluation_results.csv"
    return {
        "available": summary.exists() and results.exists(),
        "summary": summary.read_text("utf-8") if summary.exists() else None,
        "results_path": str(results) if results.exists() else None,
    }
