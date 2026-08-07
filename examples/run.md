# run.md — examples/

Ground-truth slide-JSON per subject (`example_content.json` = POST-generation
slide JSON, not raw prose) + the composed `example_output.pptx`. See
`context.md` for why these matter. Per-subject runbooks: `examples/<s>/run.md`.
All commands from the **repo root**, `.venv/bin/python` (py3.11).

## Which subjects actually have example content (verified)

```bash
for d in examples/*/; do
  s=$(basename "$d")
  [ -f "$d/example_content.json" ] && echo "$s: content+output" || echo "$s: OUTPUT ONLY (skipped by tests/)"
done
```
Verified: 10 subjects ship `example_content.json`. `math` and
`math_with_unit_intro` ship **only** `example_output.pptx` (no content JSON).
There are **no** `life_science` example dirs at all (awaiting content).

## Validate every example is schema-shaped ($0)

```bash
for f in examples/*/example_content.json; do
  .venv/bin/python -c "import json,sys; d=json.load(open('$f')); assert 'slides' in d and d['slides'][0]['slide_type']; print('$f OK', len(d['slides']), 'slides')"
done
```

## Recompose all examples through the engine (this is what tests/ does)

```bash
.venv/bin/python -m pytest tests/test_engine.py -q
```

Do NOT put secrets or real student data here — these files are committed.
