# run.md — subjects/math_with_unit_intro/

All commands run from the **repo root** with the project venv (`.venv/bin/python`, py3.11).

## 1. Lint the template (OFF_CANVAS / SCAFFOLD_TEXT — $0, no model)

```bash
.venv/bin/python lint_template.py subjects/math_with_unit_intro/template.pptx
```
Verified result: 97 OFF_CANVAS — decorative number-grid (many '1'/'x' boxes) far below the 11.25in canvas.

## 2. Compose + audit the bundled example (offline, no model)

```bash
# No example_content.json — cannot compose offline. Provide one first.
```
Expected: n/a (parked).

## 3. Regression via pytest (offline)

```bash
# skipped by tests/ — no example_content.json for this subject
```

## 4. Live model smoke (one small generation, costs $)

```bash
# PARKED: do not run — template needs rebuild (see docs/MATH_NOTES.md)
```
Prints a `VERDICT: PASS/FAIL` line. Use to confirm creds/model access before a batch.

## 5. Production batch for this subject

```bash
.venv/bin/python run_batch.py --input ./lessons/math_with_unit_intro --subject math_with_unit_intro --unit 1 --output ./decks/math_with_unit_intro
```
See `../../AGENT_RUNBOOK.md` §4 for S3 and manifest variants.
