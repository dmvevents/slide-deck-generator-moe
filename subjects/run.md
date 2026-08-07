# run.md — subjects/

One folder per subject (`schema.json` + `template.pptx` + `fill.py`). See
`context.md` for the contract and the per-subject status table. Per-subject
runbooks live in `subjects/<s>/run.md`. All commands from the **repo root**,
`.venv/bin/python` (py3.11).

## Compose + audit every subject that has example content ($0, offline)

```bash
.venv/bin/python -m pytest tests/test_engine.py -q
```

## Lint every template (OFF_CANVAS / SCAFFOLD_TEXT — $0)

```bash
.venv/bin/python lint_template.py subjects/*/template.pptx
```
Verified clean: `ela`, `ela_with_unit_intro`, `geography`, `history`, `it`.
Findings: `chemistry`(2), `integrated_science`(1), `physics`(1),
`social_studies`(1 scaffold), `spanish`(1), `life_science`(2),
`life_science_with_unit_intro`(2), `math`(51), `math_with_unit_intro`(97).

## Inspect a subject's schema (slide_types + fields)

```bash
.venv/bin/python -c "import json; d=json.load(open('subjects/it/schema.json'))['schema']; [print(s['slide_type'], list(s.get('fields',{}).keys())) for s in d['slides']]"
```

## Adding or fixing a subject

1. Copy the closest clean subject's three files.
2. Edit `schema.json` (field set + char budgets — this is also the prompt fragment).
3. Adjust `fill.py` to target the template's box names (see `../docs/template_authoring_guide.md`).
4. Drop a schema-valid `../examples/<subject>/example_content.json`.
5. `pytest tests/ -q` must compose it; aim for 0 audit findings.
6. Only then wire a model run: `.venv/bin/python scripts/_e2e_bedrock_smoke.py <subject>`.

Then see the subject's own `subjects/<subject>/run.md`.
