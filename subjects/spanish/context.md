# subjects/spanish/ — the spanish subject bundle

One subject = three files (see `../context.md` for the shared contract):

| File | Role |
|------|------|
| `schema.json` | field contract + per-field char budgets + prompt fragment (15 slide types) |
| `template.pptx` | the design — named boxes `fill.py` targets (LFS-stored) |
| `fill.py` | maps slide-JSON fields → named boxes; `fill_deck_from_content(content, template_path, out_path)`, deterministic, no model |

## Status

**minor findings** — composes fine; a few documented template-geometry flaws remain (design edits, not code).

- TEMPLATE_FLAWS.md design count: **3 (1 overlap, 1 off-slide label, 1 short box)**.
- Template linter (`lint_template.py`, verified): **clean (0 OFF_CANVAS)**. The 'SECTION 1.2' label (was parked at x=-71.7in, 71in off the LEFT edge, invisible) was moved into the header band at x=16.0in — Flaw B fix, commit 6952171. (Note: slide 2 still has a Flaw-A overlap + Flaw-D short box on the question/body pair — designer judgment, not auto-fixed.)
- Composed-example geometry audit (verified): **2 finding(s)**.

## slide_types in `schema.json` (verified)

| slide_type | note |
|------------|------|
| `section_intro` |  |
| `lesson_intro` |  |
| `vocab_table` | repeats (list-driven via `repeat_for`) |
| `expressions_list` | repeats (list-driven via `repeat_for`) |
| `cultural_note` |  |
| `grammar_notes` |  |
| `roleplay_dialogue` | repeats (list-driven via `repeat_for`) |
| `practice_choice` |  |
| `speak_write_task` |  |
| `culture_spotlight` |  |
| `review_questions` | repeats (list-driven via `repeat_for`) |
| `task_project` |  |
| `key_takeaways` |  |
| `learning_checklist` |  |
| `quick_recap_reflection` |  |

## Examples

`examples/spanish/` ships a schema-valid `example_content.json` + `example_output.pptx`.

## Gotchas

- Editing `schema.json` changes **what the model writes** (it's also the prompt fragment); editing `template.pptx` changes **layout only**.
- Template-geometry flaws here are fixed by hand in PowerPoint, never in code — see `../../TEMPLATE_FLAWS.md`.
- Prove any change with `pytest ../../tests/` (offline) before a model run. See `run.md`.
