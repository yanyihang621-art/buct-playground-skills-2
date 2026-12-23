---
name: sourcebound-template-adapter
description: Apply an academic PPT/PPTX template or master to a paper or an existing starting deck (学术PPT模板/母版/版式适配) while preserving editable slides, fixed audience/time/page constraints, source evidence, speaker notes, PDF/PNG exports, and reproducible layout checks. Not intended for creating a presentation from scratch when no template or starting deck needs to be honored.
---

# Source-bound template adaptation

## Workflow
1. Handle **one case only**. Read `/input/case.json`, `/input/task.md`, actual attachments, and `output_contract`; exact keys, filenames, audience, duration, slide count, and edit scope override examples. Keep intermediate work in `/app/work` and deliver final artifacts in `/app/output`.
2. Run `python3 /skills/weekly-skill/run.py prepare --case /input/case.json --out /app/output --work /app/work`. Do not install packages or call external APIs. Review `probe.json`, `brief.json`, `source_digest.md`, the cited full extracted pages, `template_map.json`, `layout_map.json`, `starting_deck.json`, the paper linkage inside `pages.json`, and visual candidates.
3. Rewrite `/app/work/pages.json` in accordance with `schema/pages.schema.json`. Keep the required page order and count, and distribute `seconds` to match the exact talk budget. Cover the research question, methods, contribution-specific results, stated limitations, and conclusion, with one bounded claim and at most five concise bullets per page. Avoid pasting full paper paragraphs or leaving generic fallback titles in place.
4. Every substantive page requires exact `{source,page|slide|row|field,quote}` evidence copied contiguously from that locator. Research-material links for starting decks are ranked candidates: check their context and replace weak lexical matches, while keeping starting-deck-only mappings explicit. Every displayed or spoken scientific number, unit, comparison, and figure/table label must appear in matched evidence with original sign, precision, conditions, and uncertainty preserved. Speaker notes should add emphasis, transitions, or scope rather than repeating bullets or introducing new facts.
5. When adapting an actual starting slide, retain `source_slide`. Use `content_mode:"keep"` for unchanged science, `"edit"` when modifying the final title or body, and `slots` for exact target-placeholder idx replacements. Pick a real target layout via `mXlY`, exact name/part, or `[master_index,layout_index]`. Unchanged scientific objects must be imported rather than rasterized; never insert whole-slide screenshots.
6. Use genuine source visuals only: PDF `{source,page,bbox:[left,top,right,bottom]}` in normalized coordinates, or deck `{source,slide,image}`. Inspect the source-page preview and caption before cropping. Place relevant figures on the pages making their corresponding claims, with no synthetic data, fabricated figures, or decorative substitutes.
7. Whenever automatic mapping cannot populate a declared contract field, write `/app/work/contract_values.json` as `{"values":{"exact_key":verified_value}}`. Never guess unknown field semantics or leave empty placeholders.
8. Build and render once: `python3 /skills/weekly-skill/run.py build --case /input/case.json --out /app/output --work /app/work --pages /app/work/pages.json`. Fix any failed evidence, overflow, inheritance, geometry, content-roundtrip, or export checks, and rebuild only when required.
9. Open **every final `page-XX.png`** together with the saved PPTX notes and placeholders; verify there is no clipping, tiny text, broken CJK/math glyphs, image distortion, or missing captions, citations, footers, and page numbers. Then rerun the same command using `review` instead of `build`, passing `--review-note "pages checked; state scope"` or `--issues "specific unresolved defect"`. Review freshly re-extracts sources, recomputes OOXML/hashes, and independently rerenders the current PPTX for visible-text and available pixel comparison.
10. Inspect the final `result.json`, `verification.json`, `independent_audit.json`, `page_report.json`, `geometry_report.json`, `template_integrity.json`, `content_diff.json`, and `run_log.json`. Deliver the editable PPTX, PDF/PNGs, and every contract-required file; `complete` is valid only after all critical checks, visual review, and the independent audit pass.

## Validation
- The result root mirrors every original contract key plus `case_id`; parse status and case status stay independent, required values are nonempty, and missing items are recorded explicitly.
- Supplied master, layout, and theme parts remain byte-identical; every slide carries a real layout relationship, target placeholder mapping, native notes, and an editable `slidenum` field.
- Mapped title and body placeholders inherit theme geometry, fonts, and colors unless a required visual reflow is explicitly logged. Titles, footers, and page numbers vary by at most **2 px at 110 dpi**; missing placeholders rely on logged, consistent editable fallbacks.
- Neither `normAutofit` nor `spAutoFit` is permitted; text fitting allows at most four 1-pt reductions above role-specific floors, after which text must be shortened rather than silently truncated.
- Quotes, locators, and same-page numeric provenance must pass; keep-mode source science as well as imported media and chart payload hashes remain unchanged.
- The final PPTX reopens with the planned text and notes; PDF page count and titles match, every PNG is nonblank, picture aspect ratios are preserved, and the deck hash matches the visual review. Independent rerendering reproduces PDF visible text and, when Pillow is available, every PNG within the recorded pixel thresholds.

## Failure modes
| Symptom | Required action |
|---|---|
| Missing/unreadable source, template or contract | Record `missing_information`; use `blocked`, never fabricate |
| Sparse/scanned PDF | Inspect available source render/OCR; restrict claims and record uncertainty |
| Layout/placeholder absent | Select a real alternative or use the recorded editable fallback; do not hide the conflict |
| Text still overflows after four steps | Shorten or redistribute within the fixed count; never enable AutoFit |
| Ambiguous source crop/missing figure | Omit and record the gap; never synthesize one |
| Keep-mode content differs | Restore it or set `content_mode:"edit"` with evidence-backed final text |
| Export/font failure | Retain editable PPTX and exact error; remain incomplete |
| Unknown contract key | Supply a verified value in `contract_values.json`, else name the missing information |

## Budget
900 seconds and 64 model requests per case. Prepare once, curate once, and build once; stop starting new work by 700 s so at least 180 s remain for export, page-by-page inspection, and review. Persist honest partial artifacts early.
