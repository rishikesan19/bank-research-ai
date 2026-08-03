"""Memory-bounded Docling adapter for large annual-report PDFs."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import fitz

from bank_research_ai.config import Settings
from bank_research_ai.ingestion.pymupdf_parser import parse_with_pymupdf


def parse_with_batched_docling(path: Path, settings: Settings) -> dict:
    """Extract reliable page text locally and enrich it with isolated Docling table batches."""
    parsed = parse_with_pymupdf(path)
    parsed["parser"] = "docling-batched+pymupdf"
    parsed["tables"] = []
    parsed["errors"] = []

    total_pages = len(parsed["pages"])
    batch_size = settings.docling_batch_pages
    with tempfile.TemporaryDirectory(prefix="bank-research-ai-docling-") as temporary:
        work = Path(temporary)
        with fitz.open(path) as source:
            for batch_index, start in enumerate(range(0, total_pages, batch_size), start=1):
                end = min(start + batch_size, total_pages)
                batch_pdf = work / f"batch-{batch_index:04d}.pdf"
                batch_json = work / f"batch-{batch_index:04d}.json"
                batch = fitz.open()
                batch.insert_pdf(source, from_page=start, to_page=end - 1)
                batch.save(batch_pdf, garbage=4, deflate=True)
                batch.close()

                print(
                    f"Docling batch {batch_index}: pages {start + 1}-{end} of {total_pages}",
                    flush=True,
                )
                result = _run_batch(
                    batch_pdf,
                    batch_json,
                    timeout_seconds=settings.docling_batch_timeout_seconds,
                )
                if result.returncode != 0 or not batch_json.exists():
                    detail = (result.stderr or result.stdout or "native worker failed").strip()
                    parsed["errors"].append(
                        f"Docling pages {start + 1}-{end} failed; "
                        f"PyMuPDF text retained: {detail[-1000:]}"
                    )
                    continue

                payload = json.loads(batch_json.read_text("utf-8"))
                for table in payload.get("tables", []):
                    local_page = max(1, int(table.get("page", 1)))
                    table["page"] = start + local_page
                    table["table_index"] = len(parsed["tables"])
                    parsed["tables"].append(table)
                    page_index = min(table["page"] - 1, total_pages - 1)
                    parsed["pages"][page_index]["tables"].append(table)
                    markdown = table.get("markdown", "")
                    if markdown and markdown not in parsed["pages"][page_index]["text"]:
                        parsed["pages"][page_index]["text"] += "\n\n" + markdown

    parsed["markdown"] = "\n\n".join(
        f"<!-- Page {page['page']} -->\n\n{page['text']}" for page in parsed["pages"]
    )
    return parsed


def _run_batch(batch_pdf: Path, output_json: Path, *, timeout_seconds: int):
    environment = os.environ.copy()
    environment.setdefault("OMP_NUM_THREADS", "2")
    environment.setdefault("MKL_NUM_THREADS", "2")
    environment.setdefault("TOKENIZERS_PARALLELISM", "false")
    command = [
        sys.executable,
        "-m",
        "bank_research_ai.ingestion.docling_worker",
        str(batch_pdf),
        str(output_json),
    ]
    try:
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env=environment,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        return subprocess.CompletedProcess(
            command,
            returncode=124,
            stdout=exc.stdout or "",
            stderr=f"worker exceeded {timeout_seconds} seconds",
        )


def parse_with_docling(path: Path) -> dict:
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    # Annual reports contain many high-resolution, table-heavy pages. Keep every
    # model stage serial and CPU-only so native inference cannot build large
    # multi-page tensors or contend with an integrated GPU's shared memory.
    options = PdfPipelineOptions(
        do_ocr=False,
        do_table_structure=True,
        ocr_batch_size=1,
        layout_batch_size=1,
        table_batch_size=1,
        accelerator_options=AcceleratorOptions(
            num_threads=2,
            device=AcceleratorDevice.CPU,
        ),
    )
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )
    result = converter.convert(path)
    document = result.document
    markdown = document.export_to_markdown()
    tables = []
    for index, table in enumerate(document.tables):
        provenance = getattr(table, "prov", [])
        page = int(provenance[0].page_no) if provenance else 1
        dataframe = table.export_to_dataframe(doc=document)
        tables.append(
            {
                "table_index": index,
                "page": page,
                "title": f"Table {index + 1}",
                "headers": [str(column) for column in dataframe.columns],
                "rows": dataframe.fillna("").astype(str).to_dict(orient="records"),
                "markdown": table.export_to_markdown(doc=document),
            }
        )
    pages = []
    for page_no, text in _split_markdown_pages(markdown):
        pages.append({"page": page_no, "text": text, "tables": [], "headings": []})
    return {
        "parser": "docling",
        "pages": pages,
        "tables": tables,
        "markdown": markdown,
        "errors": [],
    }


def _split_markdown_pages(markdown: str) -> list[tuple[int, str]]:
    # Docling APIs differ; retain useful output when page provenance is absent.
    return [(1, markdown)]
