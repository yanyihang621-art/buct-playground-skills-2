#!/usr/bin/env python3
"""Synthetic adversarial ablation harness covering six probes for scientific-data-cleaner."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import json
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENGINE = ROOT / "scripts" / "clean_engine.py"
DEMO = ROOT / "examples" / "minimal-demo"
TEMPLATE = ROOT / "assets" / "clean-spec-template.json"


def _run_probe(name: str, mutator, expected_check: str, mutate_input: bool = False) -> bool:
    """Execute one mutated-spec probe in an isolated temporary directory."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_root = pathlib.Path(tmp_dir)
        input_dir, work_dir, output_dir = tmp_root / "inp", tmp_root / "work", tmp_root / "out"
        shutil.copytree(DEMO, input_dir)
        subprocess.run([
            sys.executable, str(ENGINE), "init",
            "--case", str(input_dir / "sample-case.json"),
            "--input", str(input_dir), "--work", str(work_dir), "--output", str(output_dir),
        ], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if mutate_input:
            target_csv = input_dir / "published_aggregate.csv"
            target_csv.write_text(target_csv.read_text(encoding="utf-8") + "\nTAMPERED,1,7,bad\n", encoding="utf-8")
        spec = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        mutator(spec)
        spec_path = work_dir / "mutated-spec.json"
        spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
        subprocess.run([
            sys.executable, str(ENGINE), "build",
            "--spec", str(spec_path), "--case", str(input_dir / "sample-case.json"),
            "--input", str(input_dir), "--index", str(work_dir / "material-index.json"),
            "--work", str(work_dir), "--output", str(output_dir),
        ], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        validation = json.loads((output_dir / "validation.json").read_text(encoding="utf-8"))
        is_pass = validation["checks"].get(expected_check) == "WARN"
        print(f"[{'PASS' if is_pass else 'FAIL'}] {name}: {expected_check}={validation['checks'].get(expected_check)}")
        return is_pass


def main() -> int:
    def _drop_ugl(cfg):
        cfg["table_rules"][0]["column_rules"][1]["unit_conversions"].pop("ug/L", None)

    probes = [
        ("P1_forbidden_imputation", lambda cfg: cfg["table_rules"][0]["column_rules"][1].update({"missing_strategy": "impute_mean"}), "no_silent_imputation_guard", False),
        ("P2_unmapped_unit", _drop_ugl, "unit_and_encoding_traceability", False),
        ("P3_reconcile_mismatch", lambda cfg: cfg.update({"expected_cleaned_row_counts": {"published_aggregate.csv": 99}}), "report_table_reconciliation", False),
        ("P4_omitted_table", lambda cfg: cfg["table_rules"].clear(), "all_tables_processed", False),
        ("P5_input_mutated", lambda cfg: None, "input_immutability_verified", True),
        ("P6_overclaim_raw_pop", lambda cfg: cfg.update({"executive_summary": "We inferred population statistics from raw experimental data and imputed missing values with mean."}), "no_raw_experiment_or_population_overclaim", False),
    ]
    results = [
        _run_probe(probe_name, mutate_fn, check_key, touch_input)
        for probe_name, mutate_fn, check_key, touch_input in probes
    ]
    pass_count = sum(results)
    print(f"ABLATION SUMMARY: {pass_count}/{len(results)} probes PASS")
    return 0 if pass_count == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
