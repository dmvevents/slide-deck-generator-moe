# Math templates — build notes

Source: `updated__Form_1_Math_Book.pptx` (27 pages, tall "book page" format,
20" × 23.375"). Like the Life Science file, it mixed real content with design
alternatives, duplicates, and placeholders. Here is how each part was handled.

## What became auto-generation templates (in `subjects/`)

Both were built from the **Unit 1: Whole Numbers** content, de-duplicated, with
the per-page "Unit 1" label turned into a fillable slot so the shell works for any
unit.

- **`math`** — standard lesson, 8 pages: key concepts, vocabulary (9-term glossary),
  a two-part concept compare, a single-concept explainer, a number-types
  explanation+list, worked examples, practice questions (up to 5), and a history
  timeline. Use for every lesson EXCEPT the first in a unit.
- **`math_with_unit_intro`** — the same 8 pages with a **subject cover**, a
  **Learning Outcome** page, and a unit **Introduction** prepended (11 pages total).
  Use ONLY for the first lesson generated in a new unit, like the other
  `_with_unit_intro` variants.

The deck-wide autofit bug (boxes set to shrink-the-box-to-text, which silently clips
programmatically-inserted text) was fixed at the template level to shrink-the-text.

## What was dropped

- **Duplicate design variants** — the file had two cover designs, and several pages
  existed twice (Learning Outcome / Introduction / Vocabulary, with and without page
  footers). Kept one clean copy of each.
- **The two whole-book Tables of Contents** ("Option 1" and "Option 2") — these list
  the entire Form 1 curriculum (Fractions, Geometry, Algebra, Statistics across pages
  300–899), not a single unit's sections, so they can't be generated from one lesson
  document. Left out of the intro variant deliberately (unlike Life Science, whose TOC
  was unit-scoped).
- **The placeholder problem pages** (the repeated "water tank" text and the
  "Placeholder question goes here" duplicates that weren't the real Practice slide).

## Candidate for later (not included yet)

- The **4-step problem-solving method** pages ("Problem 1 (Foundational)" —
  Understand / Plan / Solve / Look Back). This is pedagogically valuable, but in the
  mockup the four step bodies were duplicated/ambiguous across two near-identical
  pages, so it couldn't be mapped reliably without a visual pass. Easy to add as a
  `worked_problem` slide type once the intended layout is confirmed.

## Note on visual QA

These templates were verified by schema/structure validation and by a per-slide text
dump confirming every field lands in the correct box, but the live image renderer was
unavailable during the build, so a quick visual pass in PowerPoint on the first
generated deck is worth doing. Because the templates reuse the source file's own
pages unchanged (only text is swapped and autofit made safe), the visual design is
exactly the mockup you already reviewed.
