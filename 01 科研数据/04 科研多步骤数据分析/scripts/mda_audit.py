"""mda_audit -- 行数守恒审计与阶段检查点。

负责两项核心能力：

A. 行数守恒账本（Ledger）
   针对每个处理阶段强制核验：
       rows_in == rows_out + sum(dropped_by_reason)
   一旦出现不守恒即登记为 violation（绝不静默放行）。这是防堵本题头号失败模式
   "静默丢数据"的机器化防线：清洗流程只能经 ledger.drop() 丢行，且须附带原因
   与计数；若绕过账本直接修改行列表，将在 check() 时报错。

B. 阶段检查点（Checkpoint）
   每阶段成功后落盘一份 JSON 检查点（含阶段产物的关键摘要与哈希）。某阶段触发异常时：
   1) 记录 failed 事件（包含异常类型、消息、traceback 尾行与最后成功检查点名）；
   2) 上层按降级模式继续执行后续阶段（已落盘产物不回滚、不删除）；
   3) 该异常以 `unexpected_error`（degrading 级别）登记进 anomalies，最终
      status 必须落入 partial / blocked，并同步写入报告与 summary —— 绝不假装成功。
"""

from __future__ import annotations

import json
import os
import time
import traceback
from typing import Any, Dict, List, Optional


class AuditError(Exception):
    """行数守恒被破坏 / 审计不通过。"""


