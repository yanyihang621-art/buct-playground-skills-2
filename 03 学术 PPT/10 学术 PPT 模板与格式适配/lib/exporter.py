"""LibreOffice/Poppler export pipeline and per-page preview validation."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .caseio import write_json
from .sources import run_command


def export_deck(deck_path: str | Path, out_dir: str | Path) -> dict[str, Any]:
    deck_file = Path(deck_path)
    output_dir = Path(out_dir)
    report: dict[str, Any] = {"events": [], "pdf": None, "previews": [], "fonts": [],
                             "page_count": 0, "errors": [], "pdf_text_pages": [], "pdf_visible_text_pages": [],
                             "deck_sha256": hashlib.sha256(deck_file.read_bytes()).hexdigest() if deck_file.is_file() else None}
    office_bin = shutil.which("libreoffice") or shutil.which("soffice")
    if not office_bin:
        report["errors"].append("LibreOffice/soffice unavailable; no PDF or fake preview was generated")
    else:
        pdf_file = output_dir / (deck_file.stem + ".pdf")
        if pdf_file.is_file():
            pdf_file.unlink()
        with tempfile.TemporaryDirectory(prefix="ppt-lo-profile-") as profile_dir:
            profile_uri = Path(profile_dir).resolve().as_uri()
            convert_cmd = [office_bin, "--headless", "-env:UserInstallation=" + profile_uri, "--convert-to", "pdf", "--outdir", str(output_dir), str(deck_file)]
            cmd_res = run_command(convert_cmd, timeout=120)
            report["events"].append({"stage": "pptx-to-pdf", "returncode": cmd_res["returncode"], "duration_sec": cmd_res["duration_sec"], "stderr": cmd_res["stderr"][-2000:], "stdout": cmd_res["stdout"][-1000:]})
        pdf_file = output_dir / (deck_file.stem + ".pdf")
        if cmd_res["returncode"] != 0 or not pdf_file.is_file() or pdf_file.stat().st_size < 500:
            report["errors"].append("LibreOffice did not produce a valid deck.pdf")
        else:
            report["pdf"] = pdf_file.name
    if report["pdf"]:
        pdf_file = output_dir / report["pdf"]
        if shutil.which("pdfinfo"):
            cmd_res = run_command(["pdfinfo", str(pdf_file)], timeout=30)
            report["events"].append({"stage": "pdfinfo", "returncode": cmd_res["returncode"], "duration_sec": cmd_res["duration_sec"], "stderr": cmd_res["stderr"][-1000:]})
            pages_match = re.search(r"^Pages:\s+(\d+)", cmd_res["stdout"], re.MULTILINE)
            if pages_match:
                report["page_count"] = int(pages_match.group(1))
            size_match = re.search(r"^Page size:\s+([^\n]+)", cmd_res["stdout"], re.MULTILINE)
            if size_match:
                report["page_size"] = size_match.group(1).strip()
        if shutil.which("pdffonts"):
            cmd_res = run_command(["pdffonts", str(pdf_file)], timeout=30)
            report["events"].append({"stage": "pdffonts", "returncode": cmd_res["returncode"], "duration_sec": cmd_res["duration_sec"], "stderr": cmd_res["stderr"][-1000:]})
            font_lines = [line for line in cmd_res["stdout"].splitlines() if line.strip()]
            report["fonts"] = font_lines[:100]
            report["font_embedding_checked"] = cmd_res["returncode"] == 0
        if shutil.which("pdftotext"):
            text_res = run_command(["pdftotext", "-layout", str(pdf_file), "-"], timeout=30)
            report["events"].append({"stage": "pdf-text-roundtrip", "returncode": text_res["returncode"],
                                     "duration_sec": text_res["duration_sec"], "stderr": text_res["stderr"][-1000:]})
            if text_res["returncode"] == 0:
                report["pdf_text_pages"] = text_res["stdout"].split("\f")
                if report["pdf_text_pages"] and not report["pdf_text_pages"][-1].strip():
                    report["pdf_text_pages"].pop()
        if shutil.which("pdftohtml"):
            visible_res = run_command(["pdftohtml", "-xml", "-stdout", str(pdf_file)], timeout=30)
            report["events"].append({"stage": "pdf-visible-text", "returncode": visible_res["returncode"],
                                     "duration_sec": visible_res["duration_sec"], "stderr": visible_res["stderr"][-1000:]})
            if visible_res["returncode"] == 0:
                try:
                    visible_root = ET.fromstring(visible_res["stdout"])
                    report["pdf_visible_text_pages"] = ["\n".join("".join(node.itertext()) for node in page.findall("text"))
                                                       for page in visible_root.findall("page")]
                except ET.ParseError as exc:
                    report["errors"].append({"stage": "pdf-visible-text", "message": str(exc)})
        ppm_bin = shutil.which("pdftoppm")
        if not ppm_bin:
            report["errors"].append("pdftoppm unavailable; real PDF retained but per-page PNG previews were not generated")
        else:
            # Clear earlier generated page-N.png files before rendering so stale
            # previews cannot leak into the current numbering sequence.
            for stale_png in output_dir.iterdir():
                if stale_png.is_file() and re.fullmatch(r"page-\d+\.png", stale_png.name):
                    stale_png.unlink()
            with tempfile.TemporaryDirectory(prefix="ppt-page-renders-") as render_tmp:
                cmd_res = run_command([ppm_bin, "-png", "-r", "110", str(pdf_file), str(Path(render_tmp) / "page")], timeout=150)
                rendered_files = sorted(Path(render_tmp).glob("page-*.png"), key=lambda path: int(re.search(r"(\d+)$", path.stem).group(1)) if re.search(r"(\d+)$", path.stem) else 0)
                if cmd_res["returncode"] == 0:
                    for page_idx, src_png in enumerate(rendered_files, 1):
                        dst_png = output_dir / ("page-%02d.png" % page_idx)
                        shutil.copyfile(src_png, dst_png)
                        report["previews"].append({"file": dst_png.name, "bytes": dst_png.stat().st_size, "dimensions": png_dimensions(dst_png)})
            report["events"].append({"stage": "pdf-to-png", "returncode": cmd_res["returncode"], "duration_sec": cmd_res["duration_sec"], "stderr": cmd_res["stderr"][-2000:]})
            if cmd_res["returncode"] != 0 or not report["previews"]:
                report["errors"].append("pdftoppm did not produce page previews")
    write_json(output_dir / "export_report.json", report)
    return report


def png_dimensions(path: str | Path) -> list[int] | None:
    try:
        with open(path, "rb") as handle:
            header = handle.read(24)
        if header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR":
            return [int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")]
    except OSError:
        pass
    return None
