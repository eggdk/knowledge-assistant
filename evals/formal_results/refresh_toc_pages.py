"""Refresh a report's TOC page map from a rendered PDF.

Usage:
    python refresh_toc_pages.py docs/report.md docs/report.pdf toc.json

It reads the H1/H2 headings from Markdown and locates their first body-page
occurrence in the PDF (pages after the table of contents).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pypdf import PdfReader


def norm(text: str) -> str:
    return re.sub(r"\s+", "", text.replace("**", "").replace("`", ""))


def headings(md: Path) -> list[str]:
    out = []
    fenced = False
    for line in md.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        m = re.match(r"^(#{1,2})\s+(.+?)\s*$", line)
        if m:
            out.append(m.group(2).replace("**", "").replace("`", "").strip())
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("md", type=Path)
    ap.add_argument("pdf", type=Path)
    ap.add_argument("toc", type=Path)
    args = ap.parse_args()
    pdf = PdfReader(args.pdf)
    pages = [norm(p.extract_text() or "") for p in pdf.pages]
    result = {}
    for title in headings(args.md):
        target = norm(title)
        page = next((i + 1 for i in range(2, len(pages)) if target in pages[i]), None)
        if page is None:
            raise SystemExit(f"heading not found in PDF: {title}")
        result[title] = page
    args.toc.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(args.toc.name, "→", len(result), "headings; pages", sorted(set(result.values())))


if __name__ == "__main__":
    main()
