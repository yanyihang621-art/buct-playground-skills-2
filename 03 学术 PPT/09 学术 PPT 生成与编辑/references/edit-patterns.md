# Edit patterns (plan.json snippets for `pptkit build --base start.pptx`)

| Request | Plan entry | Check |
|---|---|---|
| Keep slide 3 unchanged | `{"keep": 3}` | diff: unchanged |
| Correct one number on slide 5 | `{"keep": 5, "replace": {"22.1%": "22.4%"}, "sources": ["Table 2, p.6"]}` | verify locates 22.4 in source |
| Rewrite title / body on slide 4 | `{"keep": 4, "set": {"title": "...", "body": ["...", ["..."]]}}` | inherits layout fonts; passes overflow check |
| Replace speaker notes | `{"keep": 2, "notes": "..."}` | check: notes present on every slide |
| Insert a new slide after 2 | place a new-slide entry between `{"keep": 2}` and `{"keep": 3}` with a template `layout` | diff: new |
| Delete slide 6 | omit `{"keep": 6}` | diff: deleted [6] |
| Reorder slides | list `keep` entries in the desired order | diff: moved |
| Duplicate slide 4 and modify the copy | `{"keep": 4}`, `{"keep": 4, "set": {...}}` | second copy is written as a new slide part |
| Condense into a 5-min version | use fewer slides; shift detail to notes; retain claims and numbers | time_plan total |
| Switch audience (advisor -> reviewers) | frame titles around contribution and evidence; drop lab jargon; add a limitations slide | notes address anticipated questions |
| Translate (zh <-> en) | `set` all text; preserve symbols, units, variable names, and figure numbers using paper terminology | verify confirms numbers match |

Version log entry (append to `/app/output/change_log.md` on each rebuild):

```
## v2 - 2026-12-14T10:32 - fixed overflow on slide 6, replaced 22.1% with 22.4% on slide 5 (Table 2 p.6)
file: versions/v2.pptx; check: pass; verify: 0 unsupported; diff: 5 edited, 1 new, 1 deleted
```
