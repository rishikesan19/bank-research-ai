"""Preserve table headers/rows in both Markdown and structured form."""

from __future__ import annotations

import re


def parse_markdown_tables(markdown: str) -> list[dict]:
    tables = []
    blocks = re.findall(r"((?:^\|.*\|\s*$\n?){2,})", markdown, flags=re.MULTILINE)
    for index, block in enumerate(blocks):
        lines = [line.strip() for line in block.strip().splitlines()]
        if len(lines) < 2:
            continue
        rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in lines]
        separator = rows[1]
        if not all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in separator):
            continue
        headers = rows[0]
        tables.append(
            {
                "table_index": index,
                "title": f"Table {index + 1}",
                "headers": headers,
                "rows": [dict(zip(headers, row, strict=False)) for row in rows[2:]],
                "markdown": block.strip(),
            }
        )
    return tables
