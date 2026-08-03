"""Pure routing functions for deterministic graph branches."""

from bank_research_ai.graph.state import RAGState


def after_grade(state: RAGState) -> str:
    if state.get("evidence_sufficient"):
        return "plan_calculation" if state.get("calculation_required") else "generate_answer"
    return "rewrite_query" if state.get("retry_count", 0) < 2 else "prepare_abstention"


def after_plan(state: RAGState) -> str:
    return "execute_calculation" if state.get("calculation_plan") else "generate_answer"
