# 本地修订说明

## 6.0.0

- 延续 `v4.0.0` 的严格规则校验（`_check_rule`）、`record-map.csv` 行血缘与 `reproduce_clean.py --rebuild-dir` 独立重建核验，并整合多项关键保真增强：
  - **零值与带单位零守卫**：即便 `sentinel_values`/`missing_codes` 误列了 `0`/`0.0`，只要未显式声明 `documented_zero_code: true`，便不会清除真实零值或 `0 mW`/`0.00 mg/L` 等带单位零测量，同时输出非阻断性的 `[zero_sentinel_guard]` 提示。
  - **顺序无关去重与冲突账本**：引入 `authority`、`consistent_superset`、`hold` 策略以及 `key_aliases`/`key_rules` 字典键映射；`most_complete` 采用纯内容确定性排序（行序反转后结果完全一致），冲突组保留 `UNRESOLVED_DUPLICATE_CONFLICT` 标记而不伪造混合行，并同步记录逐列差异与 `record-map.csv`。
  - **区间/不确定度仿射换算与可逆科学计数法**：区间（`10 – 20`）和不确定度（`12.4 ± 0.8`）保留双分量，仿射偏移仅作用于区间端点、绝不叠加到 `±` 误差宽度；支持 `parse_reversible_measurement` / `roundtrip_convert_measurement` 有理数逆运算校验、`preserve_trailing_zeros`、`preserve_censored_bound`（`*_bound` 列）、`>=16` 位长整数 ID 与前导零保护，以及 UTF-16 文件零宽字符/CRLF 检测修复。
- 将 `SKILL.md` 精简至 ~63 行，减轻高负荷清洗任务的上下文开销。

## 4.0.0

- 将软性复核提示（待核单元格 `review_cells`、未映射单位提醒、保留冲突键及叙述性 overclaim 提示）与硬性交付故障解耦：软告警写入 `warnings[]` 与审计报告，避免将完整有效的清洗交付误降级为 `partial` 或阻断 `verify_delivery.py`。
- 新增 `file_map` 与 `contract_fields`/`result_extra` 契约映射，可将产出文件与字段精准映射至自定义 `output_contract`。
- 将 `SKILL.md` 升级为包含最小工作规格和契约清点的自包含执行剧本，并补充软告警与自定义契约回归单测。

## 未检出记录的单位

通过列级 unit_aliases 声明有依据的单位别名，并保持 SI 前缀大小写敏感。针对未检出、低于检出限或缺失条目，仅统一等价且同尺度的已知标签，保留原状态与空数值，不得基于空单位补造测量。CSV 审计与 JSON 的 entries 保持逐行对应。

## 3.4.0

在同一主键下按明确规则执行合并时，逐列记录被舍弃的原值、保留值与两行位置。真实零值、未检出和低于检出限分开保存，等价单位别名不得改变数量级。

将同一编号下读数为 5、6 的两条记录设为保留首行时，清洗表保留 5，审计表可按来源行追查到被舍弃的 6；移除指定保留策略后，应确认两条冲突行均被保留。

## 3.4.1

量值 1.20×10⁻³ mW 可准确换算为 0.0000012 W；可抽查审计记录中的原文，并确认 m² 等单位仍保留原义。
