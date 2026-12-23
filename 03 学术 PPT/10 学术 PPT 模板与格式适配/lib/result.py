"""Output-contract mirroring and honest result-status assembly."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .caseio import empty_for_type, expected_type, write_json


def _is_empty(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _wants_path(field: str, schema: Any) -> bool:
    desc_text = schema if isinstance(schema, str) else (schema.get("description", "") if isinstance(schema, dict) else "")
    combined = (field + " " + str(desc_text)).casefold()
    return any(term in combined for term in ("path", "file", "filename", "文件", "路径"))


def _coerce(value: Any, schema: Any, field: str) -> Any:
    schema_type = expected_type(schema) if isinstance(schema, dict) else None
    if schema_type == "string" and not isinstance(value, str):
        if isinstance(value, list) and value and all(isinstance(entry, str) for entry in value):
            return value[0] if len(value) == 1 else value
        return value
    if schema_type == "array" and not isinstance(value, list):
        return [value]
    if schema_type == "integer" and isinstance(value, (int, float, str)):
        try:
            return int(value)
        except (TypeError, ValueError):
            return value
    return value


def contract_value(field: str, schema: Any, context: dict[str, Any]) -> Any:
    if field in context.get("root", {}):
        return context["root"][field]
    folded = field.casefold().replace("-", "_")
    artifacts = context["artifacts"]
    document = context.get("document") or {}
    pages = document.get("pages", [])
    if folded in ("case_id", "caseid", "id") and ("case" in folded or folded == "case_id"):
        return context["case_id"]
    if "slide_count" in folded or "page_count" in folded or folded in ("n_slides", "num_slides"):
        return len(pages)
    if "pptx" in folded or ("editable" in folded and any(word in folded for word in ("deck", "presentation", "slide", "source"))):
        return "deck.pptx"
    if folded in ("deck", "presentation", "presentation_file", "editable_source"):
        return "deck.pptx"
    if "pdf" in folded:
        return artifacts.get("pdf") or ""
    if any(word in folded for word in ("preview", "previews", "png", "renders", "rendered_pages")):
        value: Any = artifacts.get("previews", [])
        return _coerce(value, schema, field)
    if "citation" in folded and any(word in folded for word in ("audit", "check", "validation")):
        return "citation_audit.json" if _wants_path(field, schema) else context.get("citation_audit", {})
    if "evidence" in folded or "citation" in folded or "source_mapping" in folded:
        return "evidence.json" if _wants_path(field, schema) else context.get("evidence", [])
    if any(word in folded for word in ("untouched_slides_preserved", "master_xml_preserved", "surgical_integrity", "preservation_report")):
        preservation = context.get("preservation", [])
        valid = bool(preservation) and all(item.get("preserved_xml", True) and item.get("surgical_integrity", True) for item in preservation)
        if folded.endswith("_preserved") or expected_type(schema) == "boolean":
            return valid
        return "preservation.json" if _wants_path(field, schema) else preservation
    if "geometry" in folded or "batch_consistency" in folded or "position_check" in folded:
        return "geometry_report.json" if _wants_path(field, schema) else context.get("geometry", {})
    if "layout" in folded and any(word in folded for word in ("map", "report", "inherit")):
        return "layout_map.json" if _wants_path(field, schema) else context.get("layout_map", {})
    if "template" in folded and any(word in folded for word in ("map", "inherit", "report", "integrity", "layout")):
        return "template.json" if _wants_path(field, schema) else context.get("template", {})
    if "render" in folded or "export_report" in folded:
        return "export_report.json" if _wants_path(field, schema) else context.get("render", {})
    if "timing" in folded or "duration" in folded:
        return [{"slide": index, "seconds": page.get("seconds", 0)} for index, page in enumerate(pages, 1)]
    if "page_gold" in folded:
        return "page_gold.json" if _wants_path(field, schema) else context.get("page_report", [])
    if "page_report" in folded or "page_check" in folded or "gold_standard" in folded:
        return "page_report.json" if _wants_path(field, schema) else context.get("page_report", [])
    if "outline" in folded:
        return "outline.json" if _wants_path(field, schema) else context.get("outline", [])
    if "pages" in folded or "slides" in folded:
        if "count" in folded:
            return len(pages)
        return "pages.json" if _wants_path(field, schema) else pages
    if "notes" in folded or "speaker" in folded:
        if _wants_path(field, schema):
            return "pages.json"
        value = [{"slide": index, "notes": page.get("notes", "")} for index, page in enumerate(pages, 1)]
        return _coerce(value, schema, field)
    if "independent" in folded and "audit" in folded:
        return "independent_audit.json" if _wants_path(field, schema) else context.get("independent_audit", {})
    if "visual" in folded and "review" in folded:
        return "visual_review.json" if _wants_path(field, schema) else context.get("visual_review", {})
    if "run_log" in folded or "execution_metrics" in folded:
        return "run_log.json" if _wants_path(field, schema) else context.get("run_log", {})
    if "diff" in folded:
        return "content_diff.json" if _wants_path(field, schema) else context.get("content_diff", {})
    if "change" in folded or "version" in folded or "revision" in folded:
        return "change_log.json" if _wants_path(field, schema) else context.get("change_log", [])
    if "verification" in folded or "validation" in folded or "checks" in folded:
        return "verification.json" if _wants_path(field, schema) else context.get("verification", [])
    if "missing" in folded:
        return context.get("missing_information", [])
    if "uncertainty" in folded or "limitations" in folded:
        return context.get("uncertainty", [])
    if "status" in folded:
        return context.get("case_status", "incomplete")
    if "source" in folded and _wants_path(field, schema):
        return "source_index.json"
    if "source" in folded:
        return context.get("source_index", {})
    if "artifact" in folded or "export" in folded:
        return artifacts
    return empty_for_type(schema)


def initial_result(case_data: dict[str, Any], out_dir: str | Path) -> dict[str, Any]:
    missing_items = list(case_data.get("missing_information", []))
    skeleton: dict[str, Any] = {
        "case_id": case_data.get("case_id", "unknown"),
        "parse": case_data.get("parse", {"status": "failed", "notes": ["case not loaded"]}),
        "case_status": "blocked" if missing_items else "incomplete",
        "artifact": {"editable_source": "deck.pptx", "exports": [], "preview": None},
        "evidence": [], "verification": [{"check": "skeleton saved before rendering", "result": "pass"}],
        "page_report": [], "preservation": [], "citation_audit": {}, "input_provenance": [],
        "change_log": [], "missing_information": missing_items, "uncertainty": ["Result is an early incomplete skeleton until final verification finishes."],
    }
    for key in case_data.get("contract_fields", []):
        if key not in skeleton:
            skeleton[key] = empty_for_type(case_data.get("contract_schemas", {}).get(key))
    write_json(Path(out_dir) / "result.json", skeleton)
    return skeleton


def build_final_result(case_data: dict[str, Any], context: dict[str, Any], curated_contract: dict[str, Any] | None = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    artifacts = context["artifacts"]
    root = {
        "case_id": case_data["case_id"], "parse": case_data["parse"],
        "case_status": "incomplete", "artifact": artifacts,
        "evidence": context.get("evidence", []), "verification": context.get("verification", []),
        "page_report": context.get("page_report", []), "preservation": context.get("preservation", []),
        "citation_audit": context.get("citation_audit", {}), "input_provenance": context.get("input_provenance", []),
        "change_log": context.get("change_log", []), "missing_information": context.get("missing_information", []),
        "uncertainty": context.get("uncertainty", []),
    }
    merged_ctx = dict(context, root=root, case_id=case_data["case_id"], case_status="incomplete")
    mapped_values: dict[str, Any] = {}
    contract_missing = []
    overrides = curated_contract or {}
    for key in case_data.get("contract_fields", []):
        field_schema = case_data.get("contract_schemas", {}).get(key)
        resolved = overrides.get(key, contract_value(key, field_schema, merged_ctx))
        mapped_values[key] = resolved
    for key in case_data.get("required_fields", []):
        if _is_empty(mapped_values.get(key)):
            contract_missing.append({"field": key, "reason": "Required output_contract field has no verified value; supply it in contract_values.json or provide the missing artifact"})
    final_result = dict(root)
    final_result.update(mapped_values)
    for fixed_key, fixed_val in root.items():
        if fixed_key in case_data.get("contract_fields", []) and _is_empty(final_result.get(fixed_key)):
            final_result[fixed_key] = fixed_val
    final_result["missing_information"] = list(final_result.get("missing_information", [])) + contract_missing
    return final_result, contract_missing


def write_result(out_dir: str | Path, result: dict[str, Any]) -> None:
    write_json(Path(out_dir) / "result.json", result)
