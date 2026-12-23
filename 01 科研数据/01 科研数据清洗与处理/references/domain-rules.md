# 字典、量值与记录去向

## 先确定一行的含义

单位、主键与缺失码由工单、数据字典和源表脚注共同界定。请先注明数据来源是论文汇总、转录记录还是独立试件，并对照列名与原始字符，严格区分编号 000、文字类别 NA、空单元格和实测零值。

`table_rules` 中的每个对象对应一张输入表：`table_rel` 相对于输入目录定位，`output_name` 须在清洗子目录内保持唯一；`column_rename_map` 指向新列名，`primary_key_columns` 与 `unit_column` 均引用原列名。当两个字段互换名称时，仍以原列名各自绑定规则。

## 按列记录量值

下方示例将摄氏温度换算为开尔文。换算按测量值先乘 `factor` 再加 `offset` 执行；仅含乘法换算时直接填写系数即可。原值 0 °C 换算后为 273.15 K。

```json
{
  "column": "temperature",
  "role": "numeric_metric",
  "unit_column": "temperature_unit",
  "target_unit": "K",
  "unit_conversions": {"°C": {"factor": 1, "offset": 273.15}, "K": 1},
  "sentinel_values": ["-999"],
  "physical_min": 0,
  "rule_id": "TEMP-01",
  "rationale": "The source dictionary records temperature in °C or K."
}
```

- `significant_digits` 用于按有效数字控制输出精度，而物理范围判定始终基于舍入前的目标单位数值；若精度或测量分辨率不明，请保留原始精度。
- 单位列会随数值同步更新；若工单要求保留原单位列，请设置 `preserve_raw_unit_column`，并在结果列名或字典中注明目标单位。共用同一单位列的指标须采用一致的目标单位，存在冲突时应先拆列。
- `UNIT_CONFLICT` 表示行内后缀与单位列不一致，`UNMAPPED_UNIT` 表示缺少换算条目，`MISSING_UNIT` 表示缺失应有单位。仅在确认缺失单位即为目标单位时，方可启用 `assume_target_if_unit_missing`。
- 将 `role` 设为 `date` 后，无歧义日期会标准化为 ISO 形式；若无法确定月日顺序或日历本身无效，则保留原文供人工复核。

## 分清缺失和删失

| 字段含义 | 结果记录 |
|---|---|
| 测量零 | 作为数值参与换算和范围核对 |
| 空白 | `missing_entry` |
| 字典规定的无效码 | `invalid_sentinel` |
| 未检出，如 ND | `not_detected` |
| 低于检出限或定量限，如 <LOD | `below_LOD` |
| 超出物理范围 | 保留数值并在 `*_qc_flag` 记录 `OUT_OF_BOUNDS` |

`review_sentinel_candidates` 汇集了源表中识别出的候选码。设定物理范围后，候选列表中越界的数字会被视作无效码处理，因此应先移除未经字典确认的候选，使普通越界值仅保留并打标。`sentinel_values` 仅填写已确认的码。带有小于阈值的记录会保留原始限定信息；后续如需开展删失数据分析，仍应回查审计表。

## 决定能否合并

编写 `dedup_policy` 时建议以完整键精确匹配为起点。启用 `normalize_key` 会放宽大小写、空格和连字符匹配，须有字典依据；若复合键策略开启了 `match_case_variants_with_identical_data`，则仅在其余清洗字段与标记完全一致时才合并大小写变体。

任一段主键缺失的记录都会分别保留。若未指定 `keep` 且同键记录存在冲突，请查看 `retained_conflict`；若已明确保留规则，则可选用 `first`、`last` 或 `most_complete`。精度、单位及质控标记同样会参与合并判定。

可由 `record-map.csv` 的 `source_record` 依次追至 `canonical_record` 和 `clean_record`，而 `cleaning-audit-log.csv` 则记录更细粒度的字段变更。复核步骤见[执行说明](../SKILL.md)中的命令。

## 单位、缺失与重复记录

通过列级 unit_aliases 声明有依据的单位别名，并严格区分 SI 前缀大小写。对于未检出、低于检出限或缺失记录，仅统一等价且同尺度的已知标签，同时保留状态和空数值，不得凭空单位补造测量。CSV 审计记录与 JSON 的 entries 保持逐行对应。

在同一主键下按明确规则执行合并时，逐列留存被舍弃的原值、保留值及两行位置。真实零值、未检出和低于检出限分别保存，等价单位别名不得改变数量级。

## 按需独立复现

当工单明确要求复跑、关键结果存疑或发布前需开展独立复核时，可沿用主流程变量并在空目录执行下方命令。由于完整重算耗时较长，日常验收使用主流程第三条命令即可。

```bash
python3 -B "$OUT/reproduce_clean.py" --input-dir "$INPUT" --rebuild-dir "$WORK/recheck"
```
