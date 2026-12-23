"""Page-level evidence matching and numeric provenance validation."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any


def norm(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _source_entry(reference: Any, sources: list[dict[str, Any]]) -> dict[str, Any] | None:
    if isinstance(reference, dict):
        reference = reference.get("source") or reference.get("path") or reference.get("file")
    ref_str = str(reference or "")
    ref_folded = ref_str.casefold()
    for candidate in sources:
        if ref_folded and ref_folded in (candidate.get("id", "").casefold(), candidate.get("path", "").casefold(), candidate.get("name", "").casefold(), Path(candidate.get("extracted_text", "")).name.casefold()):
            return candidate
    for candidate in sources:
        if ref_folded and (ref_folded in candidate.get("path", "").casefold() or Path(candidate.get("path", "")).stem.casefold() == ref_folded):
            return candidate
    return None


def _pages(source: dict[str, Any]) -> dict[int, str]:
    try:
        raw_marked = Path(source["extracted_text"]).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return {}
    segments = re.split(r"^=== PAGE (\d+) ===\s*$", raw_marked, flags=re.MULTILINE)
    page_map = {}
    for seg_idx in range(1, len(segments) - 1, 2):
        page_map[int(segments[seg_idx])] = segments[seg_idx + 1]
    return page_map


def _number_tokens(text: str) -> list[str]:
    # Ignore alphanumeric identifiers (e.g., COVID19, 3D) while keeping decimal,
    # percentage, scientific-notation, and thousands-separated numeric values.
    num_regex = r"(?<![A-Za-z0-9_])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?%?"
    return re.findall(num_regex, text)


def _canonical_number(token: str) -> str:
    return token.replace(",", "").replace("+", "").casefold()


def _numeric_provenance(text: str, quotes: list[str]) -> dict[str, Any]:
    evidence_nums = [_canonical_number(tok) for quote in quotes for tok in _number_tokens(quote)]
    missing_nums = []
    for tok in _number_tokens(text):
        canon = _canonical_number(tok)
        if canon not in evidence_nums and canon not in missing_nums:
            missing_nums.append(canon)
    return {"result": "pass" if not missing_nums else "fail", "missing_numbers": missing_nums}


def verify_page_evidence(document: dict[str, Any], source_index: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sources = source_index.get("sources", [])
    page_cache: dict[str, dict[int, str]] = {}
    flattened: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []
    for slide_num, page in enumerate(document.get("pages", []), 1):
        ev_items = page.get("evidence", [])
        matched_quotes = []
        slide_failures = []
        if not ev_items:
            slide_failures.append("no page-level evidence")
            checks.append({"check": "slide %d evidence present" % slide_num, "result": "fail", "detail": "Add at least one exact source quote and locator"})
        for item_idx, raw_item in enumerate(ev_items, 1):
            record = dict(raw_item) if isinstance(raw_item, dict) else {"quote": str(raw_item)}
            record.update({"slide": slide_num, "page_id": page.get("id"), "claim": page.get("claim", page.get("title", ""))})
            source_info = _source_entry(record.get("source"), sources)
            quote_text = norm(record.get("quote"))
            if not quote_text:
                record["match"] = False
                slide_failures.append("evidence %d has no quote" % item_idx)
            elif source_info is None:
                record["match"] = False
                slide_failures.append("evidence %d source not found" % item_idx)
            else:
                record["source_id"] = source_info["id"]
                record["source"] = source_info["path"]
                if source_info["id"] not in page_cache:
                    page_cache[source_info["id"]] = _pages(source_info)
                source_pages = page_cache[source_info["id"]]
                locator = record.get("page", record.get("slide", record.get("row", record.get("field"))))
                if locator is None:
                    record["match"] = False
                    slide_failures.append("evidence %d lacks page/slide/row/field" % item_idx)
                else:
                    try:
                        page_num = int(record.get("page", record.get("slide", 1)))
                    except (TypeError, ValueError):
                        page_num = -1
                    page_body = norm(source_pages.get(page_num, "")) if source_pages else ""
                    if record.get("row") is not None and page_num in source_pages:
                        page_lines = source_pages[page_num].splitlines()
                        try:
                            page_body = norm(page_lines[int(record["row"]) - 1])
                        except (ValueError, TypeError, IndexError):
                            page_body = ""
                    record["match"] = bool(page_body and quote_text in page_body)
                    if not record["match"]:
                        slide_failures.append("evidence %d quote/locator mismatch" % item_idx)
                    if record["match"]:
                        matched_quotes.append(quote_text)
            flattened.append(record)
        combined_text = "\n".join([str(page.get("title", "")), str(page.get("claim", "")), str(page.get("subtitle", "")), *page.get("body", []), str(page.get("notes", ""))])
        num_check = _numeric_provenance(combined_text, matched_quotes)
        if num_check["result"] == "fail":
            slide_failures.append("numbers absent from page evidence: " + ", ".join(num_check["missing_numbers"]))
        checks.append({"check": "slide %d numeric provenance" % slide_num, "result": num_check["result"], "detail": num_check["missing_numbers"] or "Every numeric token occurs in a matched page quote"})
        checks.append({"check": "slide %d evidence quotes" % slide_num, "result": "fail" if slide_failures else "pass", "detail": slide_failures or "All quotes match the cited extracted page after whitespace normalization"})
    return flattened, checks
