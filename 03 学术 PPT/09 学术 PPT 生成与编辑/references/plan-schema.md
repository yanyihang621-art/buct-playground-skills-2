# plan.json schema (input of `pptkit build` and `pptkit verify`)

```json
{
  "deck_title": "...", "audience": "group meeting / committee / peers", "minutes": 10, "language": "zh-CN | en",
  "min_font_pt": 16,
  "footer": true,
  "slides": [
    {"role": "title", "layout": "Title Slide", "title": "Paper title (short form)", "subtitle": "Authors · Venue Year\nPresenter · Date",
     "notes": "What to say in 30 s; transition sentence.", "sources": ["paper p1 title block"]},
    {"role": "problem", "layout": "Title and Content", "title": "One-sentence claim of this slide",
     "body": ["Key point 1 (<= 12 words)", ["supporting detail"], "Key point 2"],
     "notes": "Speaker notes: why it matters, transition, likely question + answer.",
     "sources": ["paper.pdf#p1.3", "Sec. 1"],
     "claims": [{"text": "Deeper plain nets have higher training error", "source": "paper.pdf#p1.4", "quote": "deeper network has higher training error"}]},
    {"role": "result", "layout": "Title and Content", "title": "ResNet-34 cuts top-1 error from 28.54% to 25.03%",
     "body": ["18 → 34 layers: plain net gets worse, ResNet gets better"],
     "image": {"path": "/app/work/fig/tab2.png", "caption": "Table 2 (paper p.5) · reproduced from the paper", "alt": "Top-1 error table"},
     "sources": ["Table 2, p.5"]},
    {"role": "data", "layout": "Title Only", "title": "...",
     "table": {"rows": [["Model", "Top-1 err. (%)"], ["plain-34", "28.54"], ["ResNet-34", "25.03"]], "caption": "Values from Table 2, p.5", "font_pt": 16},
     "sources": ["Table 2, p.5"]},
    {"keep": 4, "set": {"title": "New title"}, "replace": {"old phrase": "new phrase"}, "notes": "replaced notes", "sources": ["starting deck slide 4"]}
  ]
}
```

Field rules
- `layout`: exact layout name returned by `pptkit inspect` (or its index, or a type token such as `title`, `obj`, `secHead`, `twoObj`, `titleOnly`). Keep the template's original names, including Chinese labels (`封面`, `标题和内容`).
- `body` / `body2`: array of strings; nested arrays represent deeper bullet levels, and `**bold**` adds emphasis. `body2` populates the second content placeholder on two-content layouts.
- `image.path`: path to an actual image file (cropped from the paper via `figcrop`, or plotted from real data with matplotlib). Never fabricate charts; mark redrawn figures "redrawn from Table X data".
- `table.rows`: first row serves as the header; copy values and units verbatim from the source.
- `notes`: speaker notes supplying context absent from the slide (rationale, transitions, spoken figures, anticipated questions) rather than repeating bullets verbatim.
- `sources`: locators from `corpus.md` (`file#loc`), plus page/section/figure/table references. `claims[].quote` must match verbatim source text (validated by `verify`).
- `role`: title / agenda / section / problem / method / result / discussion / limitation / conclusion / thanks / qa / backup (roles title/agenda/section/thanks/qa/closing do not require sources).
- `keep`: 1-based slide index from the `--base` deck; combine with `set` (title/subtitle/body or shape name), `replace` (run-level text substitution), and `notes`. Omitted base slides are removed, and final ordering follows the plan list.
- `textboxes`: optional extra text boxes using fractional slide coordinates `[x, y, w, h]`.
