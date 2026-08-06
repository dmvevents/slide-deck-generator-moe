# Deploying the deck engine on external infrastructure

This engine turns lesson files into finished PowerPoint decks. It has ONE
dependency on an AI model -- a single generation call per lesson -- behind
a swappable backend. Everything else (templates, text fitting, layout
healing, auditing, .pptx assembly) is deterministic CPU code.

## The model backend (pick one)

Set `DECK_MODEL_BACKEND` and the backend's config via environment vars.

### 1. AWS Bedrock  (`DECK_MODEL_BACKEND=bedrock`)
```
AWS_REGION=us-east-1
DECK_MODEL=anthropic.claude-3-5-sonnet-20241022-v2:0   # any Bedrock model id / inference-profile ARN
DECK_BEDROCK_MAX_CONCURRENCY=4                          # optional
```
Uses the Bedrock **Converse** API (boto3), so the same code works across
Claude / Llama / Mistral / Titan -- just change `DECK_MODEL`. AWS creds come
from the standard chain (instance role, profile, or env).

### 2. Self-hosted GPU model, OpenAI-compatible  (`DECK_MODEL_BACKEND=openai`)
```
DECK_OPENAI_BASE_URL=http://your-gpu-host:8000/v1      # vLLM / TGI / SageMaker shim / Azure
DECK_OPENAI_API_KEY=none                                # token if the endpoint needs one
DECK_MODEL=llama-3.3-70b
DECK_OPENAI_CONCURRENCY=4                               # optional
```
vLLM and TGI both expose the OpenAI Chat Completions API out of the box.

### 3. Anthropic API  (`DECK_MODEL_BACKEND=anthropic`, default)
```
ANTHROPIC_API_KEY=sk-...
DECK_MODEL=claude-sonnet-4-5                            # optional
```
Uses the native Batch API for cost/throughput.

Common optional var: `DECK_MAX_TOKENS` (default 64000).

## Running

### Headless batch (for agents, cron, Step Functions, scripts)
```
python run_batch.py --input <folder | s3://bucket/prefix/> \
                    --subject <subject> --unit <n> \
                    --output <folder | s3://bucket/prefix/>
```
- `--input` accepts a local folder OR an `s3://` prefix.
- `--output` accepts a local folder OR an `s3://` prefix.
- Per-file subject/unit instead of global: pass `--manifest run.json`
  (`{"input": "...", "files": [{"filename": "x.docx", "subject": "it", "unit": "2"}]}`).
- Writes each `.pptx` plus a `run_report.json` (per-file status + audit
  findings) to the output location.
- Exit code 0 if >=1 deck was produced, else 1.
- One unreadable/failed file is skipped and reported; it never sinks the batch.

### Interactive web UI (optional, for humans)
```
python app.py         # serves the drag-and-drop dashboard on :5000
```
The UI uses the exact same backend and compose path as the CLI.

## Container

```
docker build -t moe-deck-engine .
docker run --rm \
  -e DECK_MODEL_BACKEND=bedrock -e DECK_MODEL=<id> -e AWS_REGION=us-east-1 \
  moe-deck-engine \
  python run_batch.py --input s3://moe-lessons/it/ --subject it --unit 2 \
                      --output s3://moe-decks/it/
```
The image installs LibreOffice + poppler for rendering/QA and all three AI
backends. To slim it, trim `requirements-ai.txt` to just the backend you use.

## What runs where
- **CPU only:** everything except the one generation call. No GPU required
  by this container.
- **Your model endpoint:** the generation call (and the optional
  field-shortening call in validate_and_fix, same backend).
- **S3 (optional):** input lessons and output decks, if you use `s3://` paths.

## Subjects ready now
chemistry, ela, ela_with_unit_intro, geography, history, integrated_science,
it, physics, social_studies, spanish. (life_science variants: untested, no
sample content. math: parked, template rebuild needed -- see TEMPLATE_FLAWS.)
