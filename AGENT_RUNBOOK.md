# Agent Runbook — Slide Deck Generation Engine

Audience: Anton's team, and any autonomous agent picking up this work.
This document is written so an agent can get the engine running, verify it,
and continue development **without further human input**. Every command is
copy-pasteable. Every decision point states the rule to follow.

---

## 0. What this system is (context for an agent)

This engine converts lesson documents (`.docx` / `.pdf` / `.txt`) into
finished PowerPoint decks. It has exactly **one** dependency on an AI model:
a single generation call per lesson that turns lesson text into structured
slide JSON. Everything else — reading files, filling templates, fitting
text, healing layout, auditing, assembling the `.pptx` — is deterministic
Python that runs on CPU with no model involved and no GPU required.

Architecture in one line:
```
lesson file → extract text → [AI: text→slide JSON] → fill template → fit/heal/audit → .pptx
```

The AI step is isolated behind a swappable provider layer (`providers.py`).
Selecting a backend is one environment variable; no pipeline code changes.

---

## 1. Prerequisites

- Python 3.11+ (3.11 recommended; matches the Docker image).
- For rendering/QA (optional but recommended): LibreOffice + poppler-utils.
- The chosen model backend's SDK only (see §3). No SDK is needed to import
  or run the composition engine itself.

Non-container install:
```bash
pip install -r requirements.txt          # core engine, CPU only, no AI SDK
pip install -r requirements-ai.txt        # AI backends — or install just one (see §3)
```

Container install (preferred for reproducibility):
```bash
docker build -t moe-deck-engine .
```

---

## 2. Fastest possible smoke test (no AI, proves the engine works)

This composes a real deck from bundled example content, bypassing the AI
step, so you can confirm the CPU engine works before wiring up a model.

```bash
python - <<'PY'
import json, sys, importlib.util
sys.path.insert(0, ".")
import fill_logic
spec = importlib.util.spec_from_file_location("fill_it", "subjects/it/fill.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
content = json.load(open("examples/it/example_content.json"))
m.fill_deck_from_content(content, "subjects/it/template.pptx", "/tmp/smoke.pptx")
import audit_layout
print("audit findings:", len(audit_layout.audit_deck("/tmp/smoke.pptx", [])))
print("OK -> /tmp/smoke.pptx")
PY
```
Expected: a `/tmp/smoke.pptx` is produced and audit findings print (0–1 is
normal for `it`). If this works, the engine is healthy and only the model
backend remains to configure.

---

## 3. Configure the model backend (pick ONE)

Set `DECK_MODEL_BACKEND` and that backend's variables. Full source of truth
is `providers.py`.

### Option A — AWS Bedrock  (recommended if you use Bedrock)
```bash
export DECK_MODEL_BACKEND=bedrock
export AWS_REGION=us-east-1
export DECK_MODEL=anthropic.claude-3-5-sonnet-20241022-v2:0   # any Bedrock model id / inference-profile ARN
# optional: export DECK_BEDROCK_MAX_CONCURRENCY=4
pip install boto3
```
AWS credentials come from the standard chain (instance role, profile, or
env vars). Uses the Bedrock **Converse** API, so switching model family
(Claude / Llama / Mistral / Titan) is just a different `DECK_MODEL`.

### Option B — Self-hosted GPU model behind an OpenAI-compatible endpoint
(vLLM, TGI, SageMaker with an OpenAI shim, Azure OpenAI, or OpenAI itself)
```bash
export DECK_MODEL_BACKEND=openai
export DECK_OPENAI_BASE_URL=http://YOUR-GPU-HOST:8000/v1
export DECK_OPENAI_API_KEY=none        # a token if your endpoint requires one
export DECK_MODEL=llama-3.3-70b        # the served model name
# optional: export DECK_OPENAI_CONCURRENCY=4
pip install openai
```

### Option C — Anthropic API (current dev default)
```bash
export DECK_MODEL_BACKEND=anthropic
export ANTHROPIC_API_KEY=sk-...
export DECK_MODEL=claude-sonnet-4-5    # optional
pip install anthropic
```

Common optional: `export DECK_MAX_TOKENS=64000` (default).

---

## 4. Run it — the headless batch command

This is the primary entrypoint for automation/agents. No web UI, no clicks.

### Local folders
```bash
python run_batch.py \
  --input  ./lessons \
  --subject it \
  --unit 2 \
  --output ./decks
```

### S3 in / S3 out (AWS-native, fully hands-off)
```bash
python run_batch.py \
  --input  s3://YOUR-BUCKET/lessons/it/ \
  --subject it \
  --unit 2 \
  --output s3://YOUR-BUCKET/decks/it/
```

### Mixed subjects in one run (per-file control) — use a manifest
Create `run.json`:
```json
{
  "input": "./lessons",
  "files": [
    {"filename": "ergonomics.docx",   "subject": "it",       "unit": "2"},
    {"filename": "photosynthesis.pdf","subject": "integrated_science", "unit": "1"}
  ]
}
```
Then:
```bash
python run_batch.py --manifest run.json --output ./decks
```

### In the container
```bash
docker run --rm \
  -e DECK_MODEL_BACKEND=bedrock \
  -e DECK_MODEL=anthropic.claude-3-5-sonnet-20241022-v2:0 \
  -e AWS_REGION=us-east-1 \
  moe-deck-engine \
  python run_batch.py --input s3://YOUR-BUCKET/lessons/it/ \
                      --subject it --unit 2 \
                      --output s3://YOUR-BUCKET/decks/it/
```

### Outputs
Each run writes to `--output`:
- one `<deck_id>.pptx` per lesson that succeeded, and
- `run_report.json` — per-file status (`ok` / `generation_failed` /
  `compose_failed`) plus audit-finding counts and any read failures.

