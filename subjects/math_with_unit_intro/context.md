# subjects/math_with_unit_intro/ — the math_with_unit_intro subject bundle

One subject = three files (see `../context.md` for the shared contract):

| File | Role |
|------|------|
| `schema.json` | field contract + per-field char budgets + prompt fragment (11 slide types) |
| `template.pptx` | the design — named boxes `fill.py` targets (LFS-stored) |
| `fill.py` | maps slide-JSON fields → named boxes; `fill_deck_from_content(content, template_path, out_path)`, deterministic, no model |

## Status

**parked** — template needs a full rebuild by the Math team before use; excluded from generation.

- TEMPLATE_FLAWS.md design count: **full rebuild by Math team — decorative-grid template broke the healer**.
- Template linter (`lint_template.py`, verified): 97 OFF_CANVAS — decorative number-grid (many '1'/'x' boxes) far below the 11.25in canvas.
- No composed-example audit (no example content yet).

## slide_types in `schema.json` (verified)

| slide_type | note |
|------------|------|
| `unit_cover` |  |
| `learning_outcome` |  |
| `introduction` |  |
| `key_concepts` |  |
| `vocabulary` |  |
| `concept_compare` |  |
| `concept_explain` |  |
| `number_types` |  |
| `examples` |  |
| `practice` |  |
| `history` |  |

## Examples

`examples/math_with_unit_intro/` has **only** `example_output.pptx` — **no** `example_content.json`, so `tests/` skips it.

## Gotchas

- Editing `schema.json` changes **what the model writes** (it's also the prompt fragment); editing `template.pptx` changes **layout only**.
- Template-geometry flaws here are fixed by hand in PowerPoint, never in code — see `../../TEMPLATE_FLAWS.md`.
- Prove any change with `pytest ../../tests/` (offline) before a model run. See `run.md`.
