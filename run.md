# run.md — repo root (top-level runbook)

Copy-paste path from a clean checkout to a verified deck. `AGENT_RUNBOOK.md` is
the narrative source of truth for backends and batch runs — this is the terse
index over it. All commands run from the repo root; py3.11.

## 0. One-time env setup

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt          # core engine, CPU only, no AI SDK
.venv/bin/pip install -r requirements-ai.txt pytest # AI backends + test runner
```

## 1. $0 offline proof the engine is healthy (no model, no network)

```bash
.venv/bin/python -m pytest tests/ -q      # 29 tests: 10 subjects compose+audit, linter, provider factory
```
This composes+audits every subject that ships `examples/<s>/example_content.json`
and pins the 5 clean subjects to 0 findings. Run before AND after any change.

## 2. Lint every template (OFF_CANVAS / SCAFFOLD_TEXT — $0)

```bash
.venv/bin/python lint_template.py subjects/*/template.pptx
```
Clean subjects: `ela`, `ela_with_unit_intro`, `geography`, `history`, `it`.
Everything else has documented findings — see `TEMPLATE_FLAWS.md` and each
`subjects/<s>/context.md`.

## 3. Live-backend smoke (one small generation, costs $)

```bash
AWS_REGION=us-east-2 DECK_MODEL_BACKEND=bedrock \
DECK_MODEL=us.anthropic.claude-sonnet-4-5-20250929-v1:0 \
.venv/bin/python scripts/_e2e_bedrock_smoke.py physics
```
Prints `VERDICT: PASS/FAIL`. Deterministic input, so the only variable is the
model call. Use to confirm creds/model access before a batch. Backend selection
(`anthropic` / `bedrock` / `openai`) is in `AGENT_RUNBOOK.md` §3 and `providers.py`.

## 4. Production batch run

```bash
.venv/bin/python run_batch.py --input ./lessons/it --subject it --unit 2 --output ./decks/it
```
S3 in/out, mixed-subject manifests, and the container invocation are all in
`AGENT_RUNBOOK.md` §4. Writes `run_report.json`; exit `0` if ≥1 deck produced.

## 5. Web UI (same engine underneath)

```bash
.venv/bin/python app.py     # dashboard at http://localhost:5000
```

## Valid subjects (verified)

- **Ready:** chemistry, ela, ela_with_unit_intro, geography, history,
  integrated_science, it, physics, social_studies, spanish.
- **Not ready:** `math` / `math_with_unit_intro` (parked — template rebuild),
  `life_science` / `life_science_with_unit_intro` (awaiting sample content).
  Do not run production batches on these four without validating first.
