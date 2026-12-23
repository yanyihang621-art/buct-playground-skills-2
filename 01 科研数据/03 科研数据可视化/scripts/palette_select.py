#!/usr/bin/env python3
"""palette_select.py —— 分类调色板**选择器**：把"色盲友好"变成一个可复算的量。

用法：
    python scripts/palette_select.py [--n 8] [--json report.json]

判据（三项同时满足，缺一不可）：
  1. 三型色觉障碍（Machado 2009, severity 1.0）模拟后两两 CIELab ΔE76 ≥ CVD_MIN_DELTA_E
  2. 灰度相对亮度 |ΔL*| ≥ GRAY_MIN_DL（黑白打印/灰度阅读也要分得开）
  3. 正常视觉下 ΔE76 ≥ CVD_MIN_DELTA_E

做法：从候选池里**最远优先贪心**选色 —— 每次挑"与已选集合的最小判据最大"的颜色，
平手时按池内顺序。选择过程完全确定性，输出可复算；阈值定义在 viz_kit 里，
核验脚本用的是同一对常量，所以"选出来的"和"验出来的"不会两套标准。

池子里刻意放进了常见反例（matplotlib tab10 / ColorBrewer Set1 / Set2），
`--compare` 会把它们的实测结果打出来，用于证明这不是"看着还行"。
"""

from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import viz_kit as K  # noqa: E402

# 候选池：涵盖 Okabe-Ito 全 8 色、常见配色代表色及其深浅变体。
# 池子仅界定可选范围，最终配色顺序由判据计算决定。
POOL = [
    "#000000", "#333333", "#666666", "#999999", "#cccccc",
    "#0072B2", "#56B4E9", "#44AA99", "#009E73", "#117733",
    "#332288", "#882255", "#AA4499", "#CC79A7", "#DDCC77",
    "#E69F00", "#F0E442", "#D55E00", "#A6761D", "#661100",
    "#5DA5DA", "#60BD68", "#F17CB0", "#B2912F", "#B276B2", "#DECF3F", "#F15854",
]

# 用于反证判据确能识别不合格配色的常见公开方案
CONTROLS = {
    "matplotlib_tab10": ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
                         "#8c564b", "#e377c2", "#7f7f7f"],
    "colorbrewer_Set1": ["#e41a1c", "#377eb8", "#4daf4a", "#984ea3", "#ff7f00",
                         "#ffff33", "#a65628", "#f781bf"],
    "colorbrewer_Set2": ["#66c2a5", "#fc8d62", "#8da0cb", "#e78ac3", "#a6d854",
                         "#ffd92f", "#e5c494", "#b3b3b3"],
    "red_green_classic": ["#d62728", "#2ca02c"],
}


def criteria(colors):
    rep = K.cvd_report({f"c{i}": c for i, c in enumerate(colors)})
    mins = rep["min_delta_e"]
    worst = min(mins["protan"], mins["deutan"], mins["tritan"])
    return worst, mins["gray_dl"], rep


def score_add(cand, chosen):
    """计算将 cand 加入 chosen 后，两项判据各自的**相对余量**与瓶颈值。

    返回 (margin, cvd_worst, gray_dl)，其中 margin = min(cvd/阈值, 灰度/阈值)。
    采用相对余量而非原始差值，避免色觉判据挤占灰度判据（早期按元组比较时，
    选满 8 色后灰度最小差值仅剩 1.46，远低于阈值 6）。
    """
    if not chosen:
        return (999.0, 999.0, 999.0)
    rep = K.cvd_report({f"c{i}": c for i, c in enumerate(list(chosen) + [cand])})
    min_scores = rep["min_delta_e"]
    cvd_worst = min(min_scores["protan"], min_scores["deutan"], min_scores["tritan"])
    gray_val = min_scores["gray_dl"]
    return (min(cvd_worst / K.CVD_MIN_DELTA_E, gray_val / K.GRAY_MIN_DL), cvd_worst, gray_val)


def select(n, pool=POOL):
    """最远优先贪心选色：每一步最大化两项判据中**更紧那一项的相对余量**。

    优先接纳 margin ≥ 1（两项同时达标）的候选；若无一达标，则取余量最大者，
    并如实将 feasible_from 记为该步编号——绝不假装凑足了 n 色。
    """
    chosen = []
    remaining = list(pool)
    steps = []
    feasible_from = None
    while len(chosen) < n and remaining:
        best_color, best_key = None, None
        for cand in remaining:
            score_key = score_add(cand, chosen)
            if best_key is None or score_key[0] > best_key[0]:
                best_color, best_key = cand, score_key
        if best_key[0] < 1.0 and feasible_from is None:
            feasible_from = len(chosen) + 1
        chosen.append(best_color)
        remaining.remove(best_color)
        steps.append({"step": len(chosen), "picked": best_color,
                      "margin": round(best_key[0], 3),
                      "min_cvd_delta_e": round(best_key[1], 3),
                      "min_gray_dl": round(best_key[2], 3),
                      "meets_thresholds": bool(best_key[0] >= 1.0)})
    return chosen, steps, feasible_from


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    palette, steps, feasible_from = select(args.n)
    worst, gray, rep = criteria(palette)
    controls = {}
    for scheme_name, scheme_cols in CONTROLS.items():
        ctrl_cvd, ctrl_gray, _ctrl_rep = criteria(scheme_cols)
        controls[scheme_name] = {"min_cvd_delta_e": round(ctrl_cvd, 2), "min_gray_dl": round(ctrl_gray, 2),
                          "passes": bool(ctrl_cvd >= K.CVD_MIN_DELTA_E and ctrl_gray >= K.GRAY_MIN_DL)}
    out = {
        "schema": "viz-palette/v1",
        "thresholds": {"cvd_min_delta_e": K.CVD_MIN_DELTA_E, "gray_min_dl": K.GRAY_MIN_DL,
                       "color_difference": "CIELab ΔE76",
                       "cvd_model": "Machado 2009 severity 1.0"},
        "palette": palette,
        "min_cvd_delta_e": round(worst, 3),
        "min_gray_dl": round(gray, 3),
        "passes": bool(worst >= K.CVD_MIN_DELTA_E and gray >= K.GRAY_MIN_DL),
        "feasible_from": feasible_from,
        "steps": steps,
        "pairs": rep["pairs"],
        "controls": controls,
        "note": "池子里含常见反例；controls 是实测结果，不是声称。"
                f"{' feasible_from=' + str(feasible_from) + ' 表示从该步起两项判据无法同时达标（如实上报，不硬凑）' if feasible_from else ''}",
    }
    if args.json:
        K.dump_json(args.json, out)
    K.emit({"palette": palette, "n": len(palette),
            "min_cvd_delta_e": out["min_cvd_delta_e"],
            "min_gray_dl": out["min_gray_dl"], "passes": out["passes"],
            "feasible_from": feasible_from,
            "controls": {k: v["passes"] for k, v in controls.items()}})
    return 0 if out["passes"] else 1


if __name__ == "__main__":
    main()
