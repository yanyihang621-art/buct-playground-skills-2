# 科研转录表清洗与质控

版本 4.0.0 · MIT

将存在乱码、混合单位、缺失码及疑似重复的科研转录表整理为可追溯的分析表。流程逐条记录原始行去向，核验真实零值、检出限与单位，并通过 `contract_fields` 和 `file_map` 支持契约自适应交付。

## 本地试用

请在技能根目录运行以下命令，末项填入一个新的或空的外部目录（Windows 下可将 `python3` 替换为 `python`）：

```bash
python3 -B examples/run_demo.py ../demo-01
```

该合成水质表包含 7 条转录记录。数据字典允许将 S-001 和 s 001 视作同一标识，按完整度合并后保留 6 行；其中 500 ug/L 换算为 0.5 mg/L，实测 0 得以保留，pH 16.8 则附带越界标记。

可在 `output/cleaned/published_aggregate_cleaned.csv` 查看 S-003 至 S-006，并在 `output/record-map.csv` 核对前两行的去向。`replay/` 下的清洗表和审计记录应与初次输出完全一致。

运行环境要求 Python 3.9+ standard library。随包示例将输入、工作文件和交付产物分别置于 `input/`、`work/` 与 `output/` 中；命令会自动检查产物，失败时保留现场以便排查。

## 使用自己的材料

请按 [SKILL.md](SKILL.md) 完成初始化并编辑本次规格，填写时可对照[规格示例](assets/clean-spec-template.json)和[字段说明](references/domain-rules.md)。

- [复核指南](REVIEWER_GUIDE.md)说明如何由交付结果开始逐层回查。
- [测试说明](benchmarks/BENCHMARK.md)列出本地回归与专项检查命令。
- [任务与交付](SUBMISSION.md)概述适用边界与实际价值。

## v4.0.0 升级亮点

- 软告警（待核单元格、叙述性 overclaim 提示及未映射单位提醒）统一记录至 `warnings[]` 与审计报告，避免将完整有效的清洗交付误降级为 `partial` 或阻断 `verify_delivery.py`。
- 新增 `file_map` 与 `contract_fields`/`result_extra` 契约映射能力，灵活适配自定义 `output_contract` 的文件名与字段要求。
- 完整保留十进制单位换算、SI 大小写守卫、科学计数法解析、五态缺失分离以及 `record-map.csv` 逐行溯源。
