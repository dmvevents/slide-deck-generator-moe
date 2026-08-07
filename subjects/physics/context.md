# subjects/physics/ — the physics subject bundle

One subject = three files (see `../context.md` for the shared contract):

| File | Role |
|------|------|
| `schema.json` | field contract + per-field char budgets + prompt fragment (14 slide types) |
| `template.pptx` | the design — named boxes `fill.py` targets (LFS-stored) |
| `fill.py` | maps slide-JSON fields → named boxes; `fill_deck_from_content(content, template_path, out_path)`, deterministic, no model |

## Status

**minor findings** — composes fine; a few documented template-geometry flaws remain (design edits, not code).

- TEMPLATE_FLAWS.md design count: **1 (1 off-slide button)**.
- Template linter (`lint_template.py`, verified): **clean (0 OFF_CANVAS)**. The former slide-20 'FOR' button (was off-canvas to 21.7in, shared closing-button template with integrated_science) was moved on-canvas — Flaw B fix, commit 6952171. Physics is now both linter-clean and composed-audit-clean.
- Composed-example geometry audit (verified): **0 finding(s)**.

## slide_types in `schema.json` (verified)

| slide_type | note |
|------------|------|
| `unit_intro` |  |
| `unit_goal` |  |
| `key_vocabulary` |  |
| `bridge_back` |  |
| `concept_intro` |  |
| `concept_with_sidebar` | repeats (list-driven via `repeat_for`) |
| `newtons_law` | repeats (list-driven via `repeat_for`) |
| `activity` | repeats (list-driven via `repeat_for`) |
| `summary_block` |  |
| `quiz` |  |
| `matching_activity` |  |
| `fill_in_blank` |  |
| `reflect` |  |
| `unit_summary` |  |

## Examples

`examples/physics/` ships a schema-valid `example_content.json` + `example_output.pptx`.

## Gotchas

- Editing `schema.json` changes **what the model writes** (it's also the prompt fragment); editing `template.pptx` changes **layout only**.
- Template-geometry flaws here are fixed by hand in PowerPoint, never in code — see `../../TEMPLATE_FLAWS.md`.
- Prove any change with `pytest ../../tests/` (offline) before a model run. See `run.md`.
