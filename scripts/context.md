# scripts/ — batch workflows + smoke tests

Two ways to generate at volume, plus a backend smoke test.

## A. Anthropic Message Batches (50% discount, 24h SLA) — the 4-step flow

Use this when the backend is `anthropic` and you want the discounted async batch.
Each step is a separate script so a long batch survives a disconnect.

1. `0_prepare_content.py` — normalize raw source into one content JSON per deck.
2. `1_build_batch.py --content-dir content/ --subject <S> --unit <N> --out batches/<name>.jsonl`
   — wrap every content JSON into one `.jsonl` batch submission.
3. `2_submit_batch.py` — submit the `.jsonl` to the Anthropic Batches API.
4. `3_check_and_fetch.py` — poll, then fetch results when the batch ends.
5. `4_fill_template.py` — compose fetched slide-JSON into `.pptx` via the fill modules.

Note: content team output must already be **one JSON file per section** (see the
example content shape in `../examples/`). Structuring messy prose into that shape
is a separate upstream pass.

## B. Headless single-shot batch — `../run_batch.py`

Backend-agnostic (works with bedrock/openai too, which have no native batch and
run bounded-parallel Converse/Chat calls). Local folder or S3:

```bash
python run_batch.py --input <folder|s3://prefix> --subject <S> --unit <N> \
                    --output <folder|s3://prefix> [--manifest m.json] \
                    [--image-manifest-url URL]
```
Writes a `run_report.json` alongside the decks.

## C. `_e2e_bedrock_smoke.py <subject>` — backend proof (added in the fork)

One-shot: bundled example content → live backend (`get_provider`) → `compose_deck`
→ audit → `.pptx`, printing a `VERDICT: PASS/FAIL` line. Deterministic input, so
the only variable is the model call. Validated on Bedrock `us-east-2`:

```bash
AWS_REGION=us-east-2 DECK_MODEL_BACKEND=bedrock \
DECK_MODEL=us.anthropic.claude-sonnet-4-5-20250929-v1:0 \
.venv/bin/python scripts/_e2e_bedrock_smoke.py physics
```

Cost: one small generation. Use it to sanity-check credentials/model access
before launching a large `run_batch.py` run.
