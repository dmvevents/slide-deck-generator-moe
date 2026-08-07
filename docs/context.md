# docs/ — the narrative source of truth

Deep prose the agent-navigable index (`../CLAUDE.md` + per-dir `context.md`)
points at. Read the one file relevant to your task, not the whole folder.

| File | What it covers |
|------|----------------|
| `architecture.md` | the pipeline stages and where each lives |
| `generation_rules.md` | the content rules the model must follow (the SYSTEM_PROMPT contract) |
| `template_authoring_guide.md` | how to design a `template.pptx` with fill-targetable named boxes (step 3 of adding a subject) |
| `images.md` | image integration via the sim-asset-repo / photo-slot naming convention |
| `known_issues.md` | per-subject caveats and known quirks (the longest doc — 17KB) |
| `setup_and_usage.md` | install + run walkthrough (companion to `../AGENT_RUNBOOK.md`) |
| `MATH_NOTES.md` | why `math` / `math_with_unit_intro` are parked (decorative-grid template broke the healer) |
| `LIFE_SCIENCE_NOTES.md` | build notes for the life_science pair (awaiting sample content) |
| `proposed_dashboard_ui_NOT_YET_WIRED_IN.html` | a UI mockup — **not wired in**, reference only (the name says so) |

## Gotchas

- These docs describe intent; when intent and code disagree, the code
  (`app.py`, `providers.py`, `subjects/<s>/`) wins. Notably `../CLAUDE.md`
  §"Subject reality" and `../subjects/context.md` differ from
  `../TEMPLATE_FLAWS.md` on which of geography/physics is "clean" — the linter
  + composed-example audit are the tiebreaker (see `../subjects/*/context.md`).
- `proposed_dashboard_ui_NOT_YET_WIRED_IN.html` is a mockup only; do not treat
  it as the running UI (`app.py` is).
