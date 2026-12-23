---
name: scientific-data-cleaner
description: >-
  Deterministic scientific table cleaning and cell-level QC engine (CSV/TSV).
  Repairs UTF-8/UTF-16/BOM, zero-width, full-width, and scientific-notation
  issues; separates true zero from missing/sentinel/ND/<LOD without silent
  imputation; performs reversible Decimal SI unit and interval/± affine
  conversions; resolves duplicate keys order-independently with row lineage;
  and validates output contracts.
license: MIT
metadata:
  version: "6.0.0"
  compatibility: "Python 3.9+ standard library"
---

# 科研数据清洗与单元格级质控引擎（v6.0.0）

先阅读 `case.json`、数据字典及清洗工单，确认表格属于**已发表论文汇总转录表**还是**独立原始实验记录**。所有清洗规则均采用声明式驱动，每一行与每个异常单元格都可回溯至原值、规则编号和去重去向，绝不做静默插补。

## 一、标准 3 步闭环（`init` → 精修规格 → `build` → `verify`）

全程保持 `/input` 与技能目录只读，独立指定工作目录和输出目录（预算 64 req / 900s）：

```bash
SKILL_DIR="${SKILL_DIR:-/skills/weekly-skill}"
INPUT="${INPUT:-/input}"
CASE="${CASE:-$INPUT/case.json}"
WORK="${WORK:-/app/work}"
OUT="${OUT:-/app/output}"
ENGINE="$SKILL_DIR/scripts/clean_engine.py"
SPEC="$WORK/clean-spec.json"

# 1) 只读画像（UTF-8/UTF-16 BOM/零宽/全角/长ID/重复键），并写早期 partial 检查点
python3 -B "$ENGINE" init --case "$CASE" --input "$INPUT" --work "$WORK" --output "$OUT"
cp "$WORK/clean-spec.starter.json" "$SPEC"

# 2) 执行声明式清洗、行/单元格对账、生成质量报告与复现脚本
python3 -B "$ENGINE" build --case "$CASE" --input "$INPUT" --work "$WORK" --output "$OUT" \
  --spec "$SPEC" --index "$WORK/material-index.json"

# 3) 独立核验输入不可变性、产出清单与交付哈希
python3 -B "$OUT/verify_delivery.py" --input-dir "$INPUT" --report "$WORK/delivery-review.json"
```

完成 `init` 后，先查看 `$CASE`（`case_id`、`output_contract`、`status` 枚举）、`$WORK/profile-summary.md` 与 `$WORK/corpus-digest.md`，再据此精修 `$SPEC`（切勿直接照搬 starter）。完整字段模板见 [assets/clean-spec-template.json](assets/clean-spec-template.json) 与 [references/domain-rules.md](references/domain-rules.md)。

## 二、核心清洗铁律（`$SPEC`）

1. **五态分离与零值守卫（零静默插补）**：实测零（`0`/`0.0`/`0 mW`）一律保留为真实数值——即便 `sentinel_values`/`missing_codes` 误列了零，在未显式设置 `"documented_zero_code": true` 时也绝不抹零；空白记为 `missing_entry`，经确认的无效码记为 `invalid_sentinel`，未检出记为 `not_detected`，截尾限（`< 0.50 mg/L` / `> 100`）记为 `below_LOD`/`above_ULOQ`（搭配 `"preserve_censored_bound": true` 可保留换算后的边界列 `*_bound`）；越界值保留原样并标为 `OUT_OF_BOUNDS`。
2. **可逆十进制 SI 换算、区间与不确定度保真**：严格区分 `mW` ≠ `MW` 等 SI 大小写；支持排版科学计数法（`1.20×10⁻³ mW`）、保留 `m²`/`cm⁻²` 等单位幂次、可选 `"preserve_trailing_zeros": true` 及有理数逆运算校验；区间（`10 – 20`）和不确定度（`12.4 ± 0.8`）均保留双分量而不塌缩为中点，仿射偏移仅作用于区间端点、绝不叠加到 `±` 误差宽度上；行内单位与 `unit_column` 冲突时标为 `UNIT_CONFLICT` 并保留原值。
3. **顺序无关主键去重与长 ID/前导零保护**：`>=16` 位整数 ID、带前导零编码（`000` ≠ `0`）及主键列应设为 `identifier_or_text`；主键缺失或含哨兵码的行永不合并；`dedup_policy` 支持 `most_complete`（基于内容的确定性平局裁决，反转行序后结果保持一致）、`authority`（需配合 `authority_column`/`authority_order`）、`consistent_superset`、`hold`（冲突行全部标为 `UNRESOLVED_DUPLICATE_CONFLICT` 并保留，绝不伪造拼接行）及 `key_aliases`/`key_rules`，去重血缘全量写入 `record-map.csv` 与 `cleaning-audit-log.csv`。
4. **日期与损坏文件隔离**：无歧义日期统一转为 ISO `YYYY-MM-DD`，月日歧义保留原文并标为 `AMBIGUOUS_DATE`；不可读或损坏文件记入 `exceptions[]`，绝不臆造数据。

## 三、`output_contract` 合规与交付核对

- **精确契约映射**：`result.json` 会自动锁定 `case_id` 与 `status` 枚举；自定义的 `required_fields` 可写入 `contract_fields`（或 `result_extra`）；单表场景会自动镜像 `cleaned_table.csv`/`cleaned.csv` 与 `cleaning-audit-log.json`，其余自定义文件通过 `file_map` 定向映射。
- **软告警与硬失败分离**：保留待核的歧义单元（`AMBIGUOUS_DATE`/`UNIT_CONFLICT`/`UNRESOLVED_DUPLICATE_CONFLICT`/`[zero_sentinel_guard]`）仅写入 `warnings[]` 与审计报告，不会将 `status` 降级；仅当存在未处理表、缺失必交件、行对账失败或契约非法时才标为 `partial`。
- **交付抽检**：核对 `validation.json`（`passed=true`）、`record-map.csv`（`rows_raw - dedup_removed == rows_cleaned`）、`quality-summary.json`、`cleaned/` 及 `data-quality-report.md`；需要独立复算时可执行 `reproduce_clean.py --rebuild-dir`。
