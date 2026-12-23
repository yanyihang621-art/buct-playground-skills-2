"""Build a searchable text-layer index for a research PDF and optionally render selected pages."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import pymupdf

from staging import staging_dir


LABEL = re.compile(
    r"^\s*(?:fig(?:ure)?\.?|table|scheme|图|表)\s*(?:S\s*)?\d+[a-z]?(?![a-z0-9])",
    re.IGNORECASE,
)


def index_paper(pdf, output, render_pages):
    if output.exists():
        raise FileExistsError(f"choose a new index directory: {output}")
    with staging_dir(output.parent) as workspace:
        ready_dir = workspace / "ready"
        ready_dir.mkdir()
        pdf_bytes = pdf.read_bytes()
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
            if not document.is_pdf:
                raise ValueError("the source is not a PDF")
            if document.needs_pass:
                raise ValueError("PDF requires a password; use an authorized unlocked copy")
            if any(page_no < 1 or page_no > len(document) for page_no in render_pages):
                raise ValueError(f"requested preview page outside 1–{len(document)}")

            page_entries = []
            for page_no, page in enumerate(document, 1):
                page_text = page.get_text(sort=True)
                text_name = f"page-{page_no:03d}.txt"
                (ready_dir / text_name).write_text(page_text, encoding="utf-8")
                entry = {
                    "pdf_page": page_no,
                    "pdf_label": page.get_label() or None,
                    "width_pt": page.rect.width,
                    "height_pt": page.rect.height,
                    "text_file": text_name,
                    "text_layer": "present" if page_text.strip() else "empty",
                    "candidate_labels": [line.strip() for line in page_text.splitlines() if LABEL.match(line)],
                }
                if page_no in render_pages:
                    preview_name = f"page-{page_no:03d}.png"
                    page.get_pixmap(dpi=150, alpha=False).save(ready_dir / preview_name)
                    entry["preview"] = preview_name
                page_entries.append(entry)

        payload = {"source": str(pdf.resolve()), "sha256": hashlib.sha256(pdf_bytes).hexdigest(), "pages": page_entries}
        (ready_dir / "paper.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        ready_dir.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--render-page", type=int, action="append", default=[], help="one-based PDF page number; repeat as needed")
    args = parser.parse_args()
    index_paper(args.pdf, args.out, set(args.render_page))
    print(args.out / "paper.json")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(f"{type(exc).__name__}: {exc}")
