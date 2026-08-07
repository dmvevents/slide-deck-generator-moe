# run.md — subjects/spanish/

All commands run from the **repo root** with the project venv (`.venv/bin/python`, py3.11).

## 1. Lint the template (OFF_CANVAS / SCAFFOLD_TEXT — $0, no model)

```bash
.venv/bin/python lint_template.py subjects/spanish/template.pptx
```
Verified result: clean (0 OFF_CANVAS). The 'SECTION 1.2' label (was at x=-71.7in, 71in off the LEFT edge) was moved into the header band at x=16.0in — Flaw B fix, commit 6952171. (slide 2 still has a Flaw-A overlap + Flaw-D short box — designer judgment.)

## 2. Compose + audit the bundled example (offline, no model)

```bash
.venv/bin/python - <<'PY'
import json, sys; sys.path.insert(0, ".")
import app
content = json.load(open("examples/spanish/example_content.json"))
pptx = app.compose_deck("spanish-run", "spanish", "U1", json.dumps(content))
print("audit findings:", len(app.audit_deck_file(pptx)), "->", pptx)
PY
```
Expected: 2 finding(s) (documented, see context.md).

## 3. Regression via pytest (offline)

```bash
.venv/bin/python -m pytest tests/test_engine.py -q -k spanish
```

## 4. Live model smoke (one small generation, costs $)

```bash
AWS_REGION=us-east-2 DECK_MODEL_BACKEND=bedrock \
DECK_MODEL=us.anthropic.claude-sonnet-4-5-20250929-v1:0 \
.venv/bin/python scripts/_e2e_bedrock_smoke.py spanish
```
Prints a `VERDICT: PASS/FAIL` line. Use to confirm creds/model access before a batch.

## 5. Production batch for this subject

```bash
.venv/bin/python run_batch.py --input ./lessons/spanish --subject spanish --unit 1 --output ./decks/spanish
```
See `../../AGENT_RUNBOOK.md` §4 for S3 and manifest variants.
