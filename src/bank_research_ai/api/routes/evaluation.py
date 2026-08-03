"""Evaluation runner endpoints."""

from fastapi import APIRouter

from bank_research_ai.api.schemas import EvaluationRequest
from bank_research_ai.evaluation.runner import latest_results, run_evaluation

router = APIRouter(prefix="/api/v1/evaluation", tags=["evaluation"])


@router.post("/run")
def run(request: EvaluationRequest):
    return run_evaluation(limit=request.limit, dry_run=True)


@router.get("/results")
def results():
    return latest_results()
