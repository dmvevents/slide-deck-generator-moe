# Life Science templates — build notes

Source: `Finalized_Copy_of_Life_Science_Book_Mockup_1_1.pptx` (60 slides). That
file was three different things mixed together; here is how each part was handled.

## What became auto-generation templates (in `subjects/`)

Both were built from the polished **"Growth"** lesson (slides 1–13 of the source),
which was the clean, complete lesson. Topic-specific words in headers (e.g. the
word "GROWTH" in "WHAT IS GROWTH") were turned into fillable slots so the same
shell works for any Life Science topic.

- **`life_science`** — standard lesson, 11 slides: objectives, connect & recall,
  concept, key points, comparison table, worked example, investigation, results &
  analysis, summary checklist, quiz, thank you. Use for every lesson EXCEPT the
  first in a unit.
- **`life_science_with_unit_intro`** — the same 11 lesson slides with a **unit
  cover** and a **Table of Contents** prepended (13 slides total). Use ONLY for the
  first lesson generated in a new unit, exactly like `ela_with_unit_intro`. The TOC
  is best-effort: it lists the sections the model can infer and cleanly removes any
  rows it can't fill (no page numbers, since those can't be known from one lesson).

The deck-wide autofit bug (every text box was set to shrink-the-box-to-text, which
silently clips programmatically-inserted text) was fixed at the template level to
shrink-the-text-to-fit, so generated content fails safe instead of clipping.

## What was dropped

- **Design Style Guide slides** (source slides 14 and 36) — colour codes and font
  sizes for a human designer, never lesson content. Same call as the IT build.
- The **second "MRS GREN" lesson draft** (source slides 18–35) — it is the same
  lesson grammar as Growth but a messier working draft (several leftover Growth
  slides pasted in, an orphaned intro at the end). Its distinct content types
  (vocabulary, matching, fill-in-the-blank, reflection) are good candidates to fold
  into the template later if wanted; nothing about it needed a separate template.

## What was preserved separately (NOT wired into the pipeline)

- **`life_science_layout_library.pptx`** (24 slides) — the source file's generic,
  empty layout gallery (process, two-column, card grids, compare & contrast, vocab
  variants, simulation worksheets, KWL, do's & don'ts, pyramid, image gallery, …).
  This is a **manual design toolkit**: open it, copy a layout you like, fill it in by
  hand. It is deliberately not a generation template — filling it automatically would
  need a different "pick-a-layout-per-concept" pipeline than the fixed-sequence fill
  every other subject uses.
