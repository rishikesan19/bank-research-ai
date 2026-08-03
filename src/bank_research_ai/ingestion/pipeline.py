"""Resumable parse/chunk pipeline with inspectable artifacts."""

from __future__ import annotations

import json
from pathlib import Path

from bank_research_ai.config import Settings
from bank_research_ai.document_registry import load_registry
from bank_research_ai.ingestion.chunker import chunk_parsed_document
from bank_research_ai.ingestion.parser import parse_pdf


def parse_documents(
    settings: Settings,
    *,
    companies: set[str] | None = None,
    years: set[int] | None = None,
    force: bool = False,
    limit: int | None = None,
) -> dict[str, int]:
    counts = {"documents": 0, "chunks": 0, "errors": 0}
    records = [
        record
        for record in load_registry(settings.metadata_dir / "documents.jsonl")
        if record.validation_status == "validated"
        and record.normalised_file_path
        and (not companies or record.company_slug in companies)
        and (not years or record.report_year in years)
    ]
    if limit:
        records = records[:limit]
    for record in records:
        output = settings.parsed_dir / str(record.company_slug) / str(record.report_year)
        parsed_json = output / "document.json"
        chunks_jsonl = output / "chunks.jsonl"
        if parsed_json.exists() and chunks_jsonl.exists() and not force:
            counts["documents"] += 1
            counts["chunks"] += sum(
                1 for line in chunks_jsonl.read_text("utf-8").splitlines() if line
            )
            print(
                f"Skipping completed report: {record.company_slug} {record.report_year}",
                flush=True,
            )
            continue
        output.mkdir(parents=True, exist_ok=True)
        try:
            print(
                f"Parsing report: {record.company_slug} {record.report_year}",
                flush=True,
            )
            parsed = parse_pdf(Path(record.normalised_file_path), settings)
            chunks = chunk_parsed_document(
                parsed,
                record,
                chunk_size=settings.chunk_size_tokens,
                chunk_overlap=settings.chunk_overlap_tokens,
            )
            parsed_json.write_text(json.dumps(parsed, indent=2, ensure_ascii=False), "utf-8")
            markdown = parsed.get("markdown") or "\n\n".join(
                f"<!-- Page {p['page']} -->\n\n{p['text']}" for p in parsed["pages"]
            )
            (output / "document.md").write_text(markdown, "utf-8")
            tables = [table for page in parsed["pages"] for table in page.get("tables", [])]
            (output / "tables.json").write_text(json.dumps(tables, indent=2), "utf-8")
            (output / "parsing_metadata.json").write_text(
                json.dumps(
                    {
                        "document_id": record.document_id,
                        "parser": parsed["parser"],
                        "page_count": len(parsed["pages"]),
                        "chunk_count": len(chunks),
                    },
                    indent=2,
                ),
                "utf-8",
            )
            (output / "parsing_errors.json").write_text(
                json.dumps(parsed.get("errors", []), indent=2), "utf-8"
            )
            with chunks_jsonl.open("w", encoding="utf-8") as stream:
                for chunk in chunks:
                    stream.write(
                        json.dumps(
                            {"page_content": chunk.page_content, "metadata": chunk.metadata},
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
            counts["documents"] += 1
            counts["chunks"] += len(chunks)
            counts["errors"] += len(parsed.get("errors", []))
            print(
                f"Completed report: {record.company_slug} {record.report_year} "
                f"({len(chunks)} chunks, {len(parsed.get('errors', []))} batch warnings)",
                flush=True,
            )
        except Exception as exc:
            output.mkdir(parents=True, exist_ok=True)
            (output / "parsing_errors.json").write_text(
                json.dumps([f"{type(exc).__name__}: {exc}"], indent=2), "utf-8"
            )
            counts["errors"] += 1
    return counts
