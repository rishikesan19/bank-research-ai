"""One-shot Docling worker so native memory is reclaimed after every page batch."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from bank_research_ai.ingestion.docling_parser import parse_with_docling


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: docling_worker INPUT_PDF OUTPUT_JSON", file=sys.stderr)
        return 2
    input_pdf = Path(sys.argv[1])
    output_json = Path(sys.argv[2])
    parsed = parse_with_docling(input_pdf)
    output_json.write_text(
        json.dumps({"tables": parsed.get("tables", [])}, ensure_ascii=False),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
