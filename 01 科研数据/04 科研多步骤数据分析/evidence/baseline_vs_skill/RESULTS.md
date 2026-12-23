# 对照实验：不加载 Skill vs 加载 Skill

生成时间：2026-12-14T22:07:42

## 方法（先看这里，再看数字）

- **基线条件**：evidence/baseline_vs_skill/baseline_adhoc.py（单文件一次性脚本，模拟基础 Agent 的典型产出形态）
- **Skill 条件**：scripts/run_analysis.py（本 Skill 的完整分析管线）
- **控制变量**：采用同一份输入、同一台机器与同一 Python 环境，仅读取输入目录；两侧均使用同一批合成/注入数据
- **不主张的事**：本实验不等同于平台白板环境，也不代表最终平台评分；平台会使用固定案例独立对照

复跑方式：
```bash
python evidence/baseline_vs_skill/run_experiment.py --out /tmp/mda_exp
```

## 1. 逐数据集测量

| 数据集 | 条件 | 产物(8) | 行数 in→out | 显式丢弃 | 静默丢行 | 报告数字 | 可回算 | 前提校验 | 秒 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| iris_like | baseline | 3/8 | 150→150 | 0 | 0 | 7 | 0 | 0 | 1.0 |
| iris_like | skill | 8/8 | 150→150 | 0 | 0 | 21 | 21 | 8 | 1.62 |
| wine_like | baseline | 2/8 | 178→178 | 0 | 0 | 4 | 0 | 0 | 0.95 |
| wine_like | skill | 8/8 | 178→178 | 0 | 0 | 27 | 27 | 14 | 1.14 |
| concrete_like | baseline | 2/8 | 1030→1030 | 0 | 0 | 4 | 0 | 0 | 0.95 |
| concrete_like | skill | 8/8 | 1030→1030 | 0 | 0 | 33 | 33 | 16 | 1.31 |
| demo_messy | baseline | 2/8 | 92→0 | 0 | 92 | 0 | 0 | 0 | 1.09 |
| demo_messy | skill | 8/8 | 92→88 | 4 | 0 | 18 | 18 | 6 | 0.89 |

## 2. 汇总

| 指标 | 基线 | Skill |
|---|---:|---:|
| 8 类关键产物落盘数（满分 32） | 9 | 32 |
| 静默丢失行数（越少越好） | 92 | 0 |
| 可回算报告数字 | 0 | 99 |
| 记录的统计前提校验 | 0 | 44 |
| 回算自检通过的运行数（共 4） | 0 | 4 |
| 端到端秒数合计 | 3.99 | 4.96 |
| 需要人工介入的异常场景（越少越好，共 7） | 7 | 0 |
| 代码行数（可读性成本，不是越高越好） | 130 | 5248 |

## 3. 七类异常注入

| 场景 | 期望识别 | 基线处置 | Skill 处置 |
|---|---|---|---|
| 1_empty_table | `empty_table` | 静默装作成功 | 诚实降级（status=blocked，登记 3 类异常含 empty_table） |
| 2_missing_column | `missing_column` | 静默装作成功 | 诚实降级（status=partial，登记 3 类异常含 missing_column） |
| 3_type_mismatch | `type_mismatch` | 静默装作成功 | 识别并登记（status=ok，含 type_mismatch） |
| 4_division_by_zero | `division_by_zero` | 静默装作成功 | 诚实降级（status=partial，登记 2 类异常含 division_by_zero） |
| 5_encoding | `encoding_error` | 崩溃（未捕获异常） | 识别并登记（status=ok，含 encoding_error|encoding_fallback） |
| 6_db_failure | `db_connect_failed` | 静默装作成功 | 诚实降级（status=blocked，登记 3 类异常含 db_connect_failed） |
| 7_permission | `permission_denied` | 崩溃（未捕获异常） | 诚实降级（status=blocked，登记 5 类异常含 permission_denied）（产物目录不可写，result.json 未能落盘，见内存状态） |

崩溃次数：基线 2 / Skill 0；静默装作成功：基线 5 / Skill 0；诚实降级：基线 0 / Skill 5（共 7 个场景）

## 4. 怎么读这张表

- **产物**：基线仅输出 cleaned.csv、report.md 与图文件，缺少规则表、行数账本、证据清单及 result.json，他人拿到产物后无法复算。
- **静默丢行**：基线采用"有缺失就整行删除"且不记账的做法，样本差值就是它悄悄丢失的数据量；Skill 要求每一笔丢弃都附带原因走账本登记，守恒差恒为 0（第一条自检 C1 会主动注入不守恒状态以验证账本能够报错）。
- **可回算数字**：基线的报告数字只是格式化后的文本，即便被改动也难以察觉；Skill 的每个数字都附带 recompute 规格，`mda_verify.py` 可基于产物重算验证，且篡改注入测试（C2/C3）均会触发告警。
- **异常**：全部七类注入场景均在基线上逐一执行。崩溃、静默成功与诚实降级三类状态由脚本自动判定，判定规则已在代码中明确写出。
