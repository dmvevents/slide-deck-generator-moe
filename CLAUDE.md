# CLAUDE.md — agent entry point for the MoE Slide Deck Generation Engine

This file orients an autonomous agent (or a new engineer) fast. It is the
**map**; the prose lives in the docs it points at. Read this, then the one or
two files relevant to your task — don't read the whole tree.

> Companion human docs already exist and are authoritative for narrative detail:
> `AGENT_RUNBOOK.md` (copy-paste setup + run), `README.md`, `docs/architecture.md`,
> `docs/generation_rules.md`, `TEMPLATE_FLAWS.md`, `DEPLOY.md`, `HANDOFF.md`.
> This file and the per-directory `context.md` files are the agent-navigable
> index over them.

## What this system is (one line)

`lesson file (.docx/.pdf/.txt) → extract text → [AI: text → slide JSON] → fill
named boxes in a subject template.pptx → fit / heal / audit → finished .pptx`

Exactly **one** step touches a model (the text→slide-JSON call). Everything else
is deterministic CPU Python. The AI step is isolated behind `providers.py`, so
the backend is one env var (`DECK_MODEL_BACKEND`) with no pipeline code change.

## The pipeline, stage by stage (and the file that owns each)

1. **Extract** — `app.py:extract_text()` reads docx/pdf/txt to plain text.
2. **Generate (the only AI call)** — `providers.py:get_provider().generate_batch()`
   turns (system prompt + subject `schema.json` + raw text) into slide JSON.
3. **Validate & fix** — `validate_and_fix.py` trims content to the schema's
   per-field character budgets. **Wired for ELA only** today (via a
   `capacity_map`); other subjects skip it. See `context.md` in the repo root
   notes below.
4. **Compose / fill** — `app.py:compose_deck()` → the subject's `fill.py`
   `fill_deck_from_content()` writes text/images into the named boxes of
   `subjects/<subject>/template.pptx`.
5. **Audit** — `audit_layout.py:audit_deck()` measures real glyph geometry and
   reports OVERFLOW / COLLISION findings. Advisory (never raises). Clean = `[]`.
   Complementary: `lint_template.py:lint_deck()` catches the two things the
   geometry auditor can't — **OFF_CANVAS** boxes (outside the 20×11.25 canvas)
   and **SCAFFOLD_TEXT** leaks (judge on the composed deck). See `TEMPLATE_FLAWS.md`.

Shared seam used by BOTH the web app (`app.py:run_pipeline`) and the headless
CLI (`run_batch.py`): `compose_deck()` + `audit_deck_file()`.

## Where things live (see each dir's `context.md` for detail)

| Path | What | Start here for… |
|------|------|-----------------|
| `app.py` | Flask app + all shared engine helpers | the pipeline seam, prompt, registry |
| `providers.py` | swappable AI backend (anthropic/bedrock/openai) | changing/where the model call goes |
| `run_batch.py` | headless batch CLI (local or `s3://`) | unattended generation |
| `subjects/<s>/` | `schema.json` + `template.pptx` + `fill.py` per subject | adding/fixing a subject |
| `scripts/` | 4-step Anthropic Message Batches workflow + smoke | large discounted batch runs |
| `tests/` | pytest harness ($0, no-AI) | proving a change didn't regress |
| `examples/<s>/` | `example_content.json` + `example_output.pptx` | the exact slide-JSON shape per subject |
| `docs/` | architecture, generation rules, per-subject notes | deep narrative |

## Backend selection (verified)

`DECK_MODEL_BACKEND` ∈ `{anthropic, bedrock, openai}` (default `anthropic`).

- **Bedrock** (this deployment's choice): uses the Converse API + standard AWS
  cred chain. **Verified working** on `us-east-2` with
  `us.anthropic.claude-sonnet-4-5-20250929-v1:0` — full physics deck composed,
  0 audit findings. Set `AWS_REGION`, `DECK_MODEL` (a model id or inference
  profile id/ARN). Batches run via bounded `ThreadPoolExecutor` (no native
  batch). Repro: `scripts/_e2e_bedrock_smoke.py`.
- **Anthropic**: native Message Batches API (50% discount / 24h SLA) — the only
  backend with true batch; see `scripts/`.
- **OpenAI-compatible**: any vLLM/TGI/Azure/OpenAI endpoint via 2 env vars.

## Fastest proof the engine is healthy (no model, no cost)

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python -m pytest tests/ -q          # 20 tests, all $0/offline
```
`tests/` composes+audits every subject's bundled example content, so a broken
template/fill/schema is caught without spending a cent. Run this before and
after any change.

## Ground rules for agents working here

- **The model writes content; the engine typesets. Quality is by measurement**
  (`audit_layout`), not by eye. Don't loosen the auditor to make a deck "pass."
- **Never commit secrets.** `.gitignore` excludes `api_key.txt` and `*.env`.
  The API key is read from `ANTHROPIC_API_KEY` (or a local `api_key.txt`); it is
  never committed. (Known smell: `app.py` startup logs a key prefix — see
  `context.md`.)
- **Prove changes with `tests/`** and, for a model-path change, with
  `scripts/_e2e_bedrock_smoke.py`. The repo shipped with zero tests; keep the
  harness green.
- **Subject reality** (corrects older docs): 14 subjects have full
  template+schema+fill. Documented-clean: `ela`, `ela_with_unit_intro`,
  `history`, `it`, `physics`. Minor geometry findings: `geography`,
  `integrated_science`, `social_studies`, `spanish`, `chemistry`. **Math is
  parked** (decorative-grid template broke the healer; needs a template
  rebuild — see `TEMPLATE_FLAWS.md`). Life Science awaits sample content.
- `validate_and_fix` (the char-limit solver) is wired for **ELA only**;
  extending it to other subjects is a known improvement, not a bug.
