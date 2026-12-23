#!/usr/bin/env python3
"""baseline_adhoc -- 对照实验中的"基础 Agent 基线条件"。

本脚本模拟"Agent 拿到一句需求后一次性编写的分析脚本"的典型实现：
单文件结构、直接读取 CSV、缺失值整行删除、仅计算目标列的分组均值，报告数字以
f-string 直接拼接；缺少规则表、行数账本、证据清单与可回算的数字登记。
提供此脚本旨在为对照实验建立可复现的基线：

    python baseline_adhoc.py --input <dir> --output <dir>

对照实验（run_experiment.py）会在**同一份输入、同一台机器与相同的只读输入权限**下
分别运行本基线与完整 Skill 管线，并统计可量化的差异。
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import time


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    os.makedirs(args.output, exist_ok=True)
    # 1) 定位第一个 CSV 文件（忽略 case.json 中的数据集登记）
    csv_path = None
    for dirpath, _dirs, filenames in os.walk(args.input):
        for fname in sorted(filenames):
            if fname.lower().endswith(".csv"):
                csv_path = os.path.join(dirpath, fname)
                break
        if csv_path:
            break
    if csv_path is None:
        print("没有找到 CSV")
        return 1

    # 2) 读取表格（仅按 utf-8 解码，遇到其他编码将直接报错）
    with open(csv_path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        header = list(reader.fieldnames or [])
        raw_rows = list(reader)

    # 3) 简单"清洗"：任一字段为空即整行丢弃（不记录丢弃数量与原因）
    def is_present(val):
        return val is not None and str(val).strip() != ""

    clean_rows = [row for row in raw_rows if all(is_present(row.get(col)) for col in header)]
    dropped = len(raw_rows) - len(clean_rows)

    # 4) 简易类型推断：全部值均可转为 float 时视为数值列
    numeric_cols = []
    for col in header:
        parsed_vals = []
        all_numeric = True
        for row in clean_rows:
            try:
                parsed_vals.append(float(row[col]))
            except (TypeError, ValueError):
                all_numeric = False
                break
        if all_numeric and parsed_vals:
            numeric_cols.append(col)
            for row in clean_rows:
                row[col] = float(row[col])

    # 5) 分组与目标列选取：默认首个非数值列与最后一个数值列
    group_col = next((col for col in header if col not in numeric_cols), None)
    target_col = numeric_cols[-1] if numeric_cols else None

    # 6) 计算各分组均值
    group_means = {}
    if group_col and target_col:
        buckets = {}
        for row in clean_rows:
            buckets.setdefault(row[group_col], []).append(row[target_col])
        group_means = {grp: sum(vals) / len(vals) for grp, vals in sorted(buckets.items())}

    # 7) 写出清洗表与报告（报告数字直接格式化写入文本）
    cleaned_path = os.path.join(args.output, "cleaned.csv")
    with open(cleaned_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(clean_rows)

    report_lines = ["# 分析报告", "",
                    f"数据文件：{os.path.basename(csv_path)}",
                    f"清洗后记录数：{len(clean_rows)}",
                    f"目标变量：{target_col}", f"分组变量：{group_col}", "",
                    "## 分组均值", ""]
    for grp, grp_mean in group_means.items():
        report_lines.append(f"- {grp}: {grp_mean:.2f}")
    if target_col and clean_rows:
        target_vals = [float(row[target_col]) for row in clean_rows]
        overall_mean = sum(target_vals) / len(target_vals)
        report_lines += ["", f"总体均值：{overall_mean:.2f}",
                         f"最大值：{max(target_vals):.2f}", f"最小值：{min(target_vals):.2f}"]
    report_lines += ["", "## 结论", "",
                     "各组均值如上表所示，最大组与最小组之间存在差异。"]

    # 8) 尝试生成一张柱状图（若环境缺少 matplotlib 则静默跳过）
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        if group_means:
            fig, ax = plt.subplots()
            ax.bar(list(group_means), list(group_means.values()))
            fig.savefig(os.path.join(args.output, "chart.png"))
            plt.close(fig)
    except Exception:
        pass

    with open(os.path.join(args.output, "report.md"), "w", encoding="utf-8",
              newline="\n") as fh:
        fh.write("\n".join(report_lines) + "\n")

    print(f"baseline done: {len(raw_rows)} -> {len(clean_rows)} rows, "
          f"未记录丢弃 {dropped} 行; artifacts: cleaned.csv, report.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
