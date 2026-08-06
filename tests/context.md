# tests/ — deterministic ($0, no-AI, no-network) regression harness

Added under adopt-and-operate; the engine shipped with **zero** automated tests
(QA was manual audit runs). This harness locks down the CPU-only half of the
pipeline — the half that must never regress regardless of model backend.

## Run

```bash
.venv/bin/python -m pytest tests/ -q      # ~7s, no network, no model spend
```

## What `test_engine.py` covers

- **`strip_code_fences`** — model output cleanup (models fence JSON in ```` ```json ````),
  including the exact Bedrock-style output seen in the E2E smoke.
- **`get_provider` factory** — rejects unknown backends; registry covers
  `{anthropic, bedrock, openai}`.
- **Batch failure isolation** — one job raising becomes an `!ok` GenResult
  instead of sinking the whole batch (the `Provider.generate_batch` contract).
- **Compose + audit, every subject with example content** — parametrized over
  the **10 subjects** that ship a bundled `examples/<s>/example_content.json`
  (the `math` and `life_science` pairs have none yet, so they're skipped; a guard
  test asserts at least 10 are exercised): fills the template and asserts a real
  `.pptx` is produced. Documented-clean subjects (`ela`,
  `ela_with_unit_intro`, `history`, `it`, `physics`) are **pinned to 0 audit
  findings** — this is the regression tripwire.

## Extending

- New subject → its example content is auto-picked up by the parametrized test.
- If you make a "minor findings" subject clean, add it to the `CLEAN` set in
  `test_engine.py` to pin the improvement.
- Model-path changes can't be covered here ($0/offline by design) — prove those
  with `../scripts/_e2e_bedrock_smoke.py`.
