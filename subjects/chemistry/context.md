# subjects/chemistry/ — the chemistry subject bundle

One subject = three files (see `../context.md` for the shared contract):

| File | Role |
|------|------|
| `schema.json` | field contract + per-field char budgets + prompt fragment (11 slide types) |
| `template.pptx` | the design — named boxes `fill.py` targets (LFS-stored) |
| `fill.py` | maps slide-JSON fields → named boxes; `fill_deck_from_content(content, template_path, out_path)`, deterministic, no model |

## Status

**minor findings** — composes fine; a few documented template-geometry flaws remain (design edits, not code).

- TEMPLATE_FLAWS.md design count: **5 (3 overlaps, 2 off-slide buttons, 1 crowded closing box)**.
- Template linter (`lint_template.py`, verified): **clean (0 OFF_CANVAS)**. Both former off-canvas buttons — slide 4 'BACK' (was to 24.4in; moved right of the sibling BRIDGE box and trimmed 6.99→3.50in to fit, label intact) and slide 17 'SECTION…' (was to 22.5in) — moved on-canvas, Flaw B fix, commit 6952171. (chemistry still has documented Flaw-A overlaps on slides 14/15/18 + a Flaw-D closing box — designer judgment.)
- Composed-example geometry audit (verified): **3 finding(s)**.

## slide_types in `schema.json` (verified)

| slide_type | note |
|------------|------|
| `unit_intro` |  |
| `unit_goal` |  |
| `objectives` |  |
| `bridge_back` |  |
| `subsection_divider` | repeats (list-driven via `repeat_for`) |
| `subsection_content` | repeats (list-driven via `repeat_for`) |
| `activity` | repeats (list-driven via `repeat_for`) |
| `interactive_section` |  |
| `learning_checklist` |  |
| `quick_recap` |  |
| `next_section_teaser` |  |

## Examples

`examples/chemistry/` ships a schema-valid `example_content.json` + `example_output.pptx`.

## Gotchas

- Editing `schema.json` changes **what the model writes** (it's also the prompt fragment); editing `template.pptx` changes **layout only**.
- Template-geometry flaws here are fixed by hand in PowerPoint, never in code — see `../../TEMPLATE_FLAWS.md`.
- Prove any change with `pytest ../../tests/` (offline) before a model run. See `run.md`.
