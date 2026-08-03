"""Heading-aware narrative and atomic table chunking."""

from __future__ import annotations

import hashlib
import re
import uuid

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from bank_research_ai.ingestion.metadata_extractor import (
    extract_currency,
    extract_unit,
    infer_section,
)
from bank_research_ai.ingestion.table_processor import parse_markdown_tables
from bank_research_ai.models import DocumentRecord


def stable_chunk_id(
    document_sha256: str, page: int, section: str, chunk_index: int, text: str
) -> str:
    text_hash = hashlib.sha256(text.strip().encode("utf-8")).hexdigest()
    material = f"{document_sha256}|{page}|{section}|{chunk_index}|{text_hash}"
    digest = hashlib.sha256(material.encode()).hexdigest()
    # Qdrant accepts UUID strings (or integers) as point IDs.
    return str(uuid.UUID(digest[:32]))


def chunk_parsed_document(
    parsed: dict,
    record: DocumentRecord,
    *,
    chunk_size: int = 700,
    chunk_overlap: int = 100,
) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " "],
        length_function=_token_count,
    )
    documents: list[Document] = []
    chunk_index = 0
    for page in parsed.get("pages", []):
        page_no = int(page["page"])
        text = page.get("text", "").strip()
        if not text:
            continue
        section = infer_section(text)
        tables = parse_markdown_tables(text)
        table_markdown = {table["markdown"] for table in tables}
        narrative = text
        for markdown in table_markdown:
            narrative = narrative.replace(markdown, "")
        for part in splitter.split_text(narrative):
            if len(part.strip()) < 20:
                continue
            documents.append(_document(part, record, page_no, section, chunk_index, "narrative"))
            chunk_index += 1
        for table in tables:
            documents.append(
                _document(
                    table["markdown"],
                    record,
                    page_no,
                    section,
                    chunk_index,
                    "table",
                    table["title"],
                )
            )
            chunk_index += 1
    return documents


def _token_count(text: str) -> int:
    """Deterministic offline token approximation (words plus punctuation)."""
    return len(re.findall(r"\w+|[^\w\s]", text, re.UNICODE))


def _document(
    text: str,
    record: DocumentRecord,
    page: int,
    section: str,
    index: int,
    content_type: str,
    table_title: str | None = None,
) -> Document:
    chunk_id = stable_chunk_id(record.sha256 or "", page, section, index, text)
    return Document(
        page_content=text.strip(),
        id=chunk_id,
        metadata={
            "chunk_id": chunk_id,
            "document_id": record.document_id,
            "company": record.company,
            "company_slug": record.company_slug,
            "report_year": record.report_year,
            "page_start": page,
            "page_end": page,
            "section": section,
            "parent_id": f"{record.document_id}:p{page}",
            "content_type": content_type,
            "table_title": table_title,
            "currency": extract_currency(text),
            "unit": extract_unit(text),
            "source_file": record.original_file_name,
            "source_path": record.normalised_file_path,
            "document_sha256": record.sha256,
            "chunk_index": index,
        },
    )