Exit code: `0` if ≥1 deck was produced, else `1`. One bad file is skipped
and reported; it never sinks the batch.

### Optional: the human web UI (same engine underneath)
```bash
python app.py     # dashboard at http://localhost:5000
```

---

## 5. Valid subjects

Ready and audited: `chemistry`, `ela`, `ela_with_unit_intro`, `geography`,
`history`, `integrated_science`, `it`, `physics`, `social_studies`,
`spanish`.

Not ready: `life_science`, `life_science_with_unit_intro` (no sample
content yet — untested end-to-end). `math`, `math_with_unit_intro`
(templates need a rebuild — see `TEMPLATE_FLAWS.md`). Do not run production
batches on these four without validating first.

---

## 6. How to verify quality (what an agent should check)

After a run, an agent should:
1. Read `run_report.json`; treat any `generation_failed` / `compose_failed`
   as items to retry or flag. `audit_findings > 0` means a deck has a
   layout issue worth a look.
2. Re-audit any deck directly:
   ```bash
   python audit_layout.py path/to/deck.pptx
   ```
   Exit code `1` and a printed findings list = layout problems
   (OVERFLOW = text taller than its box; COLLISION = two text boxes
   overlapping). `CLEAN` = good.
3. The readability rule is enforced automatically: body text never renders
   below **22 pt**; only captions/annotations/buttons may go smaller. If a
   box genuinely can't fit its content at 22 pt after the box is grown into
   free space, it's a **template** problem, not a code problem — see §8.

---

## 7. Repository map (where things live)

```
app.py                  Flask web UI + shared pipeline functions
run_batch.py            Headless CLI entrypoint (agents use this)
providers.py            Swappable AI backend (bedrock / openai / anthropic)
fill_logic.py           Shared helpers: set_lines, save_deck, fitting glue
fit_text.py             The text FITTER (font measurement, 22pt floor, box growth)
heal_template.py        Template overlap REPAIR tool (run once per template)
audit_layout.py         Deterministic layout AUDITOR (QA gate)
validate_and_fix.py     Optional per-field length shortening (uses provider)
image_assets.py         Pull images from a manifest/repo into photo slots
box_capacity.py         Measures how much text a template box can hold

subjects/<name>/
    schema.json         WHAT content to generate (the AI's contract/form)
    template.pptx       The visual DESIGN (a real editable PowerPoint file)
    fill.py             WIRING: maps generated fields -> named template boxes

examples/<name>/        Sample content + sample outputs per subject
docs/                   architecture, generation rules, template authoring
TEMPLATE_FLAWS.md       Known template-level issues needing design edits
DEPLOY.md               Deployment specifics (this runbook's companion)
```

Per-subject mental model:
- `schema.json` = decision-making (what slides, what fields, length limits)
- `template.pptx` = style & shape (design lives here, editable by designers)
- `fill.py` = the mapping between them (field X → box "TextBox N")

---

## 8. How an agent extends the system (continuing the work)

### Add a new subject
1. Obtain a designed `template.pptx` (a real PowerPoint with named text
   boxes). Put it at `subjects/<name>/template.pptx`.
2. Write `subjects/<name>/schema.json` describing the slides and fields,
   with per-field char limits. Copy an existing subject's schema as a model.
3. Write `subjects/<name>/fill.py` mapping each field to its box name,
   following an existing `fill.py` (they all share the same helpers from
   `fill_logic.py`). Every subject must call `load_fonts_from_template()`
   first and `save_deck()` last — those do the fitting/healing/audit-safe
   save.
4. Run `python heal_template.py subjects/<name>/template.pptx --inplace`
   once to repair any overlapping boxes (keeps a `.bak`). Guardrails skip
   structured layouts; review its printed log.
5. Generate a test deck (see §2 pattern) and run `audit_layout.py`. Iterate
   on the template geometry until audit is CLEAN or findings are understood.

### Tune generation quality
- The AI's instructions live in `SYSTEM_PROMPT` in `app.py` and the
  per-subject `schema.json`. Adjust field char limits there if a model
  overwrites boxes.
- Output quality tracks the model. Validate any new backend on one subject/
  one unit before scaling.

### Known constraints (do not re-discover these the hard way)
- Fixed line-spacing in templates is handled by the fitter; don't hardcode
  font sizes in `fill.py` (a past bug — a hardcoded `Pt(16)` silently
  defeated the fitter). Let `set_lines`/`save_deck` size text.
- Auto image placement can't tell decorative template art from empty photo
  slots. The intended path is to NAME real photo slots in templates and
  place images only into those. See `image_assets.py` and `TEMPLATE_FLAWS.md`.
- Template-level design flaws (boxes off-slide, boxes too short, leftover
  placeholder text) are NOT fixable in code — they need edits to the
  `.pptx`. The current list is in `TEMPLATE_FLAWS.md`.

---

## 9. Troubleshooting quick table

| Symptom | Cause | Action |
|---|---|---|
| `ModuleNotFoundError: anthropic/boto3/openai` | backend SDK not installed | `pip install` the one for your `DECK_MODEL_BACKEND` |
| `Unknown DECK_MODEL_BACKEND` | typo in env var | use `bedrock`, `openai`, or `anthropic` |
| deck `generation_failed` in report | model call errored | check creds/endpoint; see the `error` field in `run_report.json` |
| deck `compose_failed`: "not valid JSON" | model output cut off | raise `DECK_MAX_TOKENS`, retry that file |
| `no template for subject` | subject not in `subjects/` | use a valid subject (§5) or add one (§8) |
| audit shows OVERFLOW/COLLISION | template geometry | see `TEMPLATE_FLAWS.md`; edit the `.pptx` |
| S3 paths fail | boto3 missing or creds | `pip install boto3`; check AWS creds/role |
```
