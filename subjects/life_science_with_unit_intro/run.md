# run.md — subjects/life_science_with_unit_intro/

All commands run from the **repo root** with the project venv (`.venv/bin/python`, py3.11).

## 1. Lint the template (OFF_CANVAS / SCAFFOLD_TEXT — $0, no model)

```bash
.venv/bin/python lint_template.py subjects/life_science_with_unit_intro/template.pptx
```
Verified result: 2 OFF_CANVAS — slide 8 '& QUICK CHECKS' to 20.6in; slide 13 'FOR' to 21.7in.

## 2. Compose + audit the bundled example (offline, no model)

```bash
# No example_content.json — add examples/life_science_with_unit_intro/example_content.json first.
```
Expected: n/a (awaiting content).

## 3. Regression via pytest (offline)

```bash
# skipped by tests/ — examples/life_science_with_unit_intro/ is empty
```

## 4. Live model smoke (one small generation, costs $)

```bash
# smoke uses example_content.json as source; none exists yet.
# _e2e_bedrock_smoke.py will fall back to 'Introductory lesson content.'
# AWS_REGION=us-east-2 DECK_MODEL_BACKEND=bedrock DECK_MODEL=... \
#   .venv/bin/python scripts/_e2e_bedrock_smoke.py life_science_with_unit_intro
```
Prints a `VERDICT: PASS/FAIL` line. Use to confirm creds/model access before a batch.

## 5. Production batch for this subject

```bash
.venv/bin/python run_batch.py --input ./lessons/life_science_with_unit_intro --subject life_science_with_unit_intro --unit 1 --output ./decks/life_science_with_unit_intro
```
See `../../AGENT_RUNBOOK.md` §4 for S3 and manifest variants.
