# examples/ — the ground-truth slide-JSON shape per subject

One folder per subject, each with:

- **`example_content.json`** — a real, schema-valid slide-JSON payload. This is
  exactly what the AI step is expected to emit for that subject, and exactly what
  `fill.py` consumes. Shape: `{"slides": [ { "slide_type": ..., <fields> }, ... ]}`.
- **`example_output.pptx`** — the composed result, so you can eyeball the target.

## Why this matters to an agent

- **Reference, not fixture-only.** When adding a subject or debugging a fill bug,
  read the closest existing `example_content.json` to see the precise field names
  and nesting the template expects — it's faster than reverse-engineering
  `fill.py`.
- **Zero-cost test corpus.** `../tests/test_engine.py` feeds each
  `example_content.json` straight through compose+audit, so these files double as
  the regression inputs. Keep them schema-valid.
- **Prompt calibration.** These are the few-shot target for the generation step;
  if model output drifts from this shape, the schema prose (in
  `../subjects/<s>/schema.json`) is where you tighten it.

Do NOT put secrets or real student data here — these files are committed.
