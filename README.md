# Slide Deck Generator

A working web application that turns a raw lesson document (docx/pdf/txt)
into a finished, styled `.pptx` slide deck. Drag a file in, get a deck
out. Built and validated using Claude, but designed so the AI-generation
step can be swapped for any other capable model — everything else in the
pipeline is plain Python with no model-specific dependency.

## Running this on your own infrastructure? Start with the handoff files

If you're picking this up to run on external infrastructure (AWS/GPU) or
handing it to an autonomous agent:

- **`AGENT_RUNBOOK.md`** — exact commands to install, configure a model
  backend (Bedrock / self-hosted GPU / Anthropic), run, verify, and extend.
  Written so a human or an agent can act on it top to bottom.
- **`project_state.json`** (a.k.a. **`claude.json`**, identical copy) —
  machine-readable snapshot of the whole project: architecture, file map,
  per-subject status, enforced guarantees, known constraints, and open
  work. Feed this to an agent as its starting context. Contains no secrets.
- **`DEPLOY.md`** — deployment specifics and the Docker path.
- **`TEMPLATE_FLAWS.md`** — template-level issues that need design edits
  (not code-fixable).

The one thing to know: this engine has exactly **one** dependency on an AI
model (one generation call per lesson, in `providers.py`). Everything else
runs on CPU. Point that one call at your model endpoint and it scales.

## Start here (general)

1. **`docs/setup_and_usage.md`** — install it, run it, use the dashboard.
   Start here if you just want it running.
2. **`docs/architecture.md`** — the 5-stage pipeline, and exactly which
   one stage is tied to a specific AI model.
3. **`docs/generation_rules.md`** — the exact rules the AI-generation
   step must follow, plus the known failure modes and how they're
   handled (or not yet handled).
4. **`docs/template_authoring_guide.md`** — how each template was built
   from a raw design sample, written up so an 12th subject can be added
   without repeating the same mistakes.
5. **`docs/known_issues.md`** — per-subject caveats, gaps, and judgment
   calls, stated plainly.

## What's actually in this repo

```
app.py                    -- the Flask web app (run this)
fill_logic.py              -- shared helpers used by every subject's fill.py
box_capacity.py            -- computes real per-box text capacity from template geometry
validate_and_fix.py        -- fixes over-length generated content before it clips (ELA only so far)
check_autofit.py           -- audits/fixes a known template defect (see known_issues.md)
view_results.py            -- pretty-prints a batch results file for manual review
start_dashboard.bat        -- Windows double-click launcher, no terminal needed
requirements.txt

subjects/{subject}/
    template.pptx           -- the actual design asset (blank, ready to fill)
    schema.json              -- exact fields the AI must generate for this subject
    fill.py                  -- pure Python: JSON -> filled .pptx (no AI)
    field_capacity_map.json  -- (ELA only) maps schema fields to real box capacity

scripts/                   -- CLI equivalent of what app.py does, as separate steps
examples/{subject}/        -- sample content JSON + matching output .pptx, where available
docs/                       -- everything above, plus per-subject build notes
```

## Subjects included

| Subject | Status | Variants |
|---|---|---|
| ELA | Complete, tested, has capacity-checked content validation | `ela`, `ela_with_unit_intro` |
| Social Studies | Complete, tested | `social_studies` |
| History | Complete, tested | `history` |
| Geography | Complete, tested | `geography` |
| Spanish | Complete, tested | `spanish` |
| IT | Complete, tested | `it` |
| Life Science | Complete, not independently re-tested at handoff | `life_science`, `life_science_with_unit_intro` |
| Math | Complete, visual QA incomplete (structural validation only) | `math`, `math_with_unit_intro` |
| Chemistry | Complete, tested. Whole-unit template (3 sub-sections bundled per deck) | `chemistry` |
| Physics | Complete, tested. Whole-unit template (multiple concepts bundled per deck) | `physics` |
| Integrated Science | Complete, tested. Whole-unit template (MRS GREN sample) | `integrated_science` |

See `docs/known_issues.md` for the exact caveat on each.

## What this repo does NOT include

- A working AI integration for any provider other than Claude — the
  generation call in `app.py` needs to be re-pointed at your model of
  choice using the contract in `docs/generation_rules.md`.
- Image/asset generation or insertion — content generation is text-only.
- A finished redesigned UI — `docs/proposed_dashboard_ui_NOT_YET_WIRED_IN.html`
  is a design mockup, not a working feature.
- `field_capacity_map.json` for 10 of the 11 subjects — only ELA has one
  so far; extending this is mechanical (run `box_capacity.py`'s audit
  against each template) but not yet done.

## A note on judgment calls

Several decisions in this repo were made under genuine ambiguity in the
source design files — see `docs/known_issues.md` for the full,
per-subject list of what was decided and why. These are flagged, not
silently resolved. Worth a real conversation with the content/design
team before treating any of them as final.
