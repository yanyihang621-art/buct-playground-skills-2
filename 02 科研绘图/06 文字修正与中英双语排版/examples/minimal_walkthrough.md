# Minimal Execution Walkthrough (All Core G04 Scenarios)

This walkthrough illustrates the concrete command sequence an agent in Harbor (`/skills/weekly-skill`) runs across typical G04 scenarios.

## Step 1 — Discover Runtime, Inputs & Image Geometry
```bash
python3 /skills/weekly-skill/scripts/inspect_runtime.py \
  --input-dir /input \
  --output-dir /app/output \
  --work-dir /app/work
```
Read `/app/work/runtime_report.json` (plus `/input/task.md`, `/input/capability_scope.json`, `/input/font_rules.json`, `/input/terms.json` if present, and `environment/resources.yaml`).

## Step 2 — Visually Inspect `/input/original.png` & Locate Coordinates
Generate a normalized coordinate grid overlay whenever exact placement is needed:
```bash
python3 /skills/weekly-skill/scripts/roi_tools.py grid \
  --image /input/original.png \
  --out /app/work/grid_overlay.png
```
Review `/input/original.png` (along with `/app/work/grid_overlay.png`) using the runtime vision tool to record EVERY instance of target labels, their exact bounding boxes `bbox_norm = [x1, y1, x2, y2]`, and 4–8 non-target anchor labels, then save them to `/app/work/edits.json`.

## Step 3 — Build Normalized Label Ledger & Layout Plan
```bash
python3 /skills/weekly-skill/scripts/build_label_ledger.py \
  --input-dir /input \
  --work-dir /app/work \
  --edits-json /app/work/edits.json \
  --target-language en   # or zh / bilingual_zh_en / bilingual_en_zh

python3 /skills/weekly-skill/scripts/layout_planner.py \
  --ledger /app/work/label_ledger.json \
  --out /app/work/layout_plan.json \
  --in-place
```

## Step 4 — Compile Anti-Drift Prompt & Invoke Runtime Image-Edit Model
- **Full-image mode** (e.g., `terms.json` Chinese conversion or full bilingual layout):
  ```bash
  python3 /skills/weekly-skill/scripts/prompt_builder.py \
    --ledger /app/work/label_ledger.json \
    --layout-plan /app/work/layout_plan.json \
    --mode full
  ```
- **High-res context-crop mode** (e.g., localized typo fix like `MAPs→MMPs`, wide horizontal formula fixes, or repairing 1–2 stubborn CJK boxes after Pass 1):
  ```bash
  python3 /skills/weekly-skill/scripts/roi_tools.py crop \
    --image /input/original.png \
    --bbox 0.62,0.68,0.80,0.80 \
    --square-ish \
    --out /app/work/crop_L01.png

  python3 /skills/weekly-skill/scripts/prompt_builder.py \
    --ledger /app/work/label_ledger.json \
    --layout-plan /app/work/layout_plan.json \
    --mode crop \
    --label-ids L01
  ```
  Pass `crop_L01.png` and `/app/work/prompt_crop.txt` to the runtime image-editing model, save its output as `/app/work/crop_L01_edited.png`, and blend it smoothly back onto `/input/original.png`:
  ```bash
  python3 /skills/weekly-skill/scripts/roi_tools.py composite \
    --base /input/original.png \
    --edited /app/work/crop_L01_edited.png \
    --crop-meta /app/work/crop_L01.meta.json \
    --align \
    --feather-px 12 \
    --out /app/work/candidate_r1.png
  ```

## Step 5 — Audit & Visually Verify Every Zoomed Strip
```bash
python3 /skills/weekly-skill/scripts/image_diff_audit.py \
  --original /input/original.png \
  --candidate /app/work/candidate_r1.png \
  --ledger /app/work/label_ledger.json \
  --out-dir /app/work/audit_r1 \
  --run-ocr
```
Visually examine EVERY `/app/work/audit_r1/strip_<label_id>.png`, `/app/work/audit_r1/diff_heatmap.png`, and the full candidate figure. Whenever any label fails, draft a targeted repair prompt (`--mode repair`) or re-edit only the affected crop, then audit again.

## Step 6 — Finalize `/app/output/` & Pass Strict Gate 6 Validation
Promote the verified winning candidate to `/app/output/figure.png`, log visually confirmed observations in `/app/work/verified_labels.json`, and then assemble and validate:
```bash
python3 /skills/weekly-skill/scripts/build_labels_check.py \
  --ledger /app/work/label_ledger.json \
  --audit /app/work/audit_r1/audit_report.json \
  --verifications /app/work/verified_labels.json \
  --out /app/output/labels_check.json

python3 /skills/weekly-skill/scripts/validate_outputs.py \
  --case-json /input/case.json \
  --original /input/original.png \
  --output-dir /app/output \
  --write-result \
  --generator-used "<actual_runtime_model_name>" \
  --strict
```
Verify exit code `0` and `"valid": true` before marking the task complete.
