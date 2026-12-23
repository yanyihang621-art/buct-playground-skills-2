# 挑战提交说明：科研绘图 · 系列图的素材与风格统一

- 挑战：`challenge-c6011c12`
- 作品：**Series Forge 1.1.0** — 科研系列图素材复用与风格统一 Skill
- 公开仓库地址已移除
- 入口：`SKILL.md`；工具：`scripts/series_forge.py`；自测：`examples/`

## 好任务

系列图是科研表达中十分常见、却容易被“生成单张漂亮图”掩盖的难题：同一组机制图、流程图或实验
示意图需要在论文、答辩及项目汇报之间反复复用，但往往会在字体、配色、对象画法、图标、箭头、线宽和背景上
逐渐漂移；每当新增一张图或替换一个对象时，整组图稿又得重新对齐。若直接把每张图交给生图模型重画，则容易
丢失标签、对象数量、布局方向与科学关系，甚至产出难以编辑的位图。

本任务将这些约束整合到一起，要求构建一个可复用的 Skill：

1. 基于给定的 `style.json`、现有系列图、素材映射与术语表，统一对象画法、图标、配色与字体；
2. 在新增或替换其中一张图稿时，持续沿用已确认的素材与样式规则；
3. 严格保留原有的科学内容、标签、布局方向与节点/对象数量；
4. 同步交付可编辑图稿与可复用配置，而非一次性的“抽卡”产物；
5. 在官方 DeepSeek Harness 与预算限制下真正做到可运行、可验收。

它的核心价值在于把“审美一致性”转化为**可执行的规则、可保存的配置和可检查的约束**，既面向生图模型，
也兼容可编辑矢量交付，具备清晰的复用场景与可验证的成功标准。

## 好作品

### 设计总览

**Series Forge** 以“样式锁定 + 内容锁定 + 素材复用 + 验证交付”为核心骨架，并将新增图拆分为两条路线：

- **确定性矢量路线（默认且优先）**：覆盖已有 SVG 的改版、素材替换、术语统一及基于素材编排的新增图。
  其优势在于产物可编辑、内容准确，标签、节点数与布局方向完全可控。
- **生图模型路线（按需使用）**：面向确实需要新绘制的科学插画、纹理或无法由现有素材组合出的内容。首次 `apply`
  会为对应图稿生成 `image_model_requests.json`；Agent 调用运行时工具并核对内容后，回填
  `generated_svg`/`generated_image` 并重跑，方可推进至完成态。

v1.1 重点补齐了此前容易忽略的三类问题：**必需新图被静默遗漏**、**素材与系列图同目录时的分类误判**，以及
**必需输出文件/字段名与脚本默认名不一致**；同时也将 CSS 作用域、CSS 变量与对象标签回退纳入了样式与素材链路。

### 关键能力

1. **发现、分型与必需新图识别**
   - 递归发现实际输入：系列 SVG、`style.json`、`assets_map.json`、`terms.csv`、素材、`output_contract`。
   - 系列与素材同目录时，优先按 stem 中的 `series` 与 `assets_map`/目录关系区分，避免把
     `sample_tube.svg`、`incubator.svg` 等素材误当系列图；分类依据写入 `series_detection`。
   - `assets_map` 支持扁平、条目列表、按图/按素材嵌套，也支持 SVG/PNG 等素材引用。
   - 对比 `output_contract.required_files` 与输入发现：输入中不存在的必需 `series_*` 图会生成
     `mode=image` 占位与 `new_figure_hints`，避免“少交一张新图”而不自知。

2. **宽松样式锁与 CSS 样式**
   - 识别常见调色板、背景、文字、字体、字号/字重、描边、连接线、虚线、对象角色；无法识别的字段
     保留在 `raw_style`，用 `style_overrides` 严格补全。
   - 解析 SVG `<style>` 的标签/类/id/属性选择器，支持后代与子代作用域以及 `:root` CSS 变量、
     `var(--x, fallback)`、命名颜色和 `hsl()`；restyle 用内联样式覆盖旧规则，使旧 class 不会“赢回来”。
   - 同一对象跨图使用同一主色/描边；标题/正文/标签字号、连接线、箭头和背景统一。

