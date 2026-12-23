"""mda_manifest -- 证据清单（原始快照、版本信息、代码与产物哈希）。

遵循题面关于"原始快照、规则表、日志、代码和版本"以及"他人可复算"的要求，
manifest.json 作为整条证据链的统一入口：

  inputs[]   各输入文件：路径、字节数、sha256 与 mtime
  outputs[]  各产物文件：相对路径、字节数与 sha256
  code[]     各脚本文件：文件名、字节数、sha256 与行数
  versions   包版本 / 规则版本 / Python / 平台 / 关键库
  timing     各阶段耗时记录
  run        命令行参数及开始/结束时间
"""

from __future__ import annotations

import hashlib
import os
import platform
import shutil
import sys
import time
from typing import Any, Dict, Iterable, List, Optional

CODE_VERSION = "mda-skill/1.0.0"
RULES_VERSION = "cleaning-rules@1.0.0"
SCHEMA_VERSION = "mda-result/1.0"


def _sha256(path: str) -> Optional[str]:
    hasher = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    except OSError:
        return None


def describe_file(path: str, root: str = "") -> dict:
    rec = {"path": path}
    if root:
        try:
            rec["rel"] = os.path.relpath(path, root).replace("\\", "/")
        except ValueError:
            rec["rel"] = path
    try:
        rec["bytes"] = os.path.getsize(path)
        rec["sha256"] = _sha256(path)
    except OSError as exc:
        rec["error"] = f"{type(exc).__name__}: {exc}"
    return rec


def snapshot_inputs(paths: Iterable[str], output_dir: str,
                    snapshot_dir_rel: str = "evidence/inputs") -> List[dict]:
    """将运行时输入文件的原始字节原样复制到 output/evidence/inputs/。

    manifest 中的 sha256 只能说明"当时的路径曾指向某个哈希"，无法证明"交付产物内
    仍保留了那份原始字节"。本函数不做编码转换、重排或裁剪，并记录来源路径、快照
    相对路径、字节数与双方 sha256。若复制失败也不静默：记录 error 与 unavailable=True
    （由调用方归为 soft 未核）；唯有快照已复制但 matches_source=False 时才视为真实不一致。
    """
    paths = list(paths)
    snap_dir = os.path.join(output_dir, *snapshot_dir_rel.split("/"))
    records: List[dict] = []
    used_names = set()
    try:
        os.makedirs(snap_dir, exist_ok=True)
    except OSError as exc:
        return [{"source": item, "snapshot": None, "unavailable": True,
                 "error": f"{type(exc).__name__}: {exc}"}
                for item in paths]
    for item in paths:
        if not item:
            continue
        src_path = item
        if not os.path.isfile(src_path):
            records.append({"source": src_path, "snapshot": None, "unavailable": True,
                            "error": "source not found"})
            continue
        base_name = os.path.basename(src_path) or "input"
        target_name = base_name
        stem, ext = os.path.splitext(base_name)
        suffix_idx = 1
        while target_name in used_names:
            target_name = f"{stem}_{suffix_idx}{ext}"
            suffix_idx += 1
        used_names.add(target_name)
        dest_path = os.path.join(snap_dir, target_name)
        rec: Dict[str, Any] = {
            "source": src_path,
            "snapshot": f"{snapshot_dir_rel}/{target_name}",
            "original_name": base_name,
        }
        same_file = False
        try:
            same_file = os.path.exists(dest_path) and os.path.samefile(src_path, dest_path)
            if not same_file:
                shutil.copyfile(src_path, dest_path)
            rec["bytes"] = os.path.getsize(dest_path)
            rec["sha256"] = _sha256(dest_path)
            rec["source_sha256"] = _sha256(src_path)
            rec["matches_source"] = bool(rec["sha256"]) and rec["sha256"] == rec["source_sha256"]
        except OSError as exc:
            if not same_file:
                try:
                    if os.path.exists(dest_path):
                        os.remove(dest_path)
                except OSError:
                    pass
            # 未产出可用快照：归为“未产出/未核（soft）”，区别于“已复制但哈希不符”
            rec["snapshot"] = None
            rec["unavailable"] = True
            rec["error"] = f"{type(exc).__name__}: {exc}"
        records.append(rec)
    return records


def library_versions() -> dict:
    versions = {"python": sys.version.split()[0]}
    for mod_name in ("numpy", "matplotlib", "pandas", "scipy"):
        try:
            mod_obj = __import__(mod_name)
            versions[mod_name] = getattr(mod_obj, "__version__", "unknown")
        except Exception:
            versions[mod_name] = None
    return versions


def code_inventory(scripts_dir: str) -> List[dict]:
    entries = []
    if not os.path.isdir(scripts_dir):
        return entries
    for filename in sorted(os.listdir(scripts_dir)):
        if not filename.endswith(".py"):
            continue
        file_path = os.path.join(scripts_dir, filename)
        rec = describe_file(file_path)
        try:
            with open(file_path, "r", encoding="utf-8") as fh:
                rec["lines"] = sum(1 for _ in fh)
        except OSError:
            rec["lines"] = None
        entries.append(rec)
    return entries


def build_manifest(inputs: Iterable[str], output_dir: str, scripts_dir: str,
                   started_at: float, stage_times: Optional[Dict[str, float]] = None,
                   extra: Optional[dict] = None,
                   snapshots: Optional[Iterable[dict]] = None,
                   exclude: Iterable[str] = ("result.json",
                                             "evidence/manifest.json")) -> dict:
    """生成证据清单。

    exclude 里的产物不计算哈希（默认 result.json 与 manifest 自身）——这两者是
    自指的（manifest 描述产物、result.json 又回填 manifest 的摘要），互相哈希会
    形成无法自洽的环。排除项会记录在 self_referential_excluded 里，不做隐藏。
    """
    exclude_set = {e.replace("\\", "/") for e in exclude}
    snapshots_list = list(snapshots or [])
    snap_by_source: Dict[str, dict] = {}
    for s in snapshots_list:
        src = s.get("source")
        if src:
            snap_by_source[os.path.normcase(os.path.abspath(src))] = s
    input_records = []
    for p in inputs:
        rec = describe_file(p)
        snap = snap_by_source.get(os.path.normcase(os.path.abspath(p)))
        if snap:
            rec["snapshot"] = snap.get("snapshot")
            rec["snapshot_sha256"] = snap.get("sha256")
            if snap.get("error"):
                rec["snapshot_error"] = snap.get("error")
        input_records.append(rec)
    outputs: List[dict] = []
    excluded: List[str] = []
    for root, dirs, files in os.walk(output_dir):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        for fn in sorted(files):
            p = os.path.join(root, fn)
            rec = describe_file(p, output_dir)
            if rec.get("rel") in exclude_set:
                excluded.append(rec["rel"])
                continue
            outputs.append(rec)
    manifest = {
        "schema": SCHEMA_VERSION,
        "code_version": CODE_VERSION,
        "rules_version": RULES_VERSION,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "generated_at_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "libraries": library_versions(),
        "inputs": input_records,
        "input_snapshots": snapshots_list,
        "code": code_inventory(scripts_dir),
        "outputs": outputs,
        "n_outputs": len(outputs),
        "self_referential_excluded": sorted(excluded),
        "timing": {
            "total_seconds": round(time.time() - started_at, 3),
            "stages": {k: round(v, 3) for k, v in (stage_times or {}).items()},
        },
    }
    if extra:
        manifest.update(extra)
    return manifest
