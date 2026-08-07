# run.md — docs/

`docs/` is prose, not runnable code — there is nothing to execute here. This
file just tells you how to *use* the docs and how to verify the two claims most
likely to drift.

## Read the right doc for your task

```bash
ls docs/                      # see context.md for the one-line map of each
open docs/proposed_dashboard_ui_NOT_YET_WIRED_IN.html   # mockup only — NOT the running UI
```

## Verify a doc claim against the code ($0)

The docs describe intent; verify against reality before trusting a status claim.

```bash
# Which subjects the linter actually reports clean (source of truth for TEMPLATE_FLAWS.md):
.venv/bin/python lint_template.py subjects/*/template.pptx

# Which subjects tests/ actually exercises + pins clean:
.venv/bin/python -m pytest tests/ -q
```

## Re-run the parked/awaiting checks the notes describe

```bash
# MATH_NOTES.md: confirm the math templates still trip the linter en masse
.venv/bin/python lint_template.py subjects/math/template.pptx subjects/math_with_unit_intro/template.pptx

# LIFE_SCIENCE_NOTES.md: confirm no example content exists yet
ls examples/ | grep life_science || echo "no life_science example dirs — awaiting content (expected)"
```
