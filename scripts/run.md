# run.md — scripts/

Batch workflows + the backend smoke. See `context.md` for what each script is.
All commands from the **repo root** with `.venv/bin/python` (py3.11).

## Backend smoke (the one you'll run most) — one small generation, costs $

```bash
AWS_REGION=us-east-2 DECK_MODEL_BACKEND=bedrock \
DECK_MODEL=us.anthropic.claude-sonnet-4-5-20250929-v1:0 \
.venv/bin/python scripts/_e2e_bedrock_smoke.py physics
```
Deterministic input (the subject's `example_content.json` as source), so the
only variable is the model call. Prints `VERDICT: PASS/FAIL`. Swap `physics`
for any subject with example content. Verified on Bedrock `us-east-2`.

## Anthropic Message Batches — the 4-step discounted flow (backend = anthropic)

Run in order; each step is separate so a 24h batch survives a disconnect.

```bash
.venv/bin/python scripts/0_prepare_content.py   # normalize raw source -> one content JSON per deck
.venv/bin/python scripts/1_build_batch.py --content-dir content/ --subject it --unit 2 --out batches/it.jsonl
.venv/bin/python scripts/2_submit_batch.py       # submit the .jsonl to the Batches API
.venv/bin/python scripts/3_check_and_fetch.py    # poll, then fetch when the batch ends
.venv/bin/python scripts/4_fill_template.py      # compose fetched slide-JSON -> .pptx
```
Prereq: content-team output must already be **one JSON file per section** (see
`../examples/` for the shape). Structuring messy prose into that shape is a
separate upstream pass.

## Verify a script imports cleanly ($0, no run)

```bash
.venv/bin/python -c "import ast; [ast.parse(open(f).read()) for f in __import__('glob').glob('scripts/*.py')]; print('scripts parse OK')"
```

For the backend-agnostic single-shot batch, use `../run_batch.py` (see
`../run.md` §4 and `../AGENT_RUNBOOK.md` §4).
