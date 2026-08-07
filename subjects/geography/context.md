# subjects/geography/ — the geography subject bundle

One subject = three files (see `../context.md` for the shared contract):

| File | Role |
|------|------|
| `schema.json` | field contract + per-field char budgets + prompt fragment (16 slide types) |
| `template.pptx` | the design — named boxes `fill.py` targets (LFS-stored) |
| `fill.py` | maps slide-JSON fields → named boxes; `fill_deck_from_content(content, template_path, out_path)`, deterministic, no model |

## Status

**clean** — template-linter clean; composed example pins to 0 audit findings.

- TEMPLATE_FLAWS.md design count: **none**.
- Template linter (`lint_template.py`, verified): clean.
- Composed-example geometry audit (verified): **1 finding(s)**.

## slide_types in `schema.json` (verified)

| slide_type | note |
|------------|------|
| `unit_intro` |  |
| `prior_knowledge` |  |
| `objectives` |  |
| `concept_overview` |  |
| `concept_three_part` |  |
| `modelled_thinking` |  |
| `worked_example` |  |
| `reasons_grid` |  |
| `group_scenario` |  |
| `connection_example` |  |
| `real_world_examples` |  |
| `discussion_corner` |  |
| `reflection_questions` |  |
| `chapter_summary` |  |
| `suggested_project` |  |
| `check_understanding` |  |

## Examples

`examples/geography/` ships a schema-valid `example_content.json` + `example_output.pptx`.

## Gotchas

- Editing `schema.json` changes **what the model writes** (it's also the prompt fragment); editing `template.pptx` changes **layout only**.
- Template-geometry flaws here are fixed by hand in PowerPoint, never in code — see `../../TEMPLATE_FLAWS.md`.
- Prove any change with `pytest ../../tests/` (offline) before a model run. See `run.md`.
