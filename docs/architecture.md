# Architecture

This is a working web application that turns a raw lesson document
(docx/pdf/txt) into a finished, styled `.pptx` slide deck. A content
team member drags a file into a browser tab; a finished deck comes out.

Under the hood it's five stages. **Only one is tied to a specific AI
model** — everything else is plain Python and transfers to any
infrastructure or model provider unchanged.

```
[1] Extract      [2] Generate         [3] Validate & Fix      [4] Compose        [5] Serve
    raw text  -->     content     -->     content vs      -->     into      -->  via web
    (no AI)           (THE ONLY           real box            template          dashboard
                       AI STEP)            capacity            (no AI)          (Flask, app.py)
                                            (no AI, but
                                            calls the LLM
                                            to shorten text
                                            that's too long)
```

## Stage 1 — Content extraction (model-agnostic)

Raw lesson document → plain text. `python-docx` for .docx, `pdfplumber`
for .pdf, plain read for .txt. See `scripts/0_prepare_content.py`.

## Stage 2 — Content generation (the only model-specific stage)

A single chat-completion call: system prompt (rules — see
`generation_rules.md`) + `schema.json` (exact fields required, per
subject) + the raw extracted text → one JSON object matching the schema.

This is implemented directly in `app.py`'s `run_pipeline()` function.
Swapping AI providers means changing this one function's API call —
everything downstream is unaffected.

## Stage 3 — Validate & Fix (the answer to the character-limit problem)

LLMs are unreliable at self-policing length limits — testing found
20-40% overruns even when told a limit is a hard requirement (see
`generation_rules.md`). Rather than trust the model's judgment, this
stage measures **actual geometric capacity** of each template box
(`box_capacity.py` — computes how much text really fits before either
shrinking below a readable font size or overflowing) and only asks the
model to do what it's reliably good at: **rewriting a specific string to
a target length**, not judging its own length.

- `box_capacity.py` — the calculator. Walks a template and computes real
  capacity per box from its actual dimensions and font size.
- `validate_and_fix.py` — the fix loop. Compares generated content
  against the capacity numbers (via a `field_capacity_map.json` — a
  lookup from schema field name to the exact slide/box it fills) and
  asks the model to shorten anything that doesn't fit.
- **Current coverage: ELA only.** `field_capacity_map.json` exists for
  `subjects/ela/` but hasn't been built for the other 10 subjects yet —
  see `known_issues.md`. This is the highest-value next piece of work
  for improving output reliability across the board.

## Stage 4 — Compose (model-agnostic)

`fill.py` (one per subject, in `subjects/{subject}/`) takes the
(validated) JSON and the blank `.pptx` template and writes each field
into the correct box. Deterministic, no AI involved. Shared helpers live
in `fill_logic.py`:

- `get_shape(slide, box_name)` — finds a text box by name, recursing
  into grouped shapes (many templates nest text inside icon+label
  groups).
- `set_lines(text_frame, list_of_strings)` — replaces a box's content
  while reusing the *existing* paragraph's formatting, so the template's
  visual design survives. Never use python-pptx's naive
  `text_frame.text = "..."` — it wipes formatting.

## Stage 5 — The web dashboard

`app.py` is a Flask app (`python app.py`, then open `localhost:5000`).
Content team members drag a file in, pick a subject + unit, hit
Generate. Behind the scenes it runs Stages 1-4 as a background thread
and shows live status, ending with a download link for the finished
`.pptx`.

`start_dashboard.bat` is a Windows double-click launcher so non-technical
users never need to open a terminal.

**A proposed UI refresh** exists at
`docs/proposed_dashboard_ui_NOT_YET_WIRED_IN.html` — a static HTML/CSS
mockup, not yet connected to `app.py`'s actual rendering logic. Treat it
as a design reference for a future iteration, not a working feature.

## Bulk/production mode

For high-volume generation, Stage 2 should run through a **batch API**
rather than one-at-a-time calls. The reference pipeline scripts
(`scripts/1_build_batch.py` through `3_check_and_fetch.py`) show this
pattern against Anthropic's Batch API (50% cost discount, async,
submit-many-get-many). Any provider with an equivalent bulk endpoint
substitutes directly.
