# 学术 PPT 生成与编辑 Skill：`academic-pptx-generate-edit`

赛题：学术 PPT 生成与编辑（`ppt-6ad93034`）。入口 [`SKILL.md`](SKILL.md)，脚本 `scripts/pptkit.py`。

## 用途
在既定模板上依据研究材料生成汇报稿，或在起始稿上按指令进行局部编辑（修正错误数值、切换受众或语言、压缩与扩写、增删与重排页面、插入论文原图），并同步保留逐页差异、版本归档及回退记录。针对的常见痛点包括：修改单页时误伤母版与后续页面、数值凭印象取整、使用占位图替代原图、导出后发生溢出或裁切，以及多轮迭代后难以追溯最终交付版本。

不覆盖范围：论文精读与综述撰写、数据可视化算法实现、文案润色及 PPT 软件本身开发。

## 依赖
- 仅依靠 Python 3.8+ 标准库即可运行核心流程（无需 python-pptx 或额外 pip 依赖）。可选依赖包括 LibreOffice（用于导出 PDF；缺失时生成明确标注的纯文本预览 PDF）、poppler（pdftotext/pdftoppm/pdfinfo/pdffonts）及 Pillow（用于裁图与生成缩略图）。
- 实际检测到的工具及其可用状态会被自动写入输出记录。

## 工作流程
1) 阅读 case/workorder，明确运行模式（生成/编辑/改编）、页数、受众及必保留页面；2) 执行 `material` 与 `inspect` 梳理模板及起始稿，并用 `extract` 将起始稿导出为可编辑计划与媒体文件，同时归档 v0；3) 写入 partial result；4) 在 edit_plan.md 中逐页记录角色、来源、操作与理由；5) 编写 plan.json：保留页采用 `{"keep": k}`（可配合 set/replace/notes），新页选用模板版式；6) 串联执行 build(--base)→render→check→verify→diff，每次重建归档至 versions/v<k>.pptx 并追加 change_log.md；7) 生成满足契约字段的完整 result.json。

## 命令
详见 `references/` 目录下的命令表与规则文档；最小示例位于 `examples/`（内容为虚构 EXAMPLE），自测可运行 `python3 tests/selftest.py`。

## 输出
`/app/output/result.json`（完整保留 case.json 中的全部 output_contract 字段及原始 case_id，如实填写状态）以及任务要求的成品文件、检查报告、来源映射与复跑脚本。

## 限制
所有自动判定逻辑（如溢出估算、OCR 定位、颜色吸附及裁图框检测）均属启发式方法，结果会完整写入记录以便人工复核；无法完成的项目统一记入 exceptions，不作任何伪造。

## 维护
版本 1.0.0（2026-12）。MIT 许可。
