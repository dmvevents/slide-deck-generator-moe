# Setup & Usage

How to actually install and run this application.

## One-time setup

```bash
pip install -r requirements.txt
```

If using a different AI provider than Anthropic, swap the `anthropic`
package for that provider's SDK, and update the API call in `app.py`'s
`run_pipeline()` function (this is the only place a provider-specific
call is made — see `docs/architecture.md` Stage 2).

## API key

Copy `api_key.txt.example` to `api_key.txt` and put your real key in it
(nothing else in the file — just the key, one line). `api_key.txt` is
git-ignored on purpose; never commit a real key into this repo or any
fork of it.

`app.py` reads this file once, at startup. If you edit the key while the
server is already running, restart it — the file is not re-read live.

## Running it

```bash
python app.py
```

or, on Windows, double-click `start_dashboard.bat` (does the same thing,
no terminal required — this is what non-technical content team members
should use).

Then open **http://localhost:5000** in a browser.

To let other people on the same network reach it (not just the machine
running the server): find that machine's local IP (`ipconfig` on
Windows, look for "IPv4 Address"), and share `http://THAT-IP:5000`
instead of `localhost`.

## Using the dashboard

1. Pick a subject from the dropdown. Each has a description that appears
   below it explaining when to use it — read this, especially for the
   `_with_unit_intro` variants (ELA, Math, Life Science each have one —
   use it ONLY for the first lesson generated in a new unit, or every
   deck in that unit will repeat the unit-intro slides).
2. Type the unit number.
3. Drag in the lesson file(s) (docx/pdf/txt). Multiple files queue up.
4. Click **Generate Slide Decks**.
5. Watch the status: converting → submitting → processing → composing →
   done. A download link appears for each finished deck.

If a subject shows "(content only, no template yet)" in the dropdown,
generation will still produce the structured JSON content, but there's
no `.pptx` template built for it yet — check `subjects/` to see which
subjects have a real `template.pptx` vs. which don't.

## Running the pipeline without the web UI

Useful for scripting, debugging a specific deck, or bulk-processing many
files without opening a browser. The `scripts/` folder mirrors what
`app.py` does internally, as separate CLI steps:

```bash
# 1. Turn raw docs into structured content JSON (no AI)
python scripts/0_prepare_content.py --raw-dir raw_content/ \
    --schema-template subjects/ela/schema.json --subject ELA --unit 2 --out-dir content/

# 2. Build + submit a batch generation request
python scripts/1_build_batch.py --content-dir content/ --subject ELA --unit 2 --out batches/batch.jsonl
python scripts/2_submit_batch.py --batch-file batches/batch.jsonl
python scripts/3_check_and_fetch.py --wait

# 3. (Optional but recommended) validate/fix content against real box capacity
python validate_and_fix.py --content results/some_deck.json \
    --template subjects/ela/template.pptx --map subjects/ela/field_capacity_map.json \
    --out results/some_deck_fixed.json

# 4. Compose the final .pptx
python scripts/4_fill_template.py --content results/some_deck_fixed.json \
    --template subjects/ela/template.pptx --out output/deck.pptx
```

## Auditing a template before production use

```bash
# Check (and optionally fix) the autofit clipping bug
python check_autofit.py subjects/geography/template.pptx
python check_autofit.py subjects/geography/template.pptx --fix   # writes the fix in place
```

Run this against every subject before high-volume use — see
`docs/known_issues.md` for which subjects have and haven't been audited.

## Common setup problems

- **`pip: command not found`** — use `python -m pip install ...` instead.
- **`python3` not recognized (Windows)** — use `python` instead of
  `python3` for every command in this repo; Windows only registers the
  bare `python` command by default.
- **API key errors after editing `api_key.txt`** — restart the server,
  it only reads the file at startup.
- **File path errors right after downloading files individually** —
  make sure every file actually landed in the same folder as `app.py`,
  not your browser's default Downloads folder. This was the single most
  common setup issue during development.
