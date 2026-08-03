import json
from decimal import Decimal

import pytest
import redis

from bank_research_ai.cache.answer_cache import collection_version
from bank_research_ai.cache.redis_client import ResilientRedis
from bank_research_ai.evaluation.answer_metrics import citation_completeness, numerical_accuracy
from bank_research_ai.evaluation.dataset import load_questions
from bank_research_ai.evaluation.retrieval_metrics import hit_rate, recall_at_k, reciprocal_rank
from bank_research_ai.finance.comparison import require_comparable, validate_comparison
from bank_research_ai.finance.currency import CurrencyMismatchError
from bank_research_ai.finance.metric_extraction import extract_values
from bank_research_ai.finance.validators import validate_calculation
from bank_research_ai.models import CalculationResult, FinancialValue, RetrievedChunk
from bank_research_ai.retrieval.query_parser import parse_query
from bank_research_ai.retrieval.reranker import rerank


def financial_value(currency="GBP"):
    return FinancialValue(
        metric="profit",
        value=Decimal("10"),
        currency=currency,
        unit="millions",
        company="Bank",
        report_year=2025,
        page=10,
        document_id="doc",
        source_text="Profit was £10 million",
    )


def test_evaluation_dataset_and_metrics():
    assert len(load_questions()) == 50
    assert hit_rate(["b", "a"], ["a"], 2) == 1
    assert recall_at_k(["a"], ["a", "b"], 1) == 0.5
    assert reciprocal_rank(["x", "a"], ["a"]) == 0.5
    cited_answer = "Profit was 10 [Bank | Annual Report 2025 | Page 1]."
    assert citation_completeness(cited_answer) == 1
    assert numerical_accuracy("Profit was 10.5", "10.5") == 1
    assert numerical_accuracy("No number", None) is None


def test_finance_comparison_and_validation():
    values = [financial_value("GBP"), financial_value("USD")]
    assert validate_comparison(values)
    with pytest.raises(CurrencyMismatchError):
        require_comparable(values)
    result = CalculationResult(
        operation="test",
        formula="a",
        inputs=[],
        result=None,
    )
    assert len(validate_calculation(result)) == 2
    assert validate_calculation(None) == []


def test_metric_extraction_and_reranking():
    chunk = RetrievedChunk(
        chunk_id="c1",
        page_content="Profit before tax was £1,250 million.",
        score=0.5,
        metadata={
            "company": "Barclays",
            "company_slug": "barclays",
            "report_year": 2025,
            "page_start": 42,
            "document_id": "doc",
            "content_type": "table",
        },
    )
    values = extract_values("profit before tax", [chunk])
    assert values[0].value == Decimal("1250")
    assert values[0].currency == "GBP"
    ranked = rerank(
        "Barclays profit before tax 2025",
        [chunk],
        companies=["barclays"],
        years=[2025],
        metrics=["profit before tax"],
        numerical=True,
    )
    assert ranked[0].score > 0.5


def test_query_parser_additional_branches():
    assert parse_query("Summarise the report").question_type.value == "summarisation"
    assert parse_query("Should I buy HSBC stock?").question_type.value == (
        "unsupported_or_out_of_scope"
    )
    assert parse_query("What credit risk was discussed?").question_type.value == "risk_analysis"


def test_collection_version_changes(tmp_path):
    path = tmp_path / "documents.jsonl"
    path.write_text(
        json.dumps({"validation_status": "validated", "sha256": "abc"}) + "\n",
        encoding="utf-8",
    )
    assert collection_version(path, 1) != collection_version(path, 2)


def test_resilient_redis_degrades(monkeypatch):
    client = ResilientRedis("redis://localhost:6379/0")

    class Broken:
        def ping(self):
            raise redis.RedisError("offline")

        def get(self, key):
            raise redis.RedisError(key)

        def setex(self, key, ttl, value):
            raise redis.RedisError(key)

        def delete(self, key):
            raise redis.RedisError(key)

    monkeypatch.setattr(client, "client", Broken())
    assert not client.ping()
    assert client.get("x") is None
    assert not client.setex("x", 1, "v")
    assert not client.delete("x")
    assert "unavailable" in client.warning.lower()
