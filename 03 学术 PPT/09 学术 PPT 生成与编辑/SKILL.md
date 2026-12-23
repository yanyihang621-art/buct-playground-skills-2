---
name: academic-pptx-generate-edit
description: "Generate or edit an academic PPTX on a provided master/layout template from paper/research materials and/or a starting deck: narrative-role page planning, targeted edits (adapting for a new audience or language, compressing/expanding, inserting/deleting/reordering slides, updating numbers, placing real figures/tables), speaker notes, LibreOffice PDF export, slide-by-slide diffs and version logs against the starting deck, and a content map verifying every number against its source. Standard library only."
---

# Academic PPTX generation and editing with version records

Scripts: `P=/skills/weekly-skill/scripts/pptkit.py`. Commands: `references/pptkit-commands.md`. Plan format: `references/plan-schema.md`. Slide rules: `references/slide-rules.md`. Editing patterns: `references/edit-patterns.md`.
Budget: 64 model calls, 900 s, 16k tokens per reply. Time gates: plan.json by ~400 s, first build + checks by ~500 s, finalize by ~700 s. Read sources in large chunks (`sed -n '1,400p' /app/work/corpus.md`), crop all paper figures in one pass (`python3 $P figcrop-all <paper.pdf> --outdir /app/work/fig`), and gather locators/quotes in a single batch (`python3 $P locate --corpus /app/work/corpus.json --query ...`). Use `check` + `verify` + `diff` as QA—do not OCR rendered pages manually. Read table values directly from page text (`python3 -c "import json;print(json.load(open('/app/work/paper.json'))['pages'][N-1]['text'])"` prints page N in layout mode) rather than OCRing crops. Do not run reproduce.sh yourself (it is reserved for reviewers).

## Workflow

1. **Read the case.** Run `ls -R /input; cat /input/case.json /input/task.md` and read the workorder (e.g. `artifacts/slide-workorder.json`) completely. Note `case_id`, every `output_contract` key, the **mode** (generate new deck / edit the starting deck / adapt), audience, minutes, exact total slide count, language, any slides or elements that must be preserved, template and starting-deck paths, and required output filenames.
2. **Inspect everything (1 call):**
   `mkdir -p /app/work/fig /app/output/versions && python3 $P material /input --out /app/work/corpus.json && python3 $P inspect <template.pptx> --out /app/work/template.json`
   When a paper PDF is supplied, add `python3 $P pdftext <paper.pdf> --out /app/work/paper.json` (layout-mode page text and captions). When a starting deck is supplied, add `python3 $P inspect <start.pptx> --out /app/work/start.json && python3 $P extract <start.pptx> --out /app/work/start_plan.json --media /app/work/media && cp <start.pptx> /app/output/versions/v0_start.pptx`.
3. **Save a partial result:** `python3 $P result --case /input/case.json --set status=partial --out /app/output/result.json`.
4. **Plan changes page by page** in `/app/work/edit_plan.md`: for each final slide, list its number, narrative role, source (starting-deck slide k / paper locator / new), action (keep, edit text, replace number, new, moved), and rationale. For every omitted starting slide, document why it is deleted. Follow "must preserve" instructions literally (retain those slides with `{"keep": k}` and apply only the requested edits).
5. **Write `/app/work/plan.json`:**
   - Editing a starting deck: use `{"keep": k}` for retained slides (adding `set` / `replace` / `notes` for targeted edits), define new slides with a template `layout`, and list entries in the final slide order. Kept slides preserve their geometry, images, and notes unless explicitly overridden.
   - Generating: assign every slide a template layout; follow `references/slide-rules.md`.
   - Give every content slide `sources` (corpus locators or "starting deck slide k"), `notes`, and `seconds` (totaling required minutes x 60, checked by verify); transcribe numbers verbatim and use real figure files (`figcrop` from the paper PDF, extracted deck media, or matplotlib plots from real tables labeled "redrawn from ...").
6. **Build -> render -> check -> verify -> diff (1 chained call):**
   `python3 $P build --template <template.pptx> [--base <start.pptx>] --plan /app/work/plan.json --out /app/output/presentation.pptx && python3 $P render /app/output/presentation.pptx --outdir /app/output/render --png --contact && python3 $P check /app/output/presentation.pptx --template <template.pptx> --pdf /app/output/render/presentation.pdf --slides <N> --require-notes --out /app/output/compliance_checks.json && python3 $P verify --plan /app/work/plan.json --corpus /app/work/corpus.json --pptx /app/output/presentation.pptx --out /app/output/content_map.json --allow <N,minutes>`
   When a starting deck exists, also run `python3 $P diff <start.pptx> /app/output/presentation.pptx --build-report /app/output/presentation_build.json --out /app/output/slide_diff.json`.
   Resolve any FAIL/WARN/unsupported numbers in the plan and rebuild. After each rebuild, save `cp /app/output/presentation.pptx /app/output/versions/v<k>.pptx` and append an entry to `/app/output/change_log.md` (version, summary of changes, rationale, check result) so any earlier revision remains recoverable.
7. **Finalize.** Run `cp /app/work/plan.json /app/work/edit_plan.md /app/output/`; `mkdir -p /app/output/code && cp /skills/weekly-skill/scripts/pptkit.py /app/output/code/`, then write `/app/output/reproduce.sh` containing the exact commands used (referencing `/input` paths) so `sh reproduce.sh` reproduces both the deck and checks. Prepare `/app/work/result_draft.json` with `case_id`, `status`, all contract fields (`editable_source` = pptx path, `export_artifact` = PDF path, `content_map` = path + per-slide sources, `compliance_checks` = check/verify summaries incl. renderer and slide count, `exceptions`), plus `mode`, `slide_plan` (final slide -> role, origin, action), `change_records` (slide_diff summary, change_log versions, deleted slides with reasons), `time_plan`, and `uncertainty`. Finish with `python3 $P result --case /input/case.json --base /app/work/result_draft.json --set-json compliance_checks=/app/output/compliance_checks.json --set-json content_map=/app/output/content_map.json --out /app/output/result.json` (using the contract's exact key names; add `--set-json <key>=/app/output/slide_diff.json` for change records when a starting deck exists). Contract keys referencing files store the path string (`editable_source`, `export_artifact`).

## Validation

- Final slide count matches the requirement; preserved slides remain unchanged apart from requested edits (`slide_diff` reports `unchanged`/`edited` exactly where expected), with no unintended deletions.
- `compliance_checks.json` passes: template layouts, inheritance, theme, and slide dimensions remain intact; every slide has notes; no overflow; PDF page count equals slide count.
- `content_map.json` reports zero unsupported numbers; newly drafted text retains the paper's terminology, symbols, and units.
- Version archives and `change_log` allow a reviewer to roll back cleanly to v0.
- `result.json` is complete and carries the exact `case_id`.

## Failure modes

| Symptom | Action |
|---|---|
| Starting deck uses layouts not in the template | rebuild those slides on template layouts (copying text from `start_plan.json` and images from `/app/work/media`), and mark them "re-templated" |
| `replace` finds 0 runs (text split across runs) | use `set` on the placeholder with the complete new paragraph list |
| Slide count would exceed the limit | merge slides or move detail into notes/backup per the workorder; never exceed silently |
| Figure missing or bitmap without data | retain the bitmap alongside its caption; never redraw invented values; document under exceptions |
| Renderer missing | emit a clearly labeled text-only PDF and mark status partial |
| Budget short | deliver v1 containing all required slides first, then iterate |
