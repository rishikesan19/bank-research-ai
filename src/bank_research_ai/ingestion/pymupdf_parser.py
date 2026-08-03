"""Reliable page-oriented fallback PDF parser."""

from pathlib import Path

import fitz


def parse_with_pymupdf(path: Path) -> dict:
    pages = []
    with fitz.open(path) as pdf:
        for index, page in enumerate(pdf):
            pages.append(
                {
                    "page": index + 1,
                    "text": page.get_text("text").strip(),
                    "tables": [],
                    "headings": [],
                }
            )
    return {"parser": "pymupdf", "pages": pages, "errors": []}
