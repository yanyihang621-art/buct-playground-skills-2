"""Read-only inspection of PPTX masters, slide layouts, and themes."""
from __future__ import annotations

import hashlib
import posixpath
import zipfile
from pathlib import Path
from typing import Any

from .ooxml import (
    A_NS, MASTER_REL, P_NS, R_NS, THEME_REL, _estimate_fit,
    _inherited_font_size, _layout_master, _layout_shapes, _load_parts,
    _matching_master_placeholder, _parse_xml, _ph_kind, _placeholder,
    _presentation_part, _relationship_by_id, _resolve_target, _shape_text,
    _shape_xfrm, inspect_deck,
)

EXPECTED = {
    "title": "title", "ctrTitle": "title", "subTitle": "subtitle",
    "body": "body", "obj": "body_or_visual", "pic": "visual",
    "tbl": "table", "chart": "chart", "media": "media",
    "ftr": "footer", "sldNum": "slide_number", "dt": "date", "hdr": "header",
    "sldImg": "slide_image",
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _theme(parts: dict[str, bytes], master_part: str) -> dict[str, Any]:
    master_rels = _relationship_by_id(parts, master_part)
    theme_part = next((_resolve_target(master_part, rel["Target"]) for rel in master_rels.values()
                       if rel.get("Type") == THEME_REL and rel.get("TargetMode") != "External"), None)
    theme_info: dict[str, Any] = {"part": theme_part, "fonts": {}, "colors": {}}
    if not theme_part or theme_part not in parts:
        return theme_info
    theme_root = _parse_xml(parts, theme_part)
    for slot in ("majorFont", "minorFont"):
        font_node = theme_root.find(".//a:" + slot, {"a": A_NS})
        if font_node is not None:
            face_map = {}
            for script in ("latin", "ea", "cs"):
                script_node = font_node.find("a:" + script, {"a": A_NS})
                face_map[script] = script_node.get("typeface") if script_node is not None else None
            theme_info["fonts"][slot] = face_map
    color_scheme = theme_root.find(".//a:clrScheme", {"a": A_NS})
    if color_scheme is not None:
        for entry in list(color_scheme):
            color_node = entry.find("a:srgbClr", {"a": A_NS})
            if color_node is None:
                color_node = entry.find("a:sysClr", {"a": A_NS})
            if color_node is not None:
                theme_info["colors"][entry.tag.rsplit("}", 1)[-1]] = color_node.get("val") or color_node.get("lastClr")
    return theme_info


def _master_placeholder_map(master_root: Any) -> list[dict[str, Any]]:
    records = []
    for shape in _layout_shapes(master_root):
        index, kind = _ph_kind(_placeholder(shape))
        geometry = _shape_xfrm(shape)
        records.append({"idx": index, "type": kind, "expected": EXPECTED.get(kind, kind),
                        "geometry": geometry, "geometry_inherited": False})
    return records


def inspect_template(path: str | Path) -> dict[str, Any]:
    """Return layout names and indices, expected placeholder roles, theme metadata, and part hashes."""
    src_path = Path(path).resolve()
    pkg_parts, _ = _load_parts(src_path)
    pres_part = _presentation_part(pkg_parts)
    pres_root = _parse_xml(pkg_parts, pres_part)
    pres_rels = _relationship_by_id(pkg_parts, pres_part)
    basic_info = inspect_deck(src_path)
    masters: list[dict[str, Any]] = []
    layouts: list[dict[str, Any]] = []
    master_list = pres_root.find("p:sldMasterIdLst", {"p": P_NS})
    for m_idx, m_elem in enumerate(list(master_list) if master_list is not None else []):
        m_rel = pres_rels.get(m_elem.get("{%s}id" % R_NS, ""), {})
        m_part = _resolve_target(pres_part, m_rel.get("Target", "")) if m_rel else None
        if not m_part or m_part not in pkg_parts:
            continue
        master_root = _parse_xml(pkg_parts, m_part)
        master_rels = _relationship_by_id(pkg_parts, m_part)
        master_rec = {"master_index": m_idx, "part": m_part,
                      "theme": _theme(pkg_parts, m_part),
                      "placeholders": _master_placeholder_map(master_root), "layouts": []}
        layout_list = master_root.find("p:sldLayoutIdLst", {"p": P_NS})
        for l_idx, l_elem in enumerate(list(layout_list) if layout_list is not None else []):
            l_rel = master_rels.get(l_elem.get("{%s}id" % R_NS, ""), {})
            l_part = _resolve_target(m_part, l_rel.get("Target", "")) if l_rel else None
            if not l_part or l_part not in pkg_parts:
                continue
            layout_root = _parse_xml(pkg_parts, l_part)
            common_node = layout_root.find("p:cSld", {"p": P_NS})
            layout_name = (common_node.get("name") if common_node is not None else None) or posixpath.basename(l_part)
            placeholders = []
            for shape in _layout_shapes(layout_root):
                ph_idx, ph_kind = _ph_kind(_placeholder(shape))
                geom = _shape_xfrm(shape)
                is_inherited = False
                if geom is None:
                    master_shape = _matching_master_placeholder(master_root, ph_idx, ph_kind)
                    geom = _shape_xfrm(master_shape) if master_shape is not None else None
                    is_inherited = geom is not None
                ph_spec = {"idx": ph_idx, "type": ph_kind}
                is_title = ph_kind in ("title", "ctrTitle")
                font_size = _inherited_font_size(pkg_parts, pres_root, l_part, ph_spec, is_title)
                ph_rec = {"idx": ph_idx, "type": ph_kind, "expected": EXPECTED.get(ph_kind, ph_kind),
                          "geometry": geom, "geometry_inherited": is_inherited,
                          "inherited_font_hundredths": font_size}
                if geom:
                    fit = _estimate_fit([""], geom, font_size, body=not is_title)
                    ph_rec["capacity"] = {"width_points": round(fit["available_width"], 2),
                                          "height_points": round(fit["available_height"], 2),
                                          "method": "Unicode/font-size estimate; final render remains authoritative"}
                placeholders.append(ph_rec)
            layout_rec = {"id": "m%dl%d" % (m_idx, l_idx),
                          "global_index": len(layouts), "master_index": m_idx,
                          "layout_index": l_idx, "name": layout_name, "part": l_part,
                          "type": layout_root.get("type", ""), "master_part": m_part,
                          "placeholders": placeholders}
            layouts.append(layout_rec)
            master_rec["layouts"].append(layout_rec["id"])
        masters.append(master_rec)
    layout_names = {entry["part"]: entry["name"] for entry in layouts}
    slides = []
    for slide in basic_info.get("slides", []):
        slide_rec = dict(slide)
        slide_rec["layout"] = layout_names.get(slide.get("layout_part"), "")
        slides.append(slide_rec)
    preserved_hashes = {name: _sha256(data) for name, data in pkg_parts.items()
                        if name.startswith(("ppt/slideMasters/", "ppt/slideLayouts/", "ppt/theme/")) and not name.endswith("/")}
    return {"status": "ok", "path": str(src_path), "sha256": _sha256(src_path.read_bytes()),
            "bytes": src_path.stat().st_size, "slide_width": basic_info["slide_width"],
            "slide_height": basic_info["slide_height"], "masters": masters, "layouts": layouts,
            "slides": slides, "preserved_part_sha256": preserved_hashes,
            "coordinate_unit": "EMU", "layout_index_rule": "master_index/layout_index are zero-based within each master; global_index follows presentation master order"}


def layout_map_for_output(report: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in report.items() if key != "preserved_part_sha256"}
