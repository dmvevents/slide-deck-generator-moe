# subjects/history/ — the history subject bundle

One subject = three files (see `../context.md` for the shared contract):

| File | Role |
|------|------|
| `schema.json` | field contract + per-field char budgets + prompt fragment (14 slide types) |
| `template.pptx` | the design — named boxes `fill.py` targets (LFS-stored) |
| `fill.py` | maps slide-JSON fields → named boxes; `fill_deck_from_content(content, template_path, out_path)`, deterministic, no model |

## Status

**clean** — template-linter clean; composed example pins to 0 audit findings.

- TEMPLATE_FLAWS.md design count: **none**.
- Template linter (`lint_template.py`, verified): clean.
- Composed-example geometry audit (verified): **0 finding(s)**.

## slide_types in `schema.json` (verified)

| slide_type | note |
|------------|------|
| `unit_intro` |  |
| `prior_knowledge` |  |
| `objectives` |  |
| `concept_intro` |  |
| `concept_two_part` |  |
| `worked_example` |  |
| `personal_relevance` |  |
| `local_relevance` |  |
| `reading_passage` |  |
| `qa_pair` | repeats (list-driven via `repeat_for`) |
| `evidence_discussion` |  |
| `skill_builder` |  |
| `vocabulary` |  |
| `closing_recap` |  |

## Examples

`examples/history/` ships a schema-valid `example_content.json` + `example_output.pptx`.

## Gotchas

- Editing `schema.json` changes **what the model writes** (it's also the prompt fragment); editing `template.pptx` changes **layout only**.
- Template-geometry flaws here are fixed by hand in PowerPoint, never in code — see `../../TEMPLATE_FLAWS.md`.
- Prove any change with `pytest ../../tests/` (offline) before a model run. See `run.md`.
