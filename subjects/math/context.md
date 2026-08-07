# subjects/math/ — the math subject bundle

One subject = three files (see `../context.md` for the shared contract):

| File | Role |
|------|------|
| `schema.json` | field contract + per-field char budgets + prompt fragment (8 slide types) |
| `template.pptx` | the design — named boxes `fill.py` targets (LFS-stored) |
| `fill.py` | maps slide-JSON fields → named boxes; `fill_deck_from_content(content, template_path, out_path)`, deterministic, no model |

## Status

**parked** — template needs a full rebuild by the Math team before use; excluded from generation.

- TEMPLATE_FLAWS.md design count: **full rebuild by Math team — decorative-grid template broke the healer**.
- Template linter (`lint_template.py`, verified): 51 OFF_CANVAS — decorative number-grid + off-canvas 'Table of content'/'Page' boxes.
- No composed-example audit (no example content yet).

## slide_types in `schema.json` (verified)

| slide_type | note |
|------------|------|
| `key_concepts` |  |
| `vocabulary` |  |
| `concept_compare` |  |
| `concept_explain` |  |
| `number_types` |  |
| `examples` |  |
| `practice` |  |
| `history` |  |

## Examples

`examples/math/` has **only** `example_output.pptx` — **no** `example_content.json`, so `tests/` skips it.

## Gotchas

- Editing `schema.json` changes **what the model writes** (it's also the prompt fragment); editing `template.pptx` changes **layout only**.
- Template-geometry flaws here are fixed by hand in PowerPoint, never in code — see `../../TEMPLATE_FLAWS.md`.
- Prove any change with `pytest ../../tests/` (offline) before a model run. See `run.md`.
