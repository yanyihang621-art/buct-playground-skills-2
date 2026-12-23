---
name: multistep-sci-data-analysis
description: 把一份原始科研表（CSV/JSON/SQLite）整理成可直接交回的组会材料：导入→字段对齐→清洗→统计→图表→报告，每一步均保留可重跑的证据（输入哈希、规则表、行数守恒账本、数字回算索引）。适用于"既要结果、也要计算依据"的多步骤数据分析任务。
---

# 多步骤科研数据分析 Skill

## 何时用

- 手里有一份（或多份）**原始实验表**和一句需求："缺失和重复怎么处理、几组之间有没有差异、适合画成什么图、能不能放进组会材料"。
- 需要的不仅是结论，而是**他人能够复算**的结论：清洗掉了多少行、按什么规则筛选、异常如何判定、报告中的每个数字从何而来。
- 数据来源可能是 CSV/TSV、JSON 行数组，或**真实 SQLite 库**（本 Skill 均支持读取）。
- 输入字段名可能与预期不同（`compressive_strength` / `strength` / `抗压强度`），或者表内并没有现成的分组列。

**不适用**：图像/信号/文本语料类数据；需要训练模型的预测任务；需要联网抓数的任务；Excel `.xls/.xlsx` 二进制文件（本包不依赖 openpyxl，遇到会明确报 `unsupported_format` 并提示转换方式）。

## 输入与输出

| 项 | 内容 |
|---|---|
| 运行时输入 | `/input/case.json`、`/input/task.md`，以及案例自带的数据文件（同目录或子目录） |
| 工作目录 | `/app/work`（检查点、中间态） |
| 产物目录 | `/app/output` |
| 结果元数据 | `/app/output/result.json`：含 `case_id`，并**逐项回填** `case.json` 里 `output_contract` 要求的字段 |

产物布局：

```
/app/output/
  report.md                 报告（正文数字全部由登记簿回填）
  result.json               结构化结果（契约字段 + 证据定位 + 状态 + 不确定性）
  results/cleaned.csv       清洗后的分析用表
  results/statistics.json   描述统计 / 分组比较 / 相关性
  results/ledger.json       行数守恒账本
  results/numbers.json      报告数字登记簿（每个数字带 recompute 规格）
  results/datasets.json     数据源清单与跨表对齐证据
  figures/*.svg (+*.png)    图表（SVG 必出，PNG 有 matplotlib 时额外导出）
  evidence/manifest.json    输入/产物/代码的 sha256 与版本
  evidence/inputs/          原始输入逐字节快照（含输入数据、case.json、task.md）
  evidence/run.log          运行日志
```

> **输入靠读取，不靠硬编码。** `case.json` / `task.md` 的结构并不固定：字段名、契约清单、目标列、分组方式与约束都在运行时给出。不要提前假设，也不要把某个案例的值写死。

## Workflow

1. **看现场**（30 秒内）：执行 `ls -R /input`，通读 `case.json` 与 `task.md`。重点记下三件事：数据文件位置、契约要求的字段，以及任务说明点名的变量（例如"比较 alcohol 与 flavanoids 的组间差异"——这句话就是分析目标）。
2. **跑管线**（一条命令完成，不要手写分析脚本）：
   ```bash
   python scripts/run_analysis.py --input /input --output /app/output --work /app/work
   ```
   管线按 S1 装载 → S2 读入 → S3 字段对齐 → S4 清洗 → S5 统计 → S6 图表 → S7 报告 → S8 自检 → S9 落盘 顺序执行。每个阶段成功后都会写入检查点；一旦失败，会记录 failed 事件并按 degrading 异常将状态降级为 `partial`/`blocked`（既不撤销已落盘产物，也不假装成功）。
3. **看状态**：`result.json` 的 `status` 应当为 `ok`；如果出现 `partial`/`blocked`，**务必先查 `anomalies`**，其中逐条列出了类型、严重级与处置动作。不得把 `partial` 当成 `ok` 交付。
4. **核契约**：确认 `contract.unresolved` 为空，且 `contract.fields` 的每一项都有对应值。若存在未解析字段，需在报告的"限制"一节如实说明，**切勿编造取值填充字段**。
5. **回算**：
   ```bash
   python scripts/mda_verify.py --output /app/output
   ```
   八项检查全部 `PASS` 方可交付（逐字核对报告数字与产物重算值）。
