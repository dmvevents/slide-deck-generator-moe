# run.md — examples/ela_with_unit_intro/

All commands from the **repo root** with `.venv/bin/python`.

## Validate the example is schema-shaped ($0)

```bash
.venv/bin/python -c "import json; d=json.load(open('examples/ela_with_unit_intro/example_content.json')); print('slides:', len(d['slides']), '| type0:', d['slides'][0]['slide_type'])"
```

## Recompose it to a fresh .pptx and audit (offline)

```bash
.venv/bin/python - <<'PY'
import json, sys; sys.path.insert(0, ".")
import app
c = json.load(open("examples/ela_with_unit_intro/example_content.json"))
p = app.compose_deck("ela_with_unit_intro-ex", "ela_with_unit_intro", "U1", json.dumps(c))
print("audit findings:", len(app.audit_deck_file(p)), "->", p)
PY
```

## Diff against the shipped render

```bash
open examples/ela_with_unit_intro/example_output.pptx   # macOS; compare with the /output/ result above
```
