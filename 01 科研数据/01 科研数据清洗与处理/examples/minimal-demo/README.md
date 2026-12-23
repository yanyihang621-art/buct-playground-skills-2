# 科研转录表清洗与质控合成示例

该合成水质表共包含 7 条转录记录；字典允许将 S-001 和 s 001 视作同一标识，按完整度合并后保留 6 行。500 ug/L 换算为 0.5 mg/L，实测 0 得以保留，pH 16.8 附带越界标记。

在技能根目录执行 `python3 -B examples/run_demo.py ../demo-01` 即可复现，示例采用[这份规格](../../assets/clean-spec-template.json)。

请在 `output/cleaned/published_aggregate_cleaned.csv` 查看 S-003 至 S-006，并通过 `output/record-map.csv` 核对前两行的去向。`replay/` 下的清洗表和审计记录应与初次输出保持一致。

换用实际业务数据时，请依据工单重新核对字段定义、数值规则和交付清单，详见[使用说明](../../SKILL.md)。