6. **交接**：一并提交 `report.md` 与 `result.json`，并说明 `evidence/manifest.json` 已记录输入哈希和代码版本、`evidence/inputs/` 已保存输入原始字节快照，任何人均可按第 2 步的命令复跑。如果运行环境导致快照未产出，请查看 `raw_snapshot.verification == "not_verified"` 与 `uncertainty.snapshot_note`（属于 soft 未核，不会据此将 status 降级）。

## 关键判断规则（照这个来，不要临场发挥）

- **行数守恒**：`rows_in == rows_out + 显式丢弃(带原因)`，逐阶段校验。所有丢行必须通过账本登记；一旦不守恒，即触发 `status=partial` 与 `row_conservation_violation` 异常。**这是防止"静默丢数据"的机器化防线。**
- **清洗优先级**（详见 `references/rules.md`）：类型转换(P0) → 整行重复(P1) → 主键重复(P2) → 目标列缺失丢行(P3) → 分组列缺失丢行(P4) → 常量列丢列(P5) → 高缺失列丢列(P6) → 数值列中位数填补(P7) → 异常值只标记(P8) → 取值域(P9) → 文本缺失保留(P10)。
- **重复记录默认只标记不删除**：重复观测可能是合法的重复实验，直接删除会改变样本量 n。如需删除，请在 `case.json` 中显式指定 `constraints.duplicate_policy="drop_all"`。
- **异常值默认只标记**：仅当 IQR 围栏与 MAD 双命中时才作标记并保留原值；`outlier_action` 可设为 `winsorize`/`drop`。
- **检验选择**：2 组且近似对称、n≥8、Levene 未拒绝等方差 → Student t；方差不齐 → Welch；前提不满足 → Mann-Whitney U。多组 → ANOVA 或 Kruskal-Wallis。选择依据统一写入 `statistics.comparisons[].decision`。
- **多重比较**：族内采用 Holm-Bonferroni 校正，避免"挑最显著那一对"。
- **没有类别分组列时**：利用数值列派生分箱列（`<col>_band`），将边界与方案写入规则表和字段字典，并标注 `derived: true`；**原始列保持不变**。
- **无表头 `.data`**：若字段数与后续数据行一致但首行以数字为主，则判定为无表头，保留全部数据行并自动合成列名（Iris→5 列、Wine→14 列、Concrete→9 列等已知画像，其余 `col_1..col_N`）；带表头或前导注释的文件沿用原有行为。
- **SQLite 选表**：优先使用显式 query/table；未指定时按数值列数、行数和表名匹配评分，自动跳过 `notes/readme/metadata` 等说明表，并把选择理由写入 `sqlite_meta.table_selection` 与 `result.json.sources[].sqlite`。
- **目标/分组**：任务文本中的自然语言列名（`petal length` / `compressive strength` / 中文别名）同样可以命中；低基数数值编码分组列（如 Wine `class=1/2/3`）按类别处理，默认不作为目标列，也不进入直方图、散点图或热力图等连续变量图。
- **报告数字**：正文禁止手写数字。每个数字都应先登记（获得 `Nxxx` 编号），再由渲染器回填；`results/numbers.json` 保留 `recompute` 规格以供回算。

## Validation

盲验时请按顺序执行以下 6 条核验，每条均明确了"查什么 / 怎么查 / 不过怎么办"：

1. **管线跑得通**
   查：`python scripts/run_analysis.py --input /input --output /app/output --work /app/work` 退出码 0。
   查：`result.json` 存在且 `status` ∈ {ok, partial, blocked}。
   不过：若 Python 报 `ModuleNotFoundError`，看 `references/environment.md`（本包**只用标准库**，唯一可选项是 matplotlib）；若是 `permission_denied`，换一个可写目录重跑。
2. **产物真的落盘**
   查：`report.md` > 500 字节；`results/cleaned.csv` 行数 = `result.json.row_counts.output_rows`；`figures/` 至少有 SVG。
   不过：缺文件说明对应阶段失败，去 `evidence/run.log` 找该阶段的报错原文。
3. **数字能回算**
   查：`python scripts/mda_verify.py --output /app/output` → 八项全 PASS，退出码 0。
   不过：`V3 数字与产物一致` 失败说明登记值与产物不符（有人手改过）；`V5 行数守恒` 失败说明有静默丢行。
4. **行数守恒**
   查：`results/ledger.json` 的 `conserved == true`，且每个阶段 `rows_in == rows_out + dropped_total`。
   不过：不一致就是清洗代码绕过账本改行列表，属高危缺陷，必须修而不是调参。
