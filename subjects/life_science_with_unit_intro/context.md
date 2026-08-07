# subjects/life_science_with_unit_intro/ — the life_science_with_unit_intro subject bundle

One subject = three files (see `../context.md` for the shared contract):

| File | Role |
|------|------|
| `schema.json` | field contract + per-field char budgets + prompt fragment (13 slide types) |
| `template.pptx` | the design — named boxes `fill.py` targets (LFS-stored) |
| `fill.py` | maps slide-JSON fields → named boxes; `fill_deck_from_content(content, template_path, out_path)`, deterministic, no model |

## Status

**awaiting content** — template + schema + fill present, but no sample content exists yet, so it is untested end-to-end.

- TEMPLATE_FLAWS.md design count: **untested — no sample content yet**.
- Template linter (`lint_template.py`, verified): 2 OFF_CANVAS — slide 8 '& QUICK CHECKS' to 20.6in; slide 13 'FOR' to 21.7in.
- No composed-example audit (no example content yet).

## slide_types in `schema.json` (verified)

| slide_type | note |
|------------|------|
| `unit_cover` |  |
| `unit_toc` |  |
| `objectives` |  |
| `connect_recall` |  |
| `concept` |  |
| `key_points` |  |
| `comparison` |  |
| `worked_example` |  |
| `investigation` |  |
| `results_analysis` |  |
| `summary_checklist` |  |
| `quiz` |  |
| `thank_you` |  |

## Examples

`examples/life_science_with_unit_intro/` is **empty** — no content or output yet.

## Gotchas

- Editing `schema.json` changes **what the model writes** (it's also the prompt fragment); editing `template.pptx` changes **layout only**.
- Template-geometry flaws here are fixed by hand in PowerPoint, never in code — see `../../TEMPLATE_FLAWS.md`.
- Prove any change with `pytest ../../tests/` (offline) before a model run. See `run.md`.
