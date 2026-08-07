# examples/ela_with_unit_intro/ — ela_with_unit_intro reference slide-JSON

Ships both files:

- **`example_content.json`** — a real, schema-valid slide-JSON payload; shape `{"slides": [{"slide_type": …, "fields": {…}}, …]}`. This is POST-generation slide JSON (what the AI emits and `fill.py` consumes), **not** raw lesson prose.
- **`example_output.pptx`** — the composed result; open it to eyeball the target.

`tests/test_engine.py` feeds `example_content.json` through compose+audit, so keep it schema-valid.

See `../context.md` for the shared purpose of `examples/`, and `../../subjects/ela_with_unit_intro/context.md` for this subject's schema.
