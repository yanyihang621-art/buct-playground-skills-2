#!/usr/bin/env python3
"""Mechanical preflight check for a submission tree; optional zip creation sets Unix file modes explicitly."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ALLOWED = {".md", ".json", ".csv", ".txt", ".py", ".sh"}


def inspect(root: Path) -> dict:
    errors = []
    files = sorted(path for path in root.rglob("*") if (path.is_file() or path.is_symlink()) and ".git" not in path.relative_to(root).parts)
    if not (root / "SKILL.md").is_file():
        errors.append("missing root SKILL.md")
    if any(path.is_symlink() for path in files):
        errors.append("symlink present")
    if len(files) > 50:
        errors.append("more than 50 files")
    total_bytes = 0
    crlf_count = 0
    for entry_path in files:
        if entry_path.is_symlink():
            continue
        raw_bytes = entry_path.read_bytes()
        total_bytes += len(raw_bytes)
        if len(raw_bytes) > 500_000:
            errors.append("file exceeds 500KB: " + str(entry_path))
        if entry_path.suffix.lower() not in ALLOWED:
            errors.append("extension not allowed: " + str(entry_path))
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            errors.append("UTF-8 BOM: " + str(entry_path))
        crlf_count += raw_bytes.count(b"\r\n") + raw_bytes.count(b"\r")
        try:
            content = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            errors.append("not UTF-8: " + str(entry_path))
            continue
        if re.search(r"(?:asp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,})", content):
            errors.append("credential-like content: " + str(entry_path))
        if entry_path.suffix == ".py":
            try:
                ast.parse(content, filename=str(entry_path))
            except SyntaxError as exc:
                errors.append("Python syntax: %s: %s" % (entry_path, exc))
    if total_bytes > 2_000_000:
        errors.append("total exceeds 2MB")
    skill_path = root / "SKILL.md"
    if skill_path.is_file():
        skill_text = skill_path.read_text(encoding="utf-8")
        if len(skill_text.splitlines()) > 60:
            errors.append("SKILL.md exceeds 60 lines")
        if not skill_text.startswith("---\n") or "\n---\n" not in skill_text[4:]:
            errors.append("invalid frontmatter delimiters")
        else:
            frontmatter = skill_text.split("---", 2)[1]
            try:
                import yaml
                parsed = yaml.safe_load(frontmatter)
            except ImportError:
                parsed = {line.split(":", 1)[0].strip(): line.split(":", 1)[1].strip() for line in frontmatter.splitlines() if ":" in line and not line.startswith((" ", "\t"))}
            if not isinstance(parsed, dict) or not parsed.get("name") or not parsed.get("description"):
                errors.append("frontmatter needs name and description")
    for required in ("SUBMISSION.md", "GITHUB_URL.txt", "run.py"):
        if not (root / required).is_file():
            errors.append("missing " + required)
    return {"root": str(root), "files": len(files), "bytes": total_bytes, "crlf": crlf_count, "errors": errors, "ok": not errors and crlf_count == 0}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--zip", type=Path, dest="zip_path")
    args = parser.parse_args()
    root = args.root.resolve()
    report = inspect(root)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["ok"]:
        return 1
    if args.zip_path:
        zip_target = args.zip_path.resolve()
        if zip_target.suffix != ".zip":
            raise SystemExit("--zip target must end in .zip")
        with zipfile.ZipFile(zip_target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for entry_path in sorted(root.rglob("*")):
                if entry_path.is_file() and ".git" not in entry_path.relative_to(root).parts:
                    rel_posix = entry_path.relative_to(root).as_posix()
                    zip_info = zipfile.ZipInfo(rel_posix, date_time=(2000, 1, 1, 0, 0, 0))
                    zip_info.create_system = 3
                    zip_info.external_attr = ((0o755 if entry_path.suffix in (".py", ".sh") else 0o644) << 16)
                    zip_info.compress_type = zipfile.ZIP_DEFLATED
                    archive.writestr(zip_info, entry_path.read_bytes())
        print("zip_sha256", hashlib.sha256(zip_target.read_bytes()).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
