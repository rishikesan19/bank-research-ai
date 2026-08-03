"""Build the bounded LangGraph state machine."""

from langgraph.graph import END, START, StateGraph

from bank_research_ai.graph.nodes import (
    classify_question,
    execute_calculation,
    extract_filters,
    grade_evidence,
    make_generate_node,
    make_retrieve_node,
    plan_calculation,
    prepare_abstention,
    prepare_final_response,
    rewrite_query,
    validate_citation_node,
    validate_financial_consistency,
)
from bank_research_ai.graph.routing import after_grade, after_plan
from bank_research_ai.graph.state import RAGState


def build_workflow(retriever, generator):
    graph = StateGraph(RAGState)
    graph.add_node("classify_question", classify_question)
    graph.add_node("extract_filters", extract_filters)
    graph.add_node("retrieve_documents", make_retrieve_node(retriever))
    graph.add_node("grade_evidence", grade_evidence)
    graph.add_node("rewrite_query", rewrite_query)
    graph.add_node("plan_calculation", plan_calculation)
    graph.add_node("execute_calculation", execute_calculation)
    graph.add_node("generate_answer", make_generate_node(generator))
    graph.add_node("validate_citations", validate_citation_node)
    graph.add_node("validate_financial_consistency", validate_financial_consistency)
    graph.add_node("prepare_final_response", prepare_final_response)
    graph.add_node("prepare_abstention", prepare_abstention)
    graph.add_edge(START, "classify_question")
    graph.add_edge("classify_question", "extract_filters")
    graph.add_edge("extract_filters", "retrieve_documents")
    graph.add_edge("retrieve_documents", "grade_evidence")
    graph.add_conditional_edges("grade_evidence", after_grade)
    graph.add_edge("rewrite_query", "retrieve_documents")
    graph.add_conditional_edges("plan_calculation", after_plan)
    graph.add_edge("execute_calculation", "generate_answer")
    graph.add_edge("generate_answer", "validate_citations")
    graph.add_edge("validate_citations", "validate_financial_consistency")
    graph.add_edge("validate_financial_consistency", "prepare_final_response")
    graph.add_edge("prepare_final_response", END)
    graph.add_edge("prepare_abstention", END)
    return graph.compile()
