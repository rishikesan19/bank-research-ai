"""Discover, validate, identify, and safely normalise annual-report PDFs."""

from __future__ import annotations

import csv
import hashlib
import re
import shutil
from collections.abc import Iterable
from pathlib import Path

import fitz
import yaml

from bank_research_ai.models import DocumentRecord

YEAR_RE = re.compile(r"\b(2023|2024|2025)\b")
CURRENCY_RE = re.compile(r"(?:currency|presented|reported|denominated).{0,50}\b(GBP|USD)\b", re.I)
FIELDNAMES = list(DocumentRecord.model_fields)


def sha256_file(path: Path, block_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(block_size), b""):
            digest.update(block)
    return digest.hexdigest()


def load_companies(path: Path = Path("config/companies.yaml")) -> dict[str, dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["companies"]


def _pdf_preview(path: Path, pages: int = 6) -> tuple[str, int]:
    with fitz.open(path) as pdf:
        if not pdf.is_pdf or pdf.page_count < 1:
            raise ValueError("File is not a readable, non-empty PDF")
        text = "\n".join(pdf[index].get_text("text") for index in range(min(pages, pdf.page_count)))
        return text, pdf.page_count


def detect_company(
    filename: str, preview_text: str, companies: dict[str, dict]
) -> tuple[str | None, float, str]:
    filename_l = filename.lower()
    text_l = preview_text.lower()
    best: tuple[str | None, float, str] = (None, 0, "No supported company found")
    for slug, cfg in companies.items():
        canonical_aliases = [alias.lower() for alias in cfg["aliases"] if alias.lower() != "hdfc"]
        content_hit = any(alias in text_l for alias in canonical_aliases)
        filename_hit = any(alias in filename_l for alias in canonical_aliases)
        if slug == "hsbc" and "hdfc" in filename_l:
            if content_hit:
                candidate = (slug, 0.98, "Misnamed HDFC file verified as HSBC from PDF content")
            else:
                candidate = (None, 0, "Filename contains HDFC but PDF content does not verify HSBC")
        elif content_hit and filename_hit:
            candidate = (slug, 0.99, "Company matched filename and PDF content")
        elif content_hit:
            candidate = (slug, 0.92, "Company verified from PDF content")
        elif filename_hit:
            candidate = (slug, 0.55, "Company matched filename only")
        else:
            continue
        if candidate[1] > best[1]:
            best = candidate
    return best


def detect_year(filename: str, preview_text: str) -> tuple[int | None, float, str]:
    filename_years = set(YEAR_RE.findall(filename))
    preview_normalised = re.sub(r"\s+", " ", preview_text[:20000])
    header_matches = re.findall(
        r"(?:\b(2023|2024|2025)\b.{0,25}\bannual report\b|"
        r"\bannual report(?: and accounts)?\b.{0,25}\b(2023|2024|2025)\b)",
        preview_normalised[:5000],
        re.I,
    )
    header_years = [left or right for left, right in header_matches]
    if header_years:
        year = max(set(header_years), key=header_years.count)
        note = "Year verified from prominent annual-report heading"
        if filename_years and year not in filename_years:
            note += "; filename year conflicts with PDF content"
        return int(year), 0.99, note
    content_years = set(YEAR_RE.findall(preview_text[:20000]))
    shared = filename_years & content_years
    if len(shared) == 1:
        return int(shared.pop()), 0.99, "Year matched filename and PDF content"
    annual_matches = re.findall(
        r"(?:annual report|year ended)[\s\S]{0,80}\b(2023|2024|2025)\b",
        preview_text,
        re.I,
    )
    if annual_matches:
        year = max(set(annual_matches), key=annual_matches.count)
        return int(year), 0.94, "Year verified from annual-report text"
    if len(filename_years) == 1:
        return int(filename_years.pop()), 0.65, "Year matched filename only"
    return None, 0, "Could not uniquely detect report year"


def detect_currency(preview_text: str) -> str | None:
    match = CURRENCY_RE.search(preview_text[:30000])
    return match.group(1).upper() if match else None


def discover_documents(
    raw_dir: Path = Path("data/raw"),
    normalised_dir: Path = Path("data/normalised"),
    metadata_dir: Path = Path("data/metadata"),
    *,
    dry_run: bool = False,
) -> list[DocumentRecord]:
    companies = load_companies()
    pdfs = sorted(raw_dir.rglob("*.pdf")) if raw_dir.exists() else []
    records: list[DocumentRecord] = []
    hashes: dict[str, str] = {}

    for index, path in enumerate(pdfs, 1):
        notes: list[str] = []
        digest: str | None = None
        page_count: int | None = None
        company_slug: str | None = None
        year: int | None = None
        company_confidence = year_confidence = 0.0
        normalised_path: Path | None = None
        status = "invalid"
        duplicate_of = None
        preview = ""
        try:
            with path.open("rb") as stream:
                header = stream.read(5)
            if path.suffix.lower() != ".pdf" or path.stat().st_size < 5 or header != b"%PDF-":
                raise ValueError("Invalid PDF header")
            preview, page_count = _pdf_preview(path)
            digest = sha256_file(path)
            duplicate_of = hashes.get(digest)
            company_slug, company_confidence, company_note = detect_company(
                path.name, preview, companies
            )
            year, year_confidence, year_note = detect_year(path.name, preview)
            notes.extend([company_note, year_note])
            if duplicate_of:
                status = "duplicate"
                notes.append(f"Exact duplicate of {duplicate_of}")
            elif company_slug and year and company_confidence >= 0.8 and year_confidence >= 0.8:
                status = "validated"
                cfg = companies[company_slug]
                normalised_path = (
                    normalised_dir
                    / company_slug
                    / str(year)
                    / f"{company_slug}_{year}_annual_report.pdf"
                )
                if not dry_run:
                    normalised_path.parent.mkdir(parents=True, exist_ok=True)
                    if normalised_path.exists() and sha256_file(normalised_path) != digest:
                        status = "conflict"
                        notes.append(
                            "Normalised target exists with different content; original preserved"
                        )
                        normalised_path = None
                    elif not normalised_path.exists():
                        shutil.copy2(path, normalised_path)
            else:
                status = "unverified"
                notes.append("Not copied: company and year require reasonable content confidence")
            if digest and not duplicate_of:
                hashes[digest] = f"doc-{digest[:16]}"
        except Exception as exc:
            notes.append(f"{type(exc).__name__}: {exc}")

        cfg = companies.get(company_slug or "", {})
        document_id = f"doc-{digest[:16]}" if digest else f"invalid-{index:04d}"
        records.append(
            DocumentRecord(
                document_id=document_id,
                company=cfg.get("name"),
                company_slug=company_slug,
                report_year=year,
                expected_primary_currency=cfg.get("expected_primary_currency"),
                detected_primary_currency=detect_currency(preview),
                original_file_name=path.name,
                original_file_path=str(path),
                normalised_file_path=str(normalised_path) if normalised_path else None,
                file_size_bytes=path.stat().st_size,
                page_count=page_count,
                sha256=digest,
                validation_status=status,
                detected_company_confidence=company_confidence,
                detected_year_confidence=year_confidence,
                duplicate_of=duplicate_of,
                notes="; ".join(notes),
            )
        )
    write_registry(records, metadata_dir, discovered=len(pdfs), dry_run=dry_run)
    return records


def write_registry(
    records: Iterable[DocumentRecord], metadata_dir: Path, *, discovered: int, dry_run: bool
) -> None:
    metadata_dir.mkdir(parents=True, exist_ok=True)
    materialised = list(records)
    with (metadata_dir / "documents.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDNAMES)
        writer.writeheader()
        for record in materialised:
            writer.writerow(record.model_dump())
    with (metadata_dir / "documents.jsonl").open("w", encoding="utf-8") as stream:
        for record in materialised:
            stream.write(record.model_dump_json() + "\n")
    counts: dict[str, int] = {}
    for record in materialised:
        counts[record.validation_status] = counts.get(record.validation_status, 0) + 1
    lines = [
        "# Document Validation Report",
        "",
        f"- PDFs discovered: {discovered}",
        f"- Dry run: {str(dry_run).lower()}",
        *[f"- {status.title()}: {count}" for status, count in sorted(counts.items())],
        "",
        "Original files are never modified. Only content-verified company/year matches are copied.",
        "",
        "| File | Company | Year | Status | Pages | Notes |",
        "|---|---|---:|---|---:|---|",
    ]
    for record in materialised:
        notes = record.notes.replace("|", "\\|")
        lines.append(
            f"| {record.original_file_name} | {record.company or ''} | "
            f"{record.report_year or ''} | {record.validation_status} | "
            f"{record.page_count or ''} | {notes} |"
        )
    (metadata_dir / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def load_registry(path: Path = Path("data/metadata/documents.jsonl")) -> list[DocumentRecord]:
    if not path.exists():
        return []
    return [
        DocumentRecord.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