3. **对象级素材复用与内容保持**
   - 支持 `use_assets: "matching"`、素材键数组、显式 `replace_assets`；对象 id/class/data-object 可匹配。
   - 无稳定 id/class 时，回退到“组内标签 ↔ 素材键”的最近祖先行组，并补稳定 id/data-object；匹配方式
     记录在 `asset_replacements[].match`（`id_or_class` / `label_ancestor`）。
   - 替换只改对象组里的图形叶子，保留标签、位置/变换和箭头；素材成为嵌套矢量 `<svg>`、仍可编辑；
     自动去掉素材背景、给内部 id 加前缀，无法定位时记录 `bbox_unavailable` 而不假装成功。
   - 文本多重集合（应用术语映射后）与 viewBox 内容核对，绝不擅自增删标签、对象或连接。

4. **compose 与 image 两条新增图路线**
   - `compose`：从 `objects`/`edges`/`layout` 生成可编辑新图，支持横向/纵向/矩阵、卡片、显式坐标、
     顺序连接，标签/标题/图注均为 `<text>`；适合可由给定素材和关系组成的新图。
   - `image`：需要生图模型时，`apply` 生成请求文件，列出 prompt、风格板/参考图、素材、对象/标签、
     画布、目标输出和验收项；生成后回填 `generated_svg`（优先，可继续样式化）或 `generated_image`。
   - 位图回填会用 data URI 嵌入 self-contained SVG，不再引用本机 `file://`，但诚实保持 `partial`，
     不把它说成完全可编辑的矢量科学内容。

5. **术语与图示复用**
   - 解析常见 `terms.csv` 的旧/新词列，应用到文本与相关属性，记录实际替换次数与期望文本核对。
   - 保留 viewBox 和对象关系；术语无法确定时由 `terms_map` 显式指定，不擅自改科学含义。
   - 新增图优先继续使用同一份 `style_config.json` + `asset_map.json`，不重新定义风格。

6. **验证、契约与报告**
   - `verify` 检查字体族、字号集合、描边宽度、背景、非调色板颜色、同一对象跨图配色一致、
     内容保持、PNG、`required_fields` / `required_files` 与 `result.json` 哈希。
   - 契约支持常见字段/文件别名，例如 `assets_map`、`style_lock`、`styles`、`asset_mapping`、
     `image_files`、`asset_map.json` ↔ `assets_map.json`、`style.json` ↔ `style_config.json`、
     `terms.json` ↔ `terms_applied.json`、`manifest.json` ↔ `figure_manifest.json`；仍缺失的才进入
     `contract_gaps` 并降级状态。
   - 输出 `result.json`、`verification.json`、`report.md`、`figure_manifest.json`，并给出可复用的
     `style_config.json`、`asset_map.json`、`terms_applied.json`；pending 的 image 图及其请求文件
     会在结果和报告中明确标记，不会被算作完成。

7. **运行期约束友好**
   - 仅依赖 Python 标准库；确定性步骤节省 64 次模型请求与 900 秒预算。
   - PNG 预览自动尝试 cairosvg / rsvg-convert / Inkscape / ImageMagick / Edge/Chrome；不可用时记录，
     不把缺预览标成 completed。
   - 不硬编码案例路径、图数、对象数量或固定文件名；全部从实际输入发现，并允许 plan 覆盖。

### 交付物

- Agent 入口：`SKILL.md`（frontmatter + 工作流 + 生图边界 + 交付清单）；
- 工具：`scripts/series_forge.py`（`inspect` / `draft-plan` / `apply` / `verify`）；
- 参考资料：`references/`（工作流、计划 schema、样式锁、素材/术语、生图模型、验证交付、排障）；
- 自测：`examples/`（合成输入、restyle+assets 计划、compose 计划、复现说明）；
- 原链接已隐去。本提交包全部为纯文本，不含二进制/凭证；
- 不依赖任何预制官方测试输入/输出；示例全部为自备合成数据。

