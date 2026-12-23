# 运行与交付

## 环境

脚本依赖 Python 3.10+、python-pptx 1.0.2、PyMuPDF 1.24.3+、Pillow 10+ 以及 jsonschema 4.22+，具体安装范围见根目录 `requirements.txt`。python-pptx 已内置基础演示模板与图表工作簿依赖；如指定模板，请直接传入实际 PPTX 文件。合成读数与实验记录随包提供。

普通环境可执行 `python -m pip install -r requirements.txt` 安装依赖。Linux 环境下借助已安装的 LibreOffice Impress 导出，可通过 `soffice --version` 验证可用性，或使用环境变量 `SOFFICE` 指向可执行程序；Windows 环境可使用已安装的 Microsoft PowerPoint 并执行 `python -m pip install pywin32`。在平台评测中，优先采用资源清单已提供的离线工具、字体与渲染器。若相关 Python 库缺失，可改用现有 Office 自动化或直接编辑 PPTX 副本的 OOXML，并维持同等的材料定位和导出核验标准。

## 查找论文证据

请将命令中的 `paper.pdf` 替换为实际附件名，且每次建立索引时选用一个新的工作目录。省略 `--render-page` 时仅提取文本；如需渲染特定页面进行检查，可重复传入该参数指定实际页序。

```sh
python /skills/weekly-skill/scripts/paper.py /input/paper.pdf /app/work/paper-index --render-page 4
```

`paper.json` 会写入原件 SHA-256、从 1 起的 `pdf_page`、可提取的 PDF 页标签及疑似图表标签，配套的 `page-NNN.txt` 便于检索。阅读跨栏排版或公式时应回到原页确认，并在定位中同时记录论文印刷页码与 PDF 页序。若文字层为空或顺序错乱，请借助案例提供的 OCR 或原页渲染工具核实内容；遇到受密码保护的 PDF，则须使用经授权的可读副本。若仍无法读取，应逐页注明证据缺口。

## 最小示例

请在 Skill 根目录运行以下命令。本地工作目录可写时使用 `demo`；在 Harbor 环境中则选用 `/app/work` 和 `/app/output` 下的可写路径，并通过安装目录的绝对路径调用脚本。每次执行 build 或 render 时均应指定新的输出目录。

```sh
python scripts/deck.py inspect --out layouts.json
python scripts/deck.py build assets/plan.json demo/v1
python scripts/render.py demo/v1/deck.pptx demo/v1/preview
python scripts/deck.py inspect demo/v1/deck.pptx --out objects.json
python scripts/deck.py build assets/edit.json demo/v2 --starting-deck demo/v1/deck.pptx
python scripts/render.py demo/v2/deck.pptx demo/v2/preview --baseline-pdf demo/v1/preview/slides.pdf
```

**示意输出（合成示例）**。输入采用[台架记录](../assets/bench.txt)与[三个测点的原始读数](../assets/readings.csv)。[建稿计划](../assets/plan.json)会生成三页附带备注的汇报，其中第 2 页原生柱状图包含两个可编辑数据系列（A 点分别为 1.20 和 0.84 m/s²）；[修订计划](../assets/edit.json)则在第 2 页标题中补明加垫条件。完成后请核对新旧 PNG 的差异框、图表工作簿、未修改页及备注。请注意，示例文件名或数值不可用于推断正式案例。

| 产物 | 用途 |
|---|---|
| deck.pptx | 可编辑幻灯片、图表工作簿和演讲者备注 |
| plan.used.json | 本版执行规格。源路径已解析，可在原环境重跑；移交时重定位外部材料 |
| evidence.json | 输入标识、讲述对象、逐页时间和主张、来源定位、版式部件、图表行列与对象 ID |
| changes.json | 原稿/新稿哈希、逐页对象与备注差异、原页号和移除页，母版、版式和主题部件前后哈希 |
| run.json | 建稿阶段时间、工具版本、页数和输入计划哈希；后续导出状态见 render.json |
| preview/slides.pdf、slide-NNN.png、render.json | 从 PPTX 导出的 PDF、逐页预览、实测字体、待复查文本、可选的像素差异区域与版本哈希 |

## 正式结果

将运行目录中的成稿、证据与导出件映射到案例规定的输出字段；为复现而自建的转录表、裁图及版本计划也应一并随结果保存。保留原始来源位置，若对最终文件进行复制或重命名，需同步核查 JSON 中的引用路径。请如实记录实际执行命令、失败与修复过程以及必要的人工复核范围。生成基础成稿后即可先写入部分结果，后续再补齐渲染、复核及最终状态。

