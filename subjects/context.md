# subjects/ — one folder per subject, three files each

A subject is fully supported when its folder has all three:

- **`schema.json`** — the field contract. Shape: `{"schema": {"slides": [...]}}`.
  Each slide has a `slide_type` and a `fields` dict where **each field VALUE is a
  natural-language spec string that carries the character limit** (e.g.
  `"max 150 chars -- the 'My Goal' line"`). Optional `repeat_for` handles lists.
  This one file is simultaneously the field contract, the length budget, and the
  prompt fragment the model sees. **Editing the schema changes what the model
  writes.**
- **`template.pptx`** — the design. Named boxes/placeholders that `fill.py`
  targets. (LFS-stored.) **Editing the template changes layout only**, never
  content.
- **`fill.py`** — the wiring. `fill_deck_from_content(content, template_path,
  out_path)` maps slide-JSON fields → named boxes and writes the .pptx. Pure,
  deterministic, no model.

## Status by subject (verify with `pytest tests/` before trusting)

| Subject | State |
|---------|-------|
| `ela`, `ela_with_unit_intro`, `history`, `it`, `physics` | **clean** — audit findings must stay 0 (pinned in `tests/`) |
| `geography`, `integrated_science`, `social_studies`, `spanish`, `chemistry` | compose fine; minor documented geometry findings |
| `math`, `math_with_unit_intro` | **parked** — decorative-grid template broke the healer (721 false fixes); needs a template rebuild before use. See `../TEMPLATE_FLAWS.md` + `../docs/MATH_NOTES.md` |
| `life_science`, `life_science_with_unit_intro` | template+schema present, awaiting real sample content; see `../docs/LIFE_SCIENCE_NOTES.md` |

## Adding or fixing a subject

1. Copy the closest clean subject's three files as a starting point.
2. Edit `schema.json` for the field set + char budgets you want.
3. Adjust `fill.py` to target the template's box names.
4. Drop a real `examples/<subject>/example_content.json` matching the schema.
5. `pytest tests/ -q` must compose it to a real .pptx; aim for 0 audit findings.
6. Only then wire a model run (`../scripts/_e2e_bedrock_smoke.py <subject>`).

`../docs/template_authoring_guide.md` is the deep guide for step 3.