## 好效果

### 本地自测结果（合成案例）

基础案例是一个实验室工作流系列：两张风格不一致的现有 SVG（不同字体、配色、圆角、线宽、箭头、
术语）+ 目标 `style.json` + 三个素材 SVG 与 `assets_map.json` + `terms.csv` + 输出契约。完整跑了：

1. `restyle` 两张已有图：统一字体/字号/标题粗细/背景/调色板/线宽/连接线/箭头大小/对象配色；
   替换为给定素材、应用术语、保留标签、对象位置和箭头；
2. `compose` 生成 `series_c`：用同一套素材与 style lock 生成横向流程新图；
3. 生成可编辑 SVG、PNG 预览、`style_config.json`、`asset_map.json`、`terms_applied.json`、
   `figure_manifest.json`、`style_sheet.*`、`style_prompt.txt`、`report.md`、`result.json`、
   `verification.json`；
4. 运行 `verify` 复核。

实测结果：

- 图稿 **3/3 completed**（2 restyle + 1 compose）；
- **style_consistency 通过**：只有 1 个目标字体族；字号均落在锁定层级；描边宽度均落在目标集合；
  背景一致；无调色板外颜色；`object_consistency` 通过，同一对象（sample_tube/incubator/plate_reader）
  在 3 张图中配色一致；
- 两张 restyle 的**内容保持通过**：术语映射后文本多重集合一致，viewBox 保持；
- 术语替换：`Plate Reader → Microplate reader` 2 处、`PBS wash → PBS rinse` 2 处；
- 3 个素材均在 3 张图中被使用（`asset_map.json` 的 `used_in` 可查）；
- PNG 预览 3 张 + 风格板 + 报告全部生成（本地用 Edge headless 渲染）；
- **契约缺口 0**，`verify` 通过；`result.json`/`verification.json`/`report.md` 一致。

实际输出已通过人工核查：图片清晰可读、标签准确、素材确实取自给定 SVG、箭头与对象关系保持完好，背景/字体/线宽也已统一；
`series_c` 的横向顺序、对象数量（3）和标签均符合任务规格。

### v1.1 新增回归（仍为自建合成数据）

- **四类输入形态**：按公开输入清单的四种文件组合构造合成变体（仅风格 2 图、三图、素材替换且素材与
  系列同目录、术语映射）。自动发现/自动计划/应用结果：
  - 2/2、3/3、2/2、2/2 completed，`style_consistency` 与 `verify` 全部通过，`contract_gaps` 均为空；
  - 素材形态下 `series` 只含 `series_a.svg`/`series_b.svg`，`assets` 为 3 个素材文件；
  - 三图形态下自动计划确实覆盖 3 个输入图，没有把 `series_c` 当新增或遗漏。
- **对象标签回退**：删掉对象组 id/class 后运行，素材仍按 `label_ancestor` 替换成功（3/3），
  标签保留，组补回稳定 id，style_consistency 通过；`asset_replacements[].match` 能区分匹配方式。
- **CSS 解析**：单元验证了后代/子代作用域、`:root` 变量、带 fallback 的 `var()`、命名颜色与
  `hsl()`，同图两个面板能拿到各自范围内解析后的不同填充色；CSS 变量在输出中解析为颜色值。
- **必需新图与生图请求**：
  - 合成案例的 `series_c` 被 `draft-plan` 自动识别为缺失必需图，写入 `mode=image` 占位和
    `auto_planned`；首次 `apply` 为 `partial`，生成 1 条请求、12 个参考文件；
  - 用已有 SVG 模拟 `generated_svg` 回填后重跑：3/3 completed，契约缺口 0，`verify` 通过；
  - 用已有 PNG 模拟 `generated_image` 回填：生成内嵌 data URI 的 self-contained SVG（37,556 字节，
    无 `file://`），整体保持 `partial`，与“位图不是完整可编辑矢量”的规则一致。
