# subjects/social_studies/ — the social_studies subject bundle

One subject = three files (see `../context.md` for the shared contract):

| File | Role |
|------|------|
| `schema.json` | field contract + per-field char budgets + prompt fragment (14 slide types) |
| `template.pptx` | the design — named boxes `fill.py` targets (LFS-stored) |
| `fill.py` | maps slide-JSON fields → named boxes; `fill_deck_from_content(content, template_path, out_path)`, deterministic, no model |

## Status

**minor findings** — composes fine; a few documented template-geometry flaws remain (design edits, not code).

- TEMPLATE_FLAWS.md design count: **3 (2 overlaps, 1 scaffold-text leak)**.
- Template linter (`lint_template.py`, verified): 1 SCAFFOLD_TEXT — slide 9 'Insert Image / Video / Simulation Here…' placeholder still in template.
- Composed-example geometry audit (verified): **2 finding(s)**.

## slide_types in `schema.json` (verified)

| slide_type | note |
|------------|------|
| `unit_intro` |  |
| `step_into_story` |  |
| `what_you_already_know` |  |
| `what_youll_discover` |  |
| `explore_the_topic` |  |
| `concept_block` |  |
| `concept_grid` |  |
| `case_study` |  |
| `discussion_callouts` |  |
| `skill_builder` |  |
| `test_your_understanding` |  |
| `check_your_responses` |  |
| `vocabulary` |  |
| `closing_recap` |  |

## Examples

`examples/social_studies/` ships a schema-valid `example_content.json` + `example_output.pptx`.

## Gotchas

- Editing `schema.json` changes **what the model writes** (it's also the prompt fragment); editing `template.pptx` changes **layout only**.
- Template-geometry flaws here are fixed by hand in PowerPoint, never in code — see `../../TEMPLATE_FLAWS.md`.
- Prove any change with `pytest ../../tests/` (offline) before a model run. See `run.md`.