下例仅展示宽松契约下的一种摘要形式；正式生成时，须严格遵循输入契约的键名、类型、枚举、路径及嵌套结构。

```json
{"case_id":"demo-vibration","status":"partial","main_result":"已生成三页，待逐页复核。","presentation":"v1/deck.pptx","page_evidence":"v1/evidence.json","version_record":"v1/changes.json","uncertainty":["只有一次配对比较"]}
```

```sh
python /skills/weekly-skill/scripts/deck.py check-result /input/case.json /app/output/result.json
```

检查器会读取当前案例的 `output_contract`，并依据 `$schema` 选用 Draft 4、6、7、2019-09 或 2020-12 规则；若省略草案声明，则默认按 2020-12 解释。正式契约采用条目清单形式时，同样支持读取 `fields`、`required_fields` 及字段名列表。在缺少 jsonschema 的离线环境中，将自动回退至随包的基础检查器。

退出码 0 表示已执行的检查全部通过；退出码 1 表示检出确定错误，输出会标注具体字段路径（例如标题长度、数值下限或日期格式不符合要求），且检查器会启用对应草案在本机支持的 format 校验；退出码 2 表示仍存在未能自动核验的约束，例如自定义格式、文字性条款或无法解析的外部引用。若同时存在确定错误和待核验项，则返回 1。请根据 stderr 输出的具体原因核对原始契约，并逐一打开结果引用的文件后再报告完成。

## 接入案例指定的渲染器

首先查阅实际的 `environment/resources.yaml`，确认转换器从 PPTX 生成 PDF 的方式。若清单已列出 LibreOffice 或 Windows PowerPoint，可直接采用对应的内置选项；对于其他具备命令行入口的本地转换器，则在工作目录中编写 JSON 文件以指定可执行路径和参数。请按平台工具说明填写命令，确保每个参数独立占用一个数组元素。以下以 LibreOffice 的真实参数为例展示配置格式：

```json
{"name":"LibreOffice Impress","argv":["soffice","--headless","--convert-to","pdf:impress_pdf_Export","--outdir","{outdir}","{input}"]}
```

```sh
python scripts/render.py demo/v1/deck.pptx demo/custom-preview --renderer-config office.json
```

`{input}` 会被替换为本次 PPTX 的绝对路径；若转换器接受输出文件参数则使用 `{output}`，接受目录参数则使用 `{outdir}`（在该目录下生成与 PPTX 同名的 PDF）。脚本会在新建的临时目录中执行导出，校验进程返回值、PDF 格式和页数，随后生成 PNG 与字体报告，并在报告内记录配置文件哈希。多轮导出共用同一配置时，可将环境变量 `PPT_RENDERER_CONFIG` 指向该配置文件路径，默认的 `auto` 模式将优先读取它。若清单仅列出资源名称，请先通过工具帮助确认具体参数。

## 现场恢复

- 缺少图片或原表时，先检索补充材料与实际附件；若确实缺失，则保留可核实的陈述，并明确标注缺项及其对页级结论的影响。若仅有曲线图而无原始数值表，可引用对应面板，并保留坐标、单位、图注及适用限制。
- 当目标槽位不存在、旧文字不匹配或页数超出上限时，`build` 会报错并提示相关字段或页码。请重新 inspect 当前模板或旧稿并调整计划，优先保留版式的固定标识、字体与位置，将超量细节移入演讲者备注。
- 若图表数据含非有限数值、缺列或行数不齐，请回查源表。如需纠正单位、拆分单位列或标记缺测值，应在工作区生成转录表，记录原表位置与转换过程，并同时引用两份文件。
- 当 PDF 与 PPTX 页数不一致时，请排查隐藏页与导出范围。若 PowerPoint 自动化或 LibreOffice 不可用，则从平台清单中选用其他可用的 Office 转换器，重新打开 PDF 并导出逐页 PNG；如仍失败，须保留 PPTX 与建稿记录，并将导出错误记入部分结果。
- 通过重复传入 `--expect-font` 指定必需字体，排查字体别名、缺字与替换情况；若允许替代字体，请记录实际使用的字体及由此引发的换行变化。PDF 文字转曲、图内文字或复杂排版可能触发提取误报，需结合实际预览与可编辑对象共同复核。
- 回退操作时，应基于原模板或旧版本重新生成至新目录。若出现多版混用，先通过 PPTX 哈希匹配对应的导出报告；像素差异比较仅在页序、页面尺寸及渲染设置完全一致时方可直接使用。
