"""Controlled workflow nodes with deterministic safety checks."""

from __future__ import annotations

from time import perf_counter

from bank_research_ai.finance.calculations import (
    absolute_change,
    basis_point_change,
    percentage_change,
    percentage_point_change,
)
from bank_research_ai.finance.metric_extraction import extract_values
from bank_research_ai.finance.validators import validate_calculation
from bank_research_ai.generation.citation_validator import validate_citations
from bank_research_ai.models import FinancialValue
from bank_research_ai.retrieval.query_parser import parse_query


def classify_question(state):
    parsed = parse_query(state["question"])
    return {
        "question_type": parsed.question_type.value,
        "extracted_metrics": parsed.metrics,
        "calculation_required": parsed.calculation_required,
        "confidence": parsed.confidence,
        "retry_count": state.get("retry_count", 0),
        "warnings": state.get("warnings", []),
    }


def extract_filters(state):
    parsed = parse_query(state["question"])
    return {
        "selected_companies": state.get("selected_companies") or parsed.companies,
        "selected_years": state.get("selected_years") or parsed.years,
        "retrieval_query": state.get("retrieval_query") or state["question"],
    }


def make_retrieve_node(retriever):
    def retrieve_documents(state):
        started = perf_counter()
        chunks = retriever.retrieve(
            state["retrieval_query"],
            companies=state.get("selected_companies"),
            years=state.get("selected_years"),
        )
        return {
            "retrieved_chunks": chunks,
            "retrieval_time_ms": (perf_counter() - started) * 1000,
        }

    return retrieve_documents


def grade_evidence(state):
    chunks = state.get("retrieved_chunks", [])
    companies = set(state.get("selected_companies", []))
    years = set(state.get("selected_years", []))
    evidence_companies = {c.metadata.get("company_slug") for c in chunks}
    evidence_years = {c.metadata.get("report_year") for c in chunks}
    filters_satisfied = (not companies or companies <= evidence_companies) and (
        not years or years <= evidence_years
    )
    return {"evidence_sufficient": bool(chunks) and filters_satisfied}


def rewrite_query(state):
    metrics = " ".join(state.get("extracted_metrics", []))
    companies = " ".join(state.get("selected_companies", []))
    years = " ".join(map(str, state.get("selected_years", [])))
    return {
        "retrieval_query": f"{state['question']} {companies} {years} {metrics}".strip(),
        "retry_count": state.get("retry_count", 0) + 1,
    }


def plan_calculation(state):
    chunks = state.get("retrieved_chunks", [])
    if len(chunks) < 2 or not state.get("extracted_metrics"):
        return {
            "calculation_plan": {},
            "warnings": state.get("warnings", [])
            + ["Insufficient structured inputs for deterministic calculation."],
        }
    question = state["question"].lower()
    if "basis point" in question:
        operation = "basis_point_change"
    elif "percentage-point" in question or "percentage point" in question:
        operation = "percentage_point_change"
    elif "absolute change" in question:
        operation = "absolute_change"
    else:
        operation = "percentage_change"
    return {"calculation_plan": {"metric": state["extracted_metrics"][0], "operation": operation}}


def execute_calculation(state):
    plan = state["calculation_plan"]
    values = extract_values(plan["metric"], state.get("retrieved_chunks", []))
    selected_companies = set(state.get("selected_companies", []))
    selected_years = set(state.get("selected_years", []))
    values = [
        value
        for value in values
        if (not selected_years or value.report_year in selected_years)
        and (
            not selected_companies
            or any(
                company.replace("_", " ") in value.company.lower() for company in selected_companies
            )
        )
    ]
    distinct: dict[tuple[str, int], FinancialValue] = {}
    for value in values:
        distinct.setdefault((value.company, value.report_year), value)
    ordered = sorted(distinct.values(), key=lambda value: value.report_year)
    if len(ordered) != 2:
        return {
            "calculation_result": None,
            "warnings": state.get("warnings", [])
            + ["No unambiguous pair of source values was extracted; arithmetic was not performed."],
        }
    operations = {
        "absolute_change": absolute_change,
        "percentage_change": percentage_change,
        "percentage_point_change": percentage_point_change,
        "basis_point_change": basis_point_change,
    }
    try:
        result = operations[plan["operation"]](ordered[0], ordered[1])
        return {"calculation_result": result}
    except ValueError as exc:
        return {
            "calculation_result": None,
            "warnings": state.get("warnings", []) + [str(exc)],
        }


def make_generate_node(generator):
    def generate_answer(state):
        answer, citations, duration = generator.generate(
            state["question"],
            state.get("retrieved_chunks", []),
            state.get("calculation_result"),
        )
        return {
            "generated_answer": answer,
            "citations": citations,
            "generation_time_ms": duration,
        }

    return generate_answer


def validate_citation_node(state):
    citations, warnings = validate_citations(
        state.get("generated_answer", ""),
        state.get("citations", []),
        state.get("retrieved_chunks", []),
    )
    return {"citations": citations, "warnings": state.get("warnings", []) + warnings}


def validate_financial_consistency(state):
    return {
        "warnings": state.get("warnings", [])
        + validate_calculation(state.get("calculation_result"))
    }


def prepare_final_response(state):
    return {
        "confidence": min(
            state.get("confidence", 0.5),
            0.95 if state.get("citations") else 0.25,
        )
    }


def prepare_abstention(state):
    return {
        "generated_answer": (
            "The available annual reports do not contain enough evidence to answer this question."
        ),
        "citations": [],
        "confidence": 0.1,
        "warnings": state.get("warnings", [])
        + ["Evidence remained insufficient after two retries."],
    }
