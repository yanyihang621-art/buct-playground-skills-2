#!/usr/bin/env python3
"""Run the standalone independent audit: python3 audit.py --case case.json --out output [--template target.pptx]."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from lib.caseio import choose_presentations, load_case
from lib.independent import run_independent_audit


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--work")
    parser.add_argument("--template")
    args = parser.parse_args()
    case_info = load_case(args.case)
    out_dir = Path(args.out).resolve()
    work_dir = Path(args.work).resolve() if args.work else out_dir.parent / (out_dir.name + "_audit_work")
    template_path = args.template
    if not template_path:
        template_path, _ = choose_presentations(case_info.get("materials", []), case_info.get("task_text", ""))
    audit_report = run_independent_audit(case_info, out_dir, work_dir, template_path)
    print(json.dumps({"case_id": case_info.get("case_id"), "status": audit_report["status"],
                      "critical_failures": audit_report.get("critical_failures", []),
                      "audit": str(out_dir / "independent_audit.json")}, ensure_ascii=False))
    return 0 if audit_report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
