# SUBMISSION — 学术 PPT 生成与编辑（ppt-6ad93034）

## 好任务
在既定模板上依据研究材料生成汇报稿，或在起始稿上按指令完成局部编辑（修正错误数值、切换受众或语言、压缩与扩写、增删与重排页面、插入论文原图），并完整留存逐页差异、版本归档与回退记录。针对的常见痛点包括：修改单页时误伤母版和后续页面、数值凭印象取整、使用占位图替代原图、导出后发生溢出或裁切，以及多轮迭代后难以追溯交付版本。

不覆盖范围：论文精读与综述撰写、数据可视化算法实现、文案润色及 PPT 软件本身开发。

## 好作品
- 入口 `SKILL.md`：采用编号工作流（每步列明准确命令与产物路径），配套时间闸门、Validation 清单及 Failure modes 表。
- `scripts/pptkit.py`：原创的标准库实现脚本，涵盖 PPTX 读写、渲染、检查、核对与差异比对。
- `references/`：命令表与规则文档；`examples/`：虚构最小示例（标注 EXAMPLE）；`tests/selftest.py`：不依赖二进制样例的独立自测。

关键流程：1) 阅读 case/workorder，明确运行模式（生成/编辑/改编）、页数、受众及必保留页面；2) 执行 `material` 与 `inspect` 梳理模板及起始稿，并用 `extract` 将起始稿导出为可编辑计划与媒体文件，归档 v0；3) 写入 partial result；4) 在 edit_plan.md 中逐页记录角色、来源、操作与理由；5) 编写 plan.json：保留页采用 `{"keep": k}`（可配合 set/replace/notes），新页选用模板版式；6) 串联执行 build(--base)→render→check→verify→diff，每次重建归档至 versions/v<k>.pptx 并追加 change_log.md；7) 输出满足契约字段的完整 result.json。

方法改进：`--base` 编辑模式可保持保留页原有几何与图片，仅修改指定文字或备注，并支持复制、重排与删除；`diff` 输出逐页 new/edited/unchanged/moved/deleted 状态、文字差异及版式与格式指标变化；`verify` 通过逐个数值回查源文定位防止误改，并核对总时长是否匹配目标分钟数；`figcrop-all` 支持一次性裁剪论文全部图表；版本文件与变更日志则保障任意历史版本可回退。

## 好效果
在本地模拟评测环境（python:3.11 + LibreOffice + poppler + tesseract，无 python-pptx；DeepSeek-v4.1-flash，64 次/900 秒/16k）中开展了“中期检查起始稿编辑”对照测试：依据论文 Table 2 修正第 4 页错误数字（24.03% → 25.03%）、删除第 6 页、在第 4 页后插入含论文 Figure 6 原图的 CIFAR-10 页面、新增基于论文依据的“局限与讨论”页、仅更新第 1/2 页备注，并为全部页面补齐讲稿。采用本 Skill 的 Agent 在 429 秒内完成任务且 check 全部通过，逐页 diff 精确呈现 1 页改数字、2 页新增、1 页删除、其余仅改备注，同时完整保留 v0..vN 版本文件与变更日志。在另一大模型（qwen3.8-max）的盲评中，基础 Agent 得 85 分、本 Skill 得 87 分；针对评审指出的“时长计划未精确等于 8 分钟”和“result.json 未内联检查结果”两点问题，均已在 1.0.0 版本中完成修复（verify 强制核对时长、result 内联 compliance_checks/content_map）。

限制：上述结果来自自建对照案例，不代表平台正式案例评分；评审依赖大模型盲评，结果可能存在一定波动。
