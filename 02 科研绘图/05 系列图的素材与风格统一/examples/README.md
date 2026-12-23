# 示例：自备合成案例（不是官方隐藏测试）

本目录用于在离线环境下复现并检查 Series Forge 的完整工作流。所有案例数据均为人工合成：

- `synthetic-case/inputs/series/series_a.svg`、`series_b.svg`：同一实验室工作流的两张现有图稿，刻意设置了不同的
  字体、配色、圆角、线宽、箭头与术语；
- `synthetic-case/inputs/series/style.json`：目标样式配置（涵盖调色板、背景、字体、字号层级、描边、连接线、
  对象角色与画布）；
- `synthetic-case/inputs/assets_map.json` 与三个素材 SVG：样本管、培养箱及微孔板读数仪；
- `synthetic-case/inputs/terms.csv`：两条用于统一表述的术语映射；
- `synthetic-case/case.json`、`task.md`：任务说明与输出契约；契约要求包含现有两图、新增 `series_c`、可编辑 SVG、
  PNG、样式配置、素材映射、验证结果与报告；
- `plans/full-compose.json`：完整计划（两图 `restyle` + 一图 `compose`）；
- `plans/restyle-assets.json`：仅覆盖现有两图的中间计划，用以演示增量执行步骤；若直接配合完整输出契约运行，
  缺少 `series_c` 属于预期缺口，而非脚本异常；
- 自动 `draft-plan` 会将输出契约要求但输入中缺失的 `series_c` 识别为 `mode: "image"` 占位；这仅作为
  生图模型的入口，并非最终成品。当新图可由给定素材与顺序 compose 完成时，示例计划优先选用 `compose`，以便保持
  标签、素材、数量及可编辑性完全可控；
- `demo/*.svg`：`full-compose.json` 本地自测输出的三张 SVG 预览（为维持纯文本提交包，未纳入 PNG；实际运行会自动生成）。

## 复现

在 Skill 根目录（本仓库的 `figure-series-skill/`）执行：

```bash
python3 scripts/series_forge.py inspect \
  --case examples/synthetic-case/case.json --work /tmp/series-forge-work --json

python3 scripts/series_forge.py apply \
  --case examples/synthetic-case/case.json \
  --plan examples/plans/full-compose.json \
  --out /tmp/series-forge-output --work /tmp/series-forge-work --json

python3 scripts/series_forge.py verify \
  --case examples/synthetic-case/case.json \
  --result /tmp/series-forge-output/result.json
```

Windows 下把 `python3` 换成 `python` 或可用的解释器路径；`/tmp` 路径可换成任意可写目录。

`apply` 还会尝试调用本机渲染器生成 PNG。若环境中缺少可用渲染器，PNG 预览可能会缺失并记录
`png_preview`，但 SVG、样式/素材配置与 `result.json` 等核心产物仍会正常生成；此时可借助运行时的浏览器或截图工具补齐预览。

## 预期输出

```text
<out>/
├── result.json
├── verification.json
├── report.md
├── style_config.json
├── style_lock.json
├── asset_map.json
├── terms_applied.json
├── figure_manifest.json
├── style_sheet.svg / style_sheet.png
├── style_prompt.txt
├── image_model_requests.json     # 仅当 image-mode 必需新图仍待生成时存在
└── figures/
    ├── series_a.svg / series_a.png
    ├── series_b.svg / series_b.png
    └── series_c.svg / series_c.png
```

示例自测结果（合成数据）：

- 3/3 图完成；`style_consistency` 与 `object_consistency` 通过；无调色板外颜色；
- 两张 restyle 的文本多重集合在术语映射后与输入一致，viewBox 保持；
- 3 个素材均在 3 张图中使用；`asset_map.json` 记录 `used_in`；
- 术语替换：`Plate Reader → Microplate reader`、`PBS wash → PBS rinse`；
- `contract_gaps` 为空；`verify` 通过；PNG、风格板、报告生成。

## 示例输出预览

以下 SVG 来自 `plans/full-compose.json` 的本地自测，均为纯文本矢量（可在浏览器中预览）：

- [`demo/series_a.svg`](demo/series_a.svg) — 现有图 A，统一风格并替换为给定素材
- [`demo/series_b.svg`](demo/series_b.svg) — 现有图 B，同风格/同素材/同术语
- [`demo/series_c.svg`](demo/series_c.svg) — 用同一套素材和样式锁 compose 的新图

注意：这里只提交示例 SVG，不提交 PNG/PDF 等二进制；`demo/` 不是官方案例输出，也不包含任何官方隐藏数据。

## 示例说明

- `full-compose.json` 中的 `objects` 数量（3）与顺序（Sample Tube → Incubator → Microplate reader）源自
  `synthetic-case/task.md`；`layout.type: row` 对应任务要求的自左向右工作流；`connect_sequence: true` 会自动生成两条箭头。
- `series_a` 的 `use_assets: "matching"` 会将三个对象组内的旧图形替换为给定素材，并保留组内标签、对象位置与
  箭头；`series_b` 执行相同逻辑。素材替换在 `restyle` 之前进行，随后再统一套用样式与术语。
- 参考图选定为 `series_a`（`reference: true`）；对象颜色、标题粗细与箭头尺寸等属性从 `style.json` 与参考图
  推导后写入 `style_config.json`，便于后续复用。
- 若想验证“仅统一风格、不替换素材”，可将两图的 `use_assets` 设为 `false`；若需验证“仅替换指定素材”，
  可改为素材键数组或通过 `replace_assets` 显式映射。字段详情见 `references/assets_terms.md`。
