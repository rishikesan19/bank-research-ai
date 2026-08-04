"""Evaluation runner endpoints."""

from fastapi import APIRouter, Depends

from bank_research_ai.api.dependencies import require_api_key
from bank_research_ai.api.schemas import EvaluationRequest
from bank_research_ai.evaluation.runner import latest_results, run_evaluation

router = APIRouter(
    prefix="/api/v1/evaluation",
    tags=["evaluation"],
    dependencies=[Depends(require_api_key)],
)


@router.post("/run")
def run(request: EvaluationRequest):
    return run_evaluation(limit=request.limit, dry_run=True)


@router.get("/results")
def results():
    return latest_results()