- **输出契约别名**：把契约文件写成 `assets_map.json`、`styles.json`、`terms.json`、
  `manifest.json`，并把字段写成 `style_lock`、`styles`、`assets_map`、`asset_mapping`、`image_files`
  等别名后，脚本自动补齐文件与字段，契约缺口 0，`verify` 通过。
- **生图请求本体内省**：模拟测试的请求文件包含 `prompt`、`style_prompt`、参考文件列表、
  目标 `generated_svg`/`generated_image`、验收项和下一步；未调用真实图像模型。

### 复用效果

- 后续新增图只需三步：
  1. 复用既有的 `style_config.json` + `asset_map.json`；
  2. 在 plan 中新增 `compose` 条目（若已有 SVG 则添加 `restyle`，外部生图产物使用 `external`，
     或保留 `image` 并回填 `generated_svg` / `generated_image`）；
  3. 重新执行 `apply` + `verify`。
- 示例中的 `series_c` 即直接通过 compose 基于同一套素材与样式锁生成，无需重新定义任何配色、字体或线宽；
  `asset_map.json` 会自动登记其素材使用情况，`style_audit` 也会自动将其纳入与旧图的一致性核验。
- 若新增/替换图确需调用生图模型，请求文件会一次性提供 prompt、参考图、素材及验收项；生成后重跑仍会进入同一个
  style lock、契约与 verify 闭环。
- `result.json` 与 `report.md` 完整记录了图稿、样式、素材、术语、验证结果、限制条件及后续复用说明，便于人工验收与长期维护。

### 已知限制（如实说明）

- 本次环境可获取的公开信息只包含案例输入清单（`input_manifest.json`），没有实际 SVG/style/asset
  文件；因此本地验证采用**自备合成案例及按其文件形态构造的变体**，没有接触或使用任何官方隐藏测试数据。
  四类形态测试证明的是机制覆盖，不等于官方隐藏用例的得分预测。
- 本地环境没有可用的真实生图工具，因此“生成请求 → 模型调用 → 回填”中的实际模型调用未在本地端到端
  发生；请求生成、参考列表、`generated_svg`/`generated_image` 回填、重跑与验证闭环已用已有 SVG/PNG
  模拟通过。官方运行时若提供生图工具，应按 `references/image_model.md` 实际调用并逐项核对。
- 位图回填（`generated_image`/`source_png`）会得到内嵌位图的 SVG 并保持 `partial`；如果案例硬性要求
  可编辑 SVG 和可逐项统一的矢量图形，仍需改用 `generated_svg` 或矢量重建，不能靠包装位图冒充。
- CSS 支持面向科研绘图常见选择器与变量，不是完整浏览器 CSS 引擎；复杂伪类、兄弟组合器、外部
  `!important` 或 CSS 计算函数仍可能需要显式 `style_overrides`/人工处理。
- `style.json` 的 schema 可能变化；脚本采用宽松识别 + `raw_style` + `style_overrides`，并在报告中
  暴露来源与缺口。若目标样式字段完全陌生，需要 Agent 补一次显式覆盖。
- PNG 预览依赖运行环境中的渲染器；本地使用 Edge headless。官方环境如无渲染器，脚本会记录缺口并保留
  SVG，Agent 应使用运行时截图/图像工具补预览或如实降级。
- 素材替换仍要求对象有可识别的 id/class/data-object 或可对应标签；极端复杂命名/纯路径对象可能记录
  `bbox_unavailable`，此时应改用 `compose` 或人工矢量重建，而不是猜测。
- 本提交包未放入任何预制的官方测试输出；自测结果来自自建合成数据，仅用于证明实现与工作流可运行。

---

公开仓库地址已移除  
入口文档：[`SKILL.md`](SKILL.md) · 自测：[`examples/README.md`](examples/README.md)
