"""Operational CLI for validation, ingestion, services, queries, and evaluation."""

from __future__ import annotations

import json
from typing import Annotated

import typer

from bank_research_ai.config import get_settings
from bank_research_ai.document_registry import discover_documents

app = typer.Typer(no_args_is_help=True, help="BankResearch AI operations")


@app.command("validate-documents")
def validate_documents(dry_run: bool = False):
    """Discover, validate, and normalise PDFs without modifying originals."""
    settings = get_settings()
    records = discover_documents(
        settings.raw_dir,
        settings.data_dir / "normalised",
        settings.metadata_dir,
        dry_run=dry_run,
    )
    typer.echo(
        json.dumps(
            {
                "discovered": len(records),
                "validated": sum(r.validation_status == "validated" for r in records),
                "duplicates": sum(r.validation_status == "duplicate" for r in records),
            },
            indent=2,
        )
    )


@app.command("parse-documents")
def parse_command(
    company: Annotated[list[str] | None, typer.Option()] = None,
    year: Annotated[list[int] | None, typer.Option()] = None,
    force: bool = False,
    limit: int | None = None,
):
    """Parse validated PDFs locally with memory-bounded Docling batches."""
    from bank_research_ai.ingestion.pipeline import parse_documents

    settings = get_settings()
    result = parse_documents(
        settings,
        companies=set(company or []),
        years=set(year or []),
        force=force,
        limit=limit,
    )
    typer.echo(json.dumps(result, indent=2))


@app.command("create-collection")
def create_collection_command():
    """Detect embedding dimension and safely create the Qdrant collection."""
    from bank_research_ai.embeddings.bedrock_embeddings import RetryingBedrockEmbeddings
    from bank_research_ai.vectorstore.collections import create_collection

    settings = get_settings()
    embeddings = RetryingBedrockEmbeddings(settings)
    created = create_collection(settings, embeddings.dimension())
    typer.echo(json.dumps({"created": created, "collection": settings.qdrant_collection}))


@app.command("ingest")
def ingest(
    resume: bool = True,
    force: bool = False,
    limit: int | None = None,
):
    """Embed parsed chunks and insert only missing stable chunk IDs."""
    del resume  # Stable-ID existence checks are always applied.
    if force:
        typer.echo("--force does not destroy or overwrite an existing collection.")
    from bank_research_ai.embeddings.bedrock_embeddings import RetryingBedrockEmbeddings
    from bank_research_ai.vectorstore.qdrant_store import ingest_chunks

    settings = get_settings()
    result = ingest_chunks(settings, RetryingBedrockEmbeddings(settings), limit=limit)
    typer.echo(json.dumps(result, indent=2))


@app.command("collection-status")
def collection_status_command():
    from bank_research_ai.vectorstore.collections import collection_status

    typer.echo(json.dumps(collection_status(get_settings()), indent=2))


@app.command("clear-collection")
def clear_collection_command(confirm: bool = False):
    """Explicitly delete the Qdrant collection."""
    if not confirm:
        raise typer.BadParameter("Pass --confirm to delete the collection")
    from bank_research_ai.vectorstore.collections import clear_collection

    clear_collection(get_settings())
    typer.echo("Collection deleted.")


@app.command("check-bedrock")
def check_bedrock():
    from bank_research_ai.generation.bedrock_chat import check_connectivity

    result = check_connectivity(get_settings())
    typer.echo(json.dumps(result, indent=2, default=str))
    if not result["ok"]:
        raise typer.Exit(1)


@app.command("ask")
def ask(
    question: str,
    company: Annotated[list[str] | None, typer.Option()] = None,
    year: Annotated[list[int] | None, typer.Option()] = None,
):
    from bank_research_ai.api.dependencies import get_runtime

    runtime = get_runtime()
    workflow = runtime.initialise_rag()
    result = workflow.invoke(
        {
            "question": question,
            "selected_companies": company or [],
            "selected_years": year or [],
            "retry_count": 0,
            "warnings": [],
        }
    )
    typer.echo(result["generated_answer"])


@app.command("evaluate")
def evaluate(limit: int | None = None):
    from bank_research_ai.evaluation.runner import run_evaluation

    typer.echo(json.dumps(run_evaluation(limit=limit, dry_run=True), indent=2))


@app.command("run-all")
def run_all(dry_run: bool = False, limit: int | None = None):
    validate_documents(dry_run=dry_run)
    if dry_run:
        return
    parse_command(company=None, year=None, force=False, limit=limit)
    typer.echo("Parsing complete. Run create-collection and ingest when Bedrock is configured.")


def main():
    app()


if __name__ == "__main__":
    main()
