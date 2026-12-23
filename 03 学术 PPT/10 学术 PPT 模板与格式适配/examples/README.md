# Synthetic interface example

This example walks through input discovery, genuine master/layout inheritance, source-slide import, evidence verification, PDF/PNG export, and result generation. It is **not** a formal test case, scientific claim, prepared answer, or benchmark result.

Run from the Skill root:

```bash
python3 examples/make_demo.py
```

The script runs inside a temporary directory and prints its location. It writes `target_template.pptx`, `starting_deck.pptx`, `synthetic_source.md`, `case.json`, and `task.md`, then executes:

```bash
python3 run.py prepare --case <tmp>/input/case.json --out <tmp>/output --work <tmp>/work
python3 run.py build --case <tmp>/input/case.json --out <tmp>/output --work <tmp>/work --pages <tmp>/work/pages.json
```

By design, the example stops with visual review still pending. Open every `<tmp>/output/page-XX.png` as well as the saved notes and placeholders; only after completing that inspection should you finalize:

```bash
python3 run.py review --case <tmp>/input/case.json --out <tmp>/output --work <tmp>/work \
  --review-note "Opened every synthetic example page and native notes; no unresolved issue"
```

Review also runs a fresh-source and independent-rerender audit. To repeat that audit without rebuilding, invoke `python3 audit.py --case <tmp>/input/case.json --out <tmp>/output`; the template is discovered automatically from the case, and a nonzero exit code signals a critical failure.

Both the six-page source and all numeric values are synthetic interface fixtures. Generated outputs from this example should not be placed inside the submitted Skill directory.