class RowLedger:
    """逐阶段行数账本。"""

    def __init__(self) -> None:
        self.stages: List[dict] = []
        self._open: Optional[dict] = None
        self.violations: List[dict] = []

    # -- 阶段生命周期 ---------------------------------------------------- #
    def begin(self, stage: str, rows_in: int, note: str = "",
              distribution_before: Optional[dict] = None) -> None:
        if self._open is not None:
            self.end()
        self._open = {
            "stage": stage,
            "note": note,
            "rows_in": int(rows_in),
            "rows_out": None,
            "dropped": [],
            "added": [],
            "distribution_before": distribution_before or {},
            "distribution_after": {},
            "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }

    def drop(self, reason: str, n: int, examples: Optional[List[Any]] = None,
             columns_affected: Optional[List[str]] = None, rule_id: str = "") -> None:
        if self._open is None:
            raise AuditError(f"未开启阶段就记录丢弃: {reason}")
        if n <= 0:
            return
        self._open["dropped"].append({
            "reason": reason,
            "count": int(n),
            "rule_id": rule_id,
            "columns_affected": columns_affected or [],
            "examples": (examples or [])[:3],
        })

    def add(self, reason: str, n: int, rule_id: str = "") -> None:
        """仅有明确规则的补行（例如按 key 补齐模板行）才允许，默认不用。"""
        if self._open is None:
            raise AuditError(f"未开启阶段就记录新增: {reason}")
        if n <= 0:
            return
        self._open["added"].append({"reason": reason, "count": int(n), "rule_id": rule_id})

    def end(self, rows_out: int, distribution_after: Optional[dict] = None) -> dict:
        if self._open is None:
            raise AuditError("没有开启中的阶段")
        entry = self._open
        entry["rows_out"] = int(rows_out)
        entry["distribution_after"] = distribution_after or {}
        entry["dropped_total"] = sum(item["count"] for item in entry["dropped"])
        entry["added_total"] = sum(item["count"] for item in entry["added"])
        entry["expected_rows_out"] = entry["rows_in"] - entry["dropped_total"] + entry["added_total"]
        entry["conserved"] = entry["expected_rows_out"] == entry["rows_out"]
        entry["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        if not entry["conserved"]:
            self.violations.append({
                "stage": entry["stage"],
                "rows_in": entry["rows_in"],
                "rows_out": entry["rows_out"],
                "dropped_total": entry["dropped_total"],
                "added_total": entry["added_total"],
                "expected_rows_out": entry["expected_rows_out"],
                "delta": entry["rows_out"] - entry["expected_rows_out"],
                "message": (
                    f"阶段 {entry['stage']} 行数不守恒：输入 {entry['rows_in']}，"
                    f"输出 {entry['rows_out']}，显式丢弃 {entry['dropped_total']}，"
                    f"差值 {entry['rows_out'] - entry['expected_rows_out']:+d}（疑似静默丢/加行）"
                ),
            })
        self.stages.append(entry)
        self._open = None
        return entry

    # -- 审计 ------------------------------------------------------------ #
    @property
    def conserved(self) -> bool:
        return not self.violations

    def check(self) -> None:
        if self._open is not None:
            raise AuditError(f"阶段 {self._open['stage']} 未收尾")
        if self.violations:
            raise AuditError("；".join(v["message"] for v in self.violations))

    def total_dropped(self) -> int:
        return sum(s["dropped_total"] for s in self.stages)

    def to_dict(self) -> dict:
        return {
            "stages": self.stages,
            "violations": self.violations,
            "conserved": self.conserved,
            "total_dropped": self.total_dropped(),
            "invariant": "rows_in == rows_out + dropped_total - added_total（逐阶段）",
        }


class CheckpointManager:
    """阶段检查点 + 失败事件登记（不撤销已落盘产物）。"""

    def __init__(self, ckpt_dir: str):
        self.dir = ckpt_dir
        os.makedirs(self.dir, exist_ok=True)
        self.events: List[dict] = []
        self._n = 0

    def _path(self, name: str) -> str:
        safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in name)
        return os.path.join(self.dir, f"{self._n:02d}_{safe}.json")

    def save(self, stage: str, payload: dict, rows: Optional[int] = None) -> str:
        self._n += 1
        path = self._path(stage)
        body = {
            "stage": stage,
            "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "rows": rows,
            "payload": payload,
        }
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(body, fh, ensure_ascii=False, indent=1, default=str)
        self.events.append({"stage": stage, "status": "ok", "checkpoint": path})
        return path

    def latest(self) -> Optional[dict]:
        files = sorted(f for f in os.listdir(self.dir) if f.endswith(".json"))
        if not files:
            return None
        with open(os.path.join(self.dir, files[-1]), "r", encoding="utf-8") as fh:
            return json.load(fh)

    def fail(self, stage: str, exc: BaseException, note: str = "") -> dict:
        """记录阶段失败事件，并锚定最后一个成功检查点（不撤销已落盘产物）。

        返回事件字典（随后写入 result.json.anomalies）。`last_ok_checkpoint` 仅表示
        "失败前最后成功落盘的阶段"，而 `rollback_performed` 恒为 False —— 本包不
        执行状态回滚，也不假装回滚过。
        """
        last_ckpt = self.latest()
        event = {
            "stage": stage,
            "status": "failed",
            "error_type": type(exc).__name__,
            "message": str(exc)[:500],
            "note": note,
            "last_ok_checkpoint": (last_ckpt or {}).get("stage"),
            "rollback_performed": False,
            "traceback_tail": traceback.format_exc().strip().splitlines()[-3:],
            "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        self.events.append(event)
        return event

    def summary(self) -> dict:
        return {
            "directory": self.dir,
            "n_checkpoints": sum(1 for e in self.events if e["status"] == "ok"),
            "n_failures": sum(1 for e in self.events if e["status"] == "failed"),
            "events": self.events,
        }


def distribution_snapshot(rows: List[dict], columns: List[str]) -> dict:
    """生成轻量分布快照（均值/中位数/标准差/min/max/n），用于对比各步对分布的影响。"""
    snapshot: Dict[str, Any] = {}
    for col in columns[:40]:
        raw_vals = [row.get(col) for row in rows]
        num_vals = [val for val in raw_vals if isinstance(val, (int, float))]
        if not num_vals:
            snapshot[col] = {"n": len(raw_vals), "non_numeric": len(raw_vals) - len(num_vals)}
            continue
        ordered = sorted(num_vals)
        count = len(ordered)
        avg = sum(ordered) / count
        variance = sum((x - avg) ** 2 for x in ordered) / (count - 1) if count > 1 else 0.0
        median_val = ordered[count // 2] if count % 2 else (ordered[count // 2 - 1] + ordered[count // 2]) / 2
        snapshot[col] = {
            "n": count,
            "mean": round(avg, 6),
            "median": round(median_val, 6),
            "sd": round(variance ** 0.5, 6),
            "min": round(ordered[0], 6),
            "max": round(ordered[-1], 6),
        }
    return snapshot