5. **契约齐全**
   查：`python -c "import json;d=json.load(open('/app/output/result.json'));print(d['case_id'], d['contract']['unresolved'], [k for k,v in d['contract']['fields'].items() if v is None])"`。
   不过：`unresolved` 非空 → 在报告里如实登记；`null` 字段 → 说明没产出对应证据，不要手填。
6. **异常不静默**
   查：`result.json.anomalies` 里每条的 `type/severity/handling` 都有值；`status` 与严重级一致（有 blocking 就必须是 `blocked`）。
   不过：若注入了空表/坏库/无权限却发现 `anomalies` 为空，说明识别点被绕过，属硬伤。

## 契约件与模板（R2 补充）

下列文件供 Agent 在运行时依据现场输入填写或参考，并非第二套管线；报告数字仍须通过 `numbers.json` 登记后回填。

- `templates/clean_plan.template.json`：`case.json` 的最小计划形态（数据集、target/group、constraints、output_contract）
- `templates/stats_plan.template.json`：目标/分组、检验偏好、效应量与报告位数（`method=auto` 时实际选择仍由 `mda_stats.py` 写 `decision`）
- `templates/figure_plan.template.json`：图型、轴、分组与选型理由（实际导出由 `mda_viz.py` 完成）
- `templates/report_template.md`：报告 9 节结构与 `<<Nxxx>>` 占位符示例
- `templates/output_contract.template.json`：常见契约字段清单
- `references/method_selection.md`、`references/caption_statistics.md`、`references/qa_checklist.md`、`references/missing_codes.csv`、`references/unit_conversions.csv`：方法选择速查、图注统计要素、交付前 QA、缺失码与显式单位换算表
- `schema/result.schema.json`：`result.json` 顶层契约（`schema/id/status/row_counts/contract/anomalies/...`）

**自检脚本（覆盖 60 项，含 11 类异常注入、篡改/快照注入与 37 项修复回归）**：

```bash
python tests/selftest.py            # 期望输出：共 60 项：通过 60，失败 0；退出码 0
```

## Failure modes

| 症状 | 动作 |
|---|---|
| `ModuleNotFoundError: matplotlib` | 不影响：图表用纯标准库写 SVG，PNG 只是可选预览 |
| `status=blocked` + `empty_table` | 输入是空表/0 字节；报告已写明"该数据源不可用"，不要重跑到出结果为止 |
| `status=partial` + `type_mismatch` | 某些列有不可解析值，已按缺失处理；报告第 8 节会列出列名与条数 |
| `missing_column` | 先看 `detail.resolved_to`（同义列救援）；`resolved_to` 为空才说明真的没有该列 |
| `db_connect_failed` | `detail` 里有路径与 SQLite 原文；换成 CSV 或修路径后重跑，不要"猜一个表名"硬连 |
| `permission_denied` | 产物目录不可写；换目录或修权限。本次运行不会写出半成品假装成功 |
| `division_by_zero` | 组内方差为 0 / 分母为 0，检验不可定义；结果里是 `null` 而不是 `inf`，报告写"无法判定" |
| 报告里出现 `<<N0xx>>` | 渲染未完成（模板残留）；`mda_verify` 的 V2 会报红 |
| `V3 数字与产物一致` 失败 | 有人改了 `numbers.json` 或产物；以产物为准重跑管线，不要改登记簿迁就 |
| 目标列选错（`target_method=fallback_last_numeric`） | 在 `case.json` 的 `datasets[].target` 显式声明后重跑；报告"限制"里已标出低置信度 |

## 文件地图

```
SKILL.md                    本文件（入口）
README.md                   安装/复跑/用真实数据复跑
SUBMISSION.md               任务、方案、实测效果
references/                 字段字典、清洗规则、异常处置、环境依赖、契约解析、创新点；R2 增补方法选择/图注统计/QA/缺失码/单位换算速查
templates/                  R2 契约件：clean/stats/figure 计划、报告模板、output_contract 模板
schema/                     R2 result.json 顶层 schema
scripts/                    run_analysis + 10 个模块（只用标准库）
examples/                   最小示例、示意输出、数据生成器
tests/selftest.py           60 项自检（端到端 + 负向注入 + 修复回归 + 包体）
evidence/baseline_vs_skill/ 公平对照实验（可复跑）
```
