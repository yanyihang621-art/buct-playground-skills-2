# Slide rules: storyline, page structure, evidence, notes, template, export

## 1. Storyline from the paper (not paragraph order)
First pull out five core items, each paired with a locator: research question / gap, core method (the central idea), key evidence (2-4 findings with figure/table numbers), conclusion as stated by the authors, and limitations (author-stated; label any addition of your own as "presenter's note").
Common academic arc (adjust for slide count and audience):

| Talk length / slides | Structure |
|---|---|
| 5-8 slides (5 min) | title, problem+gap, method, 2 key results, conclusion+limitations |
| 10-14 slides (10-15 min) | title, outline, background, gap/question, method (1-2), setup/data, results (3-4), discussion/limitations, conclusion, Q&A/backup |
| 15-20 slides (20 min+) | add related work, ablations, backup slides with extra tables |

Rule of thumb: aim for roughly 1 slide per minute; never exceed the stated slide count, and give every slide an explicit role when the count is fixed.

## 2. Page structure
- Keep one claim per slide, phrased as a concise sentence in the title (or a short noun phrase on title/section slides), <= 2 lines.
- Aim for 3-5 bullets, <= 2 nesting levels, and <= ~12 English words / 25 Chinese characters per bullet; preserve units and source precision on all numbers.
- Each result slide pairs visual evidence (figure or table) with a clear takeaway and a caption citing the figure/table number and page.
- For lengthy text, split across two slides or shift detail into speaker notes rather than shrinking below `min_font_pt` (16-18 pt minimum for projected body text; 14 pt permitted only for captions/tables).

## 3. Evidence and figures
- Every numeric value on a slide must trace back to a source (`pptkit verify` flags mismatches); avoid altering the paper's rounding unless explicitly marked with "~".
- Crop original figures with `figcrop` while preserving their numbers; mark schematic diagrams as schematic rather than empirical data. Label any chart plotted from a table as "redrawn from Table N", and never fabricate data points.
- Distinguish this paper's findings from cited prior work ("[Ref] reported ...").
- Note uncertainty explicitly: whenever a figure or value cannot be extracted (e.g. scanned page or image-only equation), document it in both speaker notes and result.json `exceptions`.

## 4. Speaker notes
Target 40-120 words (or 80-200 Chinese characters) per slide covering: the single-sentence takeaway, where to direct attention, the headline figure and its source, the transition into the next slide, and one anticipated question with a concise reply. Avoid verbatim copies of slide bullets.

## 5. Template constraints
- Select layouts from the template (run inspect first): title slide layout for covers, section header for transitions, title+content for text, two-content for text+figure, and title-only for wide tables/figures.
- Preserve theme fonts, colours, master artwork, and footers; avoid floating text boxes inside the title region. Enable footers/slide numbers exclusively via template placeholders (`"footer": true`).
- `check --template` must confirm that layouts come from the template, theme fonts/colours and slide size match, and placeholder inheritance stays intact.

## 6. Export and verification
- Render through LibreOffice (`render`) and inspect `contact_sheet.png` when a vision-capable reviewer is available; otherwise rely on `check`: PDF page count = slide count, all titles recoverable from PDF text (no missing glyphs), embedded fonts, and zero overflow warnings.
- Log the renderer name and version; if no renderer is available, note "PDF is a text-only preview" and set status to partial.
