# Source-bound Template Adapter

A reusable Skill for applying a real academic PPTX template or master to a paper or an existing starting deck while preserving editable scientific content, page-level evidence, and reproducible rendering checks.

## Runtime

Python 3.10+; both the PPTX reader/writer and the adaptation layer rely solely on the standard library. Poppler (`pdftotext`, `pdfinfo`, `pdftoppm`, `pdftohtml`, `pdffonts`) provides source extraction and render audits, LibreOffice/`soffice` produces the real PDF, and `fc-list` assists with font discovery. Optional Pillow enables decoded-pixel comparison during independent rerendering; when absent, the audit explicitly restricts itself to visible text and geometry. Missing tools and detected versions are logged in `probe.json`; the package never installs software or calls external APIs while running a case.

## Invocation

```bash
S=/skills/weekly-skill
python3 "$S/run.py" prepare --case /input/case.json --out /app/output --work /app/work
# Read actual source pages and maps, then curate /app/work/pages.json.
python3 "$S/run.py" build --case /input/case.json --out /app/output --work /app/work --pages /app/work/pages.json
# Open every final PNG and native notes/placeholders first.
python3 "$S/run.py" review --case /input/case.json --out /app/output --work /app/work \
  --review-note "Opened every final page and native notes; no unresolved issue"
```

`python3 run.py --case case.json --out output` runs the conservative automatic fallback and leaves an honest incomplete result pending curation/review. Each invocation handles exactly one case.

A third party can rerun the recomputed audit without rebuilding the deck:

```bash
python3 audit.py --case /input/case.json --out /app/output --template /input/template.pptx
```

The standalone command exits nonzero on a critical failure and writes `independent_audit.json`. It requires the original case materials and rendering tools; it does not turn a failed visual review into a pass.

## Adaptation method

The target template serves as the OPC package base, and its master, layout, and theme parts are never modified. For each starting slide, the importer copies the editable slide tree along with related media, charts, and objects into newly allocated parts while preserving relationship IDs and payload hashes. Each slide-layout relationship is rebound to the chosen target layout. Source placeholders are matched by type and index, and mapped title/body geometry and direct theme overrides are stripped so inheritance actually takes effect. Pictures and unmapped object groups use uniform contain scaling, while speaker notes are stored as native notesSlide parts linked to the target notes master.

`layout_map.json` records master and layout indices, layout parts, placeholder idx/type/expected role, inherited geometry, font-size estimates, and every applied slide mapping. Whenever a template lacks a footer, page-number, or suitable content slot, the fallback is explicit, editable, and documented rather than silently treated as inheritance.

Text fitting disables AutoFit, relies on deterministic Unicode and font-size estimates, and permits at most four 1-pt reductions above role-specific floors; any remaining overflow fails verification instead of being clipped or hidden. The geometry audit resolves inherited placeholder positions and enforces a 2 px tolerance at 110 dpi for title, footer, and page-number consistency. Footer and page-number placeholders repeat their inherited geometry explicitly because LibreOffice may otherwise omit them during export; small 9-pt source text is verified as visible PDF text rather than merely extracted from a hidden text layer. Body reflow triggered by additional visuals must carry an explicit fallback record and remains subject to visual review.

## Evidence and status

`pages.json` is the sole final content model. Each page binds verbatim source quotes to a physical page/slide/row/field; numeric tokens in visible text and notes must occur in matched same-page evidence. For starting decks, preparation also retrieves exact original-material sentences using recorded lexical, numeric and figure-label features. These are context-review candidates, not automatic proof of semantic equivalence; unlinked pages remain `starting_deck_only`. Figure suggestions likewise require source-page inspection before any crop is assigned. `keep` mode checks that source scientific text is unchanged; `edit` mode applies final title/body or exact placeholder `slots`. Native speaker notes are mandatory.

`result.json` mirrors all organizer `output_contract` keys at the root, includes `case_id`, separates `parse.status` from `case_status`, and records evidence, verification, input provenance, changes, uncertainty, and missing information. A build stays incomplete until the Agent inspects every final rendered page and runs `review` against the matching deck/export SHA-256.

Review then triggers an independent audit: it re-extracts the original sources, rechecks evidence as well as OOXML relationships and hashes without trusting `build_report.json`, rerenders the current PPTX in an isolated work directory, and compares visible PDF text (plus decoded PNG pixels when Pillow is installed). Because PDF metadata can alter raw PDF bytes, the audit compares rendered page content instead of demanding identical PDF hashes. Any critical failure keeps the case incomplete.

## Main outputs

`deck.pptx`, `deck.pdf`, `page-XX.png`, `pages.json`, `outline.json`, `evidence.json`, `template.json`, `layout_map.json`, `template_integrity.json`, `geometry_report.json`, `content_diff.json`, `preservation.json`, `page_report.json`, `page_gold.json`, `citation_audit.json`, `export_report.json`, `visual_review.json`, `independent_audit.json`, `verification.json`, `probe.json`, `run_log.json` and `result.json`.

## Limits

Text-fit estimates are not a substitute for a renderer, and LibreOffice output can differ from desktop PowerPoint. Sparse or scanned PDFs require direct visual inspection or OCR along with explicit uncertainty notes. Although media and chart payloads are hash-preserved, animations, SmartArt behavior, equations referencing missing fonts, and third-party embedded objects may still need native Office inspection. This skill does not fabricate research data or replace scientific judgment.

## Synthetic example

`examples/make_demo.py` builds a small target template, starting deck, and source document inside a temporary directory, then runs preparation and building. Everything it creates is labeled as a synthetic interface example; no binary fixture or prepared formal answer is bundled in this package.
