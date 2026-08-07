# run.md — tests/

The $0, offline, no-model regression harness. See `context.md` for what it
covers. All commands from the **repo root** with `.venv/bin/python` (py3.11).

## Run everything (the pre/post-change gate)

```bash
.venv/bin/python -m pytest tests/ -q      # 29 tests, ~7s, no network, no model spend
```

## Just the compose+audit suite (per subject)

```bash
.venv/bin/python -m pytest tests/test_engine.py -q            # all subjects with example content
.venv/bin/python -m pytest tests/test_engine.py -q -k physics # one subject
```
Parametrized over the **10** subjects that ship `examples/<s>/example_content.json`
(math + life_science pairs have none, so they're skipped; a guard test asserts
≥10 are exercised). The 5 CLEAN subjects (`ela`, `ela_with_unit_intro`,
`history`, `it`, `physics`) are pinned to **0** audit findings — that pin is the
regression tripwire.

## Just the template linter tests

```bash
.venv/bin/python -m pytest tests/test_lint_template.py -q
```
Reproduces the Flaw-B (OFF_CANVAS) / Flaw-C (SCAFFOLD_TEXT) items in
`../TEMPLATE_FLAWS.md`, plus the canvas-constant (20×11.25in) check.

## See what will run without running it

```bash
.venv/bin/python -m pytest tests/ -q --co
```

## Extending

- New subject with example content → auto-picked up by the parametrized test.
- Made a "minor findings" subject clean? Add it to the `CLEAN` set in
  `test_engine.py:122` to pin the improvement.
- Model-path changes can't be covered here ($0/offline by design) — prove those
  with `../scripts/_e2e_bedrock_smoke.py` (see `../scripts/run.md`).
