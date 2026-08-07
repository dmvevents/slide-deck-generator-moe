# run.md — examples/integrated_science/

All commands from the **repo root** with `.venv/bin/python`.

## Validate the example is schema-shaped ($0)

```bash
.venv/bin/python -c "import json; d=json.load(open('examples/integrated_science/example_content.json')); print('slides:', len(d['slides']), '| type0:', d['slides'][0]['slide_type'])"
```

## Recompose it to a fresh .pptx and audit (offline)

```bash
.venv/bin/python - <<'PY'
import json, sys; sys.path.insert(0, ".")
import app
c = json.load(open("examples/integrated_science/example_content.json"))
p = app.compose_deck("integrated_science-ex", "integrated_science", "U1", json.dumps(c))
print("audit findings:", len(app.audit_deck_file(p)), "->", p)
PY
```

## Diff against the shipped render

```bash
open examples/integrated_science/example_output.pptx   # macOS; compare with the /output/ result above
```
