# Template Authoring Guide

How to turn a raw sample `.pptx` (from the design team) into a
generation-ready template + schema + fill script. This is the actual
method used to build all 11 templates in this repo, written up so it can
be repeated for new subjects without rediscovering the same mistakes.

## Step 0: Inspect before assuming anything

Never assume a sample deck is "one clean lesson." Every real sample so
far had at least one surprise:

- The first ELA sample turned out to be 3 repeats of the same 24-slide
  section (different lesson, same shape) — the "real" template was 1/3
  the size it first appeared.
- One ELA sample had leftover content from an entirely different unit's
  topic baked into un-mapped text boxes and a locked vector graphic —
  not caught until a human reviewer spotted it, because the deck
  rendered without errors.
- The Geography sample mixed two unrelated topics into one lesson flow
  (confirmed intentional after asking — but don't assume).
- The Life Science and Math samples each mixed real finished lesson
  content with duplicate design variants, an unfilled generic layout
  library (literal "Add your content here" / "Lorem ipsum" placeholder
  text), and whole-book tables of contents that don't scope to a single
  lesson.

**Always do a full-text dump of every slide before writing any code:**

```python
from pptx import Presentation
p = Presentation('sample.pptx')
for i, slide in enumerate(p.slides, 1):
    texts = [sh.text_frame.text.strip()[:55] for sh in slide.shapes
             if sh.has_text_frame and sh.text_frame.text.strip()]
    print(f'{i}: {" || ".join(texts)}')
```

Read every slide's text before deciding what the template even is. If
anything looks like: two unrelated topics, literal placeholder text
("Lorem ipsum", "Add your content here", "SLIDE TITLE HERE"), a color
palette / RGB code list, or content that doesn't match the filename —
**stop and ask**, don't guess. Guessing wrong costs far more time than
asking costs in delay.

## Step 1: Remove the cover slide

Standing rule across every subject: the cover/title slide is design
team's responsibility, not the generator's. Remove it from the template
entirely. Same for any pure design-reference slides (color palette
guides, font specimens) if the source file includes them — these aren't
lesson content and should never reach a student-facing deck.

```python
import re
with open('unpacked/ppt/presentation.xml') as f:
    xml = f.read()
entries = re.findall(r'<p:sldId[^/]*/>', xml)
keep = entries[1:]  # drop the first entry
# ...replace the <p:sldIdLst> block with the trimmed list, then run
# the cleanup script to remove now-orphaned slide parts.
```

Use `clean.py` (from the pptx skill) afterward to strip orphaned
slide/media parts left behind by the removal.

## Step 2: Catalog every distinct slide type

Full shape-level inspection, recursing into grouped shapes (many
templates nest text boxes inside icon+label groups — a naive top-level
scan misses these):

```python
from pptx.enum.shapes import MSO_SHAPE_TYPE
def describe(shape, indent=1):
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        for sub in shape.shapes:
            describe(sub, indent+1)
        return
    if shape.has_text_frame and shape.text_frame.text.strip():
        print(f'{"  "*indent}{shape.name}: "{shape.text_frame.text[:70]}"')
```

For each slide, note: what content type is this (objectives? vocab?
comprehension questions?), which named boxes hold which field, and
whether any box holds multiple paragraphs that need position-aware
handling (see Step 3).

## Step 3: Watch for reading-order traps

**Multi-column layouts do not list shapes in visual reading order in the
underlying XML.** The Spanish vocab tables are the clearest example:
Spanish terms and their English translations were *not* adjacent in
shape order — trusting XML order would have paired several terms with
the wrong translation. The fix: pull actual `(shape.left, shape.top)`
coordinates and pair boxes by matching vertical position across columns,
not by XML sequence.

```python
for shape in slide.shapes:
    if shape.has_text_frame and shape.text_frame.text.strip():
        print(f'{shape.name}: left={shape.left}, top={shape.top} "{shape.text_frame.text[:30]}"')
```

If a template has any 2-column (or grid) content, always verify pairing
by position before writing the fill mapping — don't assume adjacency.

## Step 4: Build the schema

One JSON file per subject (`schemas/{subject}/schema.json`), listing
every slide type as a `{slide_type, fields}` block, with a short
description and character limit per field. Repeating types (e.g. 3
mini-practice slides, 2 Q&A slides) get a `repeat_for` note.

Keep field granularity matched to what the *template* actually supports
— don't invent finer-grained fields than there are boxes to hold them
(this happened once: a dialogue slide's per-speech-bubble structure was
simplified to one combined text block, because position-pairing multiple
speaker turns reliably wasn't worth the mis-pairing risk it introduced).

## Step 5: Write the fill script

Every `fill.py` follows the same shape:

```python
def fill_deck_from_content(content: dict, template_path: str, out_path: str):
    by_type = {}
    for block in content["slides"]:
        by_type.setdefault(block["slide_type"], []).append(block["fields"])

    prs = Presentation(template_path)
    slides = list(prs.slides)

    if "objectives" in by_type:
        d = by_type["objectives"][0]
        s = slides[0]
        set_lines(get_shape(s, "TextBox 3").text_frame, [d["goal_statement"]])
        # ...
    prs.save(out_path)
```

Use `set_lines()` (in `fill_scripts/shared/fill_logic.py`), never
`text_frame.text = "..."` directly — the naive assignment wipes the
box's existing font/color/bullet formatting. `set_lines()` clones the
existing paragraph's formatting for each new line, so the template's
visual design survives.

## Step 6: CRITICAL — verify slide file identity ≠ display position

This bug cost real rebuild time and is worth over-documenting: **a
slide's filename (`slide7.xml`) does not reliably match its display
position** once a template has had slides duplicated or inserted via any
automated process. PowerPoint tracks true display order in
`presentation.xml`'s `<p:sldIdLst>`, resolved through relationship IDs —
not through filename numbering.

This means: if you're writing a script that duplicates an *existing*
slide's layout (e.g. "clone the simple title+body layout 3 times for
fallback slide types"), **never assume `slide3.xml` is display position
3**. Always verify by checking actual rendered content at each position
first:

```python
from pptx import Presentation
p = Presentation('file.pptx')
for i, slide in enumerate(p.slides, 1):  # this IS true display order
    texts = [sh.text_frame.text[:35] for sh in slide.shapes
             if sh.has_text_frame and sh.text_frame.text.strip()]
    print(f'Position {i}: {texts}')
```

python-pptx's `prs.slides` iterator (used in every `fill.py`) always
respects true display order, so **fill scripts are safe regardless of
underlying filename chaos** — this bug only bites custom slide-duplication
scripts, not the fill scripts themselves. Still, always verify content
at each position immediately after any slide-duplication operation,
before building anything on top of it.

## Step 7: Test before shipping

1. Build mock content JSON from the sample's own real text (a
   self-consistency test — proves the fill mechanics work without
   spending API calls).
2. Run the fill script, save output.
3. Validate structurally (`office/validate.py` from the pptx skill).
4. Generate thumbnails and visually review every slide.
5. For anything with position-sensitive pairing (vocab tables, guided
   practice blocks), verify programmatically that each pair actually
   matches — don't trust "the file opened without errors" as proof of
   correctness.

## Known template-wide defect to check for on every new subject

**Autofit mode.** Check every text box's `text_frame.auto_size` setting.
If it's `SHAPE_TO_FIT_TEXT`, that's a landmine: this mode only
recalculates box size inside PowerPoint's live editor — it does **not**
resize when text is inserted programmatically (via python-pptx or any
other automated tool). Any generated content longer than whatever text
was in the box when it was last hand-edited will **silently clip** with
no error, no warning. This was found deck-wide (39/39 boxes) in the IT
Flipbook template and independently in Life Science and Math.

**Fix, apply to every new template before shipping it:**

```python
from pptx.enum.text import MSO_AUTO_SIZE
for slide in prs.slides:
    for shape in slide.shapes:
        if shape.has_text_frame and shape.text_frame.text.strip():
            shape.text_frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
            shape.text_frame.word_wrap = True
```

This makes the font shrink instead of clipping — a visible, correctable
failure mode instead of an invisible one.
