"""Standard-library case-contract loading and input-material discovery."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

MATERIAL_SUFFIXES = {".pdf", ".pptx", ".docx", ".md", ".txt", ".csv", ".tsv", ".json"}


def read_json(path: str | Path, default: Any = None) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return default


def write_json(path: str | Path, value: Any) -> None:
    target_path = Path(path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(target_path.name + ".tmp")
    with open(tmp_path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(tmp_path, target_path)


def _contract_root(case: dict[str, Any]) -> Any:
    for key in ("output_contract", "outputContract", "contract", "contracts"):
        value = case.get(key)
        if value:
            return value
    spec = case.get("spec")
    if isinstance(spec, dict):
        for key in ("output_contract", "outputContract", "contract"):
            if spec.get(key):
                return spec[key]
    return {}


def contract_details(case: dict[str, Any]) -> tuple[list[str], list[str], dict[str, Any], Any]:
    """Return field order, required fields, per-field schemas, and the original contract object."""
    contract_obj = _contract_root(case)
    field_names: list[str] = []
    req_fields: list[str] = []
    field_schemas: dict[str, Any] = {}
    if isinstance(contract_obj, dict):
        props = contract_obj.get("properties")
        if isinstance(props, dict):
            field_names = [str(key) for key in props]
            field_schemas = dict(props)
            raw_req = contract_obj.get("required", [])
            if isinstance(raw_req, list):
                req_fields = [str(key) for key in raw_req]
        else:
            meta_keys = {"required", "title", "description", "type", "$schema", "additionalProperties"}
            field_names = [str(key) for key in contract_obj if key not in meta_keys]
            field_schemas = {key: contract_obj[key] for key in field_names}
            raw_req = contract_obj.get("required", [])
            if isinstance(raw_req, list):
                req_fields = [str(key) for key in raw_req]
    elif isinstance(contract_obj, list):
        for entry in contract_obj:
            if isinstance(entry, str):
                field_names.append(entry)
            elif isinstance(entry, dict):
                entry_name = entry.get("name") or entry.get("key") or entry.get("field")
                if entry_name:
                    field_names.append(str(entry_name))
                    field_schemas[str(entry_name)] = entry
                    if entry.get("required") is True:
                        req_fields.append(str(entry_name))
    if not req_fields:
        req_fields = list(field_names)
    return field_names, req_fields, field_schemas, contract_obj


def _task_path(case_path: Path) -> Path | None:
    candidates = [case_path.parent / "task.md", Path("/input/task.md")]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _resolve_reference(value: str, case_path: Path) -> str | None:
    if not value or value.startswith(("http://", "https://", "data:")):
        return None
    candidate = Path(value)
    possibilities = [candidate] if candidate.is_absolute() else [case_path.parent / candidate, Path("/input") / candidate]
    for item in possibilities:
        try:
            if item.is_file():
                return str(item.resolve())
        except OSError:
            pass
    return None


def discover_materials(case: dict[str, Any], case_path: str | Path) -> list[dict[str, Any]]:
    """Discover actual files, retaining the JSON key that supplied each path."""
    source_path = Path(case_path)
    found: dict[str, dict[str, Any]] = {}

    def add(path: Path, origin: str) -> None:
        try:
            resolved = path.resolve()
            if not resolved.is_file() or resolved.suffix.lower() not in MATERIAL_SUFFIXES:
                return
            if resolved == source_path.resolve() or resolved.name == "task.md":
                return
            key = str(resolved)
            if key not in found:
                found[key] = {"path": key, "name": resolved.name, "suffix": resolved.suffix.lower(), "origin": origin}
        except OSError:
            return

    def walk_json(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for child_key, child in value.items():
                walk_json(child, str(child_key))
        elif isinstance(value, list):
            for child in value:
                walk_json(child, key)
        elif isinstance(value, str):
            reference = _resolve_reference(value, source_path)
            if reference:
                add(Path(reference), key)

    walk_json(case)
    input_root = source_path.parent
    if Path("/input").is_dir():
        input_root = Path("/input")
    try:
        for path in sorted(input_root.rglob("*")):
            try:
                relative_parts = path.relative_to(input_root).parts
            except ValueError:
                relative_parts = path.parts
            if any(part in {"output", "out", "work", "versions", "__pycache__", ".git"} for part in relative_parts[:-1]):
                continue
            if path.is_file() and not path.is_symlink():
                add(path, "input-directory")
    except OSError:
        pass
    task = _task_path(source_path)
    if task:
        found[str(task.resolve())] = {"path": str(task.resolve()), "name": "task.md", "suffix": ".md", "origin": "task"}
    return list(found.values())


def choose_presentations(materials: list[dict[str, Any]], task_text: str = "") -> tuple[str | None, str | None]:
    """Return the target template and starting deck using explicit task and filename cues."""
    pptx_items = [entry for entry in materials if entry["suffix"] == ".pptx"]
    template_path = None
    starting_path = None
    for entry in pptx_items:
        hint = (entry.get("origin", "") + " " + entry["name"]).casefold()
        if any(word in hint for word in ("target_template", "template", "master", "目标模板", "模板", "母版")):
            template_path = template_path or entry["path"]
        if any(word in hint for word in ("starting", "start_", "source_deck", "draft", "原始", "起始", "现成", "旧稿")):
            starting_path = starting_path or entry["path"]
    # Prefer explicit filenames mentioned in task prose over directory ordering.
    for entry in pptx_items:
        escaped_name = re.escape(entry["name"])
        ctx_match = re.search(r"[^。\n]{0,100}" + escaped_name + r"[^。\n]{0,100}", task_text, re.IGNORECASE)
        ctx_text = ctx_match.group(0).casefold() if ctx_match else ""
        if any(word in ctx_text for word in ("target template", "apply", "template", "模板", "母版")):
            template_path = entry["path"] if template_path is None else template_path
        if any(word in ctx_text for word in ("starting deck", "existing deck", "source deck", "起始稿", "原始演示")):
            starting_path = entry["path"] if starting_path is None else starting_path
    if len(pptx_items) >= 2:
        if template_path is None:
            template_path = next((entry["path"] for entry in pptx_items if entry["path"] != starting_path), pptx_items[0]["path"])
        if starting_path is None:
            starting_path = next((entry["path"] for entry in pptx_items if entry["path"] != template_path), None)
    elif pptx_items:
        single = pptx_items[0]
        single_hint = (single.get("origin", "") + " " + single["name"] + " " + task_text).casefold()
        template_path = template_path or single["path"]
        if starting_path is None and any(word in single_hint for word in ("starting", "existing", "adapt", "reformat", "起始", "现有", "适配", "迁移", "改造")):
            starting_path = single["path"]
    return template_path, starting_path


def requested_slide_count(case: dict[str, Any], task_text: str) -> tuple[int | None, str | None]:
    for key in ("slide_count", "slideCount", "n_slides", "num_slides", "pages", "page_count"):
        value = case.get(key)
        if isinstance(value, int) and 1 <= value <= 100:
            return value, "case.json:" + key
    constraints = case.get("constraints")
    if isinstance(constraints, dict):
        for key in ("slide_count", "slides", "n_slides", "page_count"):
            value = constraints.get(key)
            if isinstance(value, int) and 1 <= value <= 100:
                return value, "case.json:constraints." + key
    patterns = [
        r"(?:exactly|total of|limit(?:ed)? to|compress(?:ed)? to|reduce(?:d)? to|within)\s+(\d{1,2})\s+(?:slides|pages)",
        r"(\d{1,2})\s*(?:slides|pages)(?:\s+(?:total|exactly|only))?",
        r"(?:压缩|控制|限制|调整|改为|保留|共|恰好|不超过)[^。\n]{0,12}?(\d{1,2})\s*页",
        r"(\d{1,2})\s*页(?:幻灯片|PPT|演示)",
    ]
    for pattern in patterns:
        match = re.search(pattern, task_text, re.IGNORECASE)
        if match:
            value = int(match.group(1))
            if 1 <= value <= 100:
                return value, "task.md:" + match.group(0)
    return None, None


def requested_duration(case: dict[str, Any], task_text: str) -> tuple[int | None, str | None]:
    for parent in (case, case.get("constraints", {})):
        if not isinstance(parent, dict):
            continue
        for key in ("duration_seconds", "time_seconds", "talk_seconds"):
            value = parent.get(key)
            if isinstance(value, (int, float)) and 10 <= value <= 86400:
                return int(value), "case.json:" + key
        for key in ("duration_minutes", "time_minutes", "minutes"):
            value = parent.get(key)
            if isinstance(value, (int, float)) and 0.2 <= value <= 1440:
                return int(round(value * 60)), "case.json:" + key
    patterns = [r"(?i)(\d+(?:\.\d+)?)\s*(?:minutes?|mins?)\b", r"(\d+(?:\.\d+)?)\s*分钟"]
    for pattern in patterns:
        match = re.search(pattern, task_text)
        if match:
            return int(round(float(match.group(1)) * 60)), "task.md:" + match.group(0)
    return None, None


def load_case(path: str | Path) -> dict[str, Any]:
    case_file = Path(path)
    parsed: dict[str, Any] = {"case": {}, "case_path": str(case_file), "parse": {"status": "failed", "notes": []}, "missing_information": []}
    try:
        with open(case_file, "r", encoding="utf-8") as handle:
            raw_case = json.load(handle)
        if not isinstance(raw_case, dict):
            raise ValueError("case.json root must be an object")
        parsed["case"] = raw_case
        parsed["parse"]["status"] = "ok"
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        parsed["parse"]["notes"].append(str(exc))
        parsed["missing_information"].append({"field": "case.json", "reason": str(exc)})
        parsed.update({"case_id": "unknown", "task_text": "", "task_path": None, "materials": [], "contract_fields": [], "required_fields": [], "contract_schemas": {}, "contract": {}, "requested_slide_count": None, "slide_count_source": None, "requested_duration": None, "duration_source": None})
        return parsed
    cid = raw_case.get("case_id") or raw_case.get("id") or raw_case.get("caseId")
    if cid is None:
        cid = case_file.parent.name
        parsed["missing_information"].append({"field": "case_id", "reason": "case.json has no case_id/id; directory name used for traceability"})
        parsed["parse"]["status"] = "partial"
    task_file = _task_path(case_file)
    task_body = ""
    if task_file:
        try:
            task_body = task_file.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            parsed["missing_information"].append({"field": "task.md", "reason": str(exc)})
            parsed["parse"]["status"] = "partial"
    else:
        parsed["missing_information"].append({"field": "task.md", "reason": "No task.md beside case.json or under /input"})
        parsed["parse"]["status"] = "partial"
    discovered = discover_materials(raw_case, case_file)
    sci_materials = [entry for entry in discovered if entry["name"] != "task.md"]
    if not sci_materials:
        parsed["missing_information"].append({"field": "materials", "reason": "No readable source PDF, PPTX, Markdown, text, CSV, or JSON material was found"})
        parsed["parse"]["status"] = "partial"
    fields, required, schemas, raw_contract = contract_details(raw_case)
    if not fields:
        parsed["missing_information"].append({"field": "output_contract", "reason": "No output_contract fields were declared"})
        parsed["parse"]["status"] = "partial"
    slide_cnt, slide_cnt_src = requested_slide_count(raw_case, task_body)
    duration_sec, duration_src = requested_duration(raw_case, task_body)
    parsed.update({
        "case_id": str(cid), "task_text": task_body, "task_path": str(task_file) if task_file else None,
        "materials": discovered, "contract_fields": fields, "required_fields": required,
        "contract_schemas": schemas, "contract": raw_contract,
        "requested_slide_count": slide_cnt, "slide_count_source": slide_cnt_src,
        "requested_duration": duration_sec, "duration_source": duration_src,
    })
    return parsed


def expected_type(schema: Any) -> str | None:
    if isinstance(schema, str):
        lowered = schema.casefold()
        for kind in ("array", "object", "boolean", "integer", "number", "string"):
            if re.search(r"\b" + kind + r"\b", lowered):
                return kind
        return "string"
    if isinstance(schema, dict):
        value = schema.get("type")
        if isinstance(value, str):
            return value
        if isinstance(value, list) and value:
            return str(next((item for item in value if item != "null"), value[0]))
        if isinstance(schema.get("items"), (dict, list)):
            return "array"
        if isinstance(schema.get("properties"), dict):
            return "object"
    return None


def empty_for_type(schema: Any) -> Any:
    kind = expected_type(schema)
    if kind == "array":
        return []
    if kind == "object":
        return {}
    if kind == "boolean":
        return False
    return ""
