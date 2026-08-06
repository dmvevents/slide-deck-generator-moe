# Known Issues & Caveats, Per Subject

Read this before treating any template as "done." Every item here is a
real, verified finding from building these templates — not speculative.

## All subjects

- **The choked/overlapping/tiny text bug -- SECOND root-cause pass
  (July 2026). The earlier fontScale fix was wrong and is now retired.**
  Verified findings: (1) LibreOffice and several other render/export
  paths IGNORE `normAutofit fontScale` entirely, so text rendered
  full-size and overflowed regardless of the value written; (2) desktop
  PowerPoint honors it, but the character-count estimates were wrong in
  both directions -- under-shrinking large boxes (still overflowed) and
  over-shrinking short bodies to 36-45% (microscopic text); (3) several
  ELA template body boxes were only 0.80in tall atop ~7in of empty
  canvas, so ANY honest fit-to-box logic produced dust.
  **Current fix:** `fit_text.py` + rewired `set_lines()` in
  `fill_logic.py`. Text is measured with the template's own embedded
  fonts (EOT->TTF extraction), word-wrap is simulated, and the largest
  fitting scale is written as EXPLICIT font sizes on every run, with all
  autofit stripped. Explicit run sizes are honored by every viewer --
  no live recalculation anywhere. The undersized ELA template boxes were
  also enlarged to their real content area (backup:
  `subjects/ela/template.pptx.bak`). `apply_fontscale.py` is retired --
  kept only as a historical record, no longer imported.
  Verified on the full ELA example deck: 45 boxes, 0 fit failures,
  minimum applied size 16pt, all 25 slides visually inspected clean.
  NOTE: other subjects now flow through the same fitter automatically,
  but their templates may have their own undersized boxes -- audit each
  subject's geometry the same way before production.
- **Autofit bug** (the underlying mode-flag issue, distinct from the
  fontScale gap above): found and fixed template-wide in IT, Life
  Science, Math, Chemistry, Physics, and Integrated Science at template-build
  time. ELA, Social Studies, History, Geography, and Spanish now get the
  correct behavior automatically via the `set_lines()` fix above,
  regardless of what the template's stored mode was.
- **Character-limit overruns**: `box_capacity.py` + `validate_and_fix.py`
  (ELA only, not yet extended to other subjects) remain useful as a
  first line of defense — catching egregiously long content before
  generation even reaches the compose step. The fontScale fix above is
  the safety net for whatever gets through anyway; the two are
  complementary, not redundant.
- **Cover slides removed** from every template, per standing rule —
  design team owns the cover, generator never touches it.

## ELA (`ela`, `ela_with_unit_intro`)
- Two variants exist: use `ela` for every section except the first in a
  new unit; use `ela_with_unit_intro` (adds Table of Contents, Big
  Idea/Essential Question, Welcome, Unit Objectives) only for the first
  section, or every deck in a unit will repeat those 4 slides.
- The **Portfolio Project** section spans 4 slides in the template, but
  the schema only maps 3 of them (title/purpose, steps, example). The
  4th (common mistakes + submission checklist) has no schema field yet —
  it will show the original template's placeholder text on every
  generated deck until fields are added.
- Answer Key section (6 slides, one per comprehension question) assumes
  the model's `answer_key_entry` blocks are generated in the same order
  as the `comprehension_qa` questions. Not independently re-verified
  against a live model call — only tested with hand-built mock content
  mirroring the expected order.

## Social Studies (`social_studies`)
- The `discussion_callouts` slide type treats its section labels
  ("Beyond the Classroom", "Evidence Corner", etc.) as **static**, not
  per-lesson content — only body text underneath is generated. This was
  a judgment call under genuine ambiguity in the source file; confirm
  with content team whether those labels should ever vary.

## History (`history`)
- The `qa_pair` slide type appears twice per deck with **unrelated**
  content each time (not two parts of one exchange). Matched by
  position — first generated pair fills the first Q&A slide, second
  fills the second. Verify this ordering holds with your production
  model before trusting it at volume.

## Geography (`geography`)
- Source template has a genuine typo baked into a static label:
  **"Diaster Preparedness"** (should be "Disaster Preparedness") on the
  real-world-examples slide. Not fixed in the template — flagged for
  the design team to correct at the source, since fixing it
  programmatically here wouldn't survive future template regeneration.
- The final "Check Understanding" slide combines what looks like both a
  multiple-choice question and a True/False question in the same source
  text box. Mapped as one combined block rather than force a split that
  might be wrong — worth a design review.
- A diagram callout ("Boggy terrain") on the group-project slide is part
  of a locked illustrative graphic, left untouched by design — not
  editable via text-fill regardless.

## Spanish (`spanish`)
- **Vocab tables use a 2-column layout where XML shape order does not
  match visual reading order.** Fixed by pairing boxes via actual
  (left, top) coordinates rather than trusting shape sequence — verified
  programmatically after filling (Spanish term correctly paired with its
  English translation in every case tested). If Spanish templates are
  ever rebuilt, re-verify this pairing rather than assuming order.
- The source sample's "Answer Key" slide was **completely empty** (title
  only, no content boxes) — no schema entry exists for it. If a real
  answer key layout gets designed later, it needs a new slide type added.
- Roleplay dialogue is simplified to one formatted text block per
  exchange (`"Speaker: Line"` per line in a single box) rather than
  separate fields per speech bubble, to avoid the same kind of
  mis-pairing risk the vocab tables had, but without the coordinate
  data needed to fix it reliably. The per-bubble visual staging from the
  original sample does not carry over.

## IT (`it`)
- Two source slides ("Programming Concepts..." and "Health and Safety,"
  both labeled "Unit 1") looked like two different strand dividers of
  ambiguous relationship — built as a repeatable `strand_divider` type
  rather than resolved definitively. Confirm intended structure with
  content team; naming conventions in this source file are inconsistent
  in general (per direct confirmation from the project owner).
- This was the subject where the deck-wide autofit bug was first
  identified (all 39 text boxes affected) — fixed at the template level.
- 3 duplicate "Real-World Application" slides in the source had
  identical placeholder text pasted into all three; rebuilt as a real
  `repeat_for: 3` type producing distinct scenarios.

## Life Science (`life_science`, `life_science_with_unit_intro`)
- Source file mixed a complete, real lesson ("Growth") with a second,
  messier draft lesson ("MRS GREN" overview) and a 24-slide generic
  layout gallery. Templates were built from the "Growth" lesson only.
  The layout gallery is preserved separately as
  `templates/life_science/LAYOUT_LIBRARY_manual_use_only.pptx` — a
  **manual design toolkit, not wired into the generation pipeline**.
  Automating "pick the right layout per concept" from that gallery would
  need a different, more flexible pipeline than the fixed-sequence fill
  every other subject uses. See `docs/LIFE_SCIENCE_NOTES.md` for full
  detail on what was kept vs. dropped.
- **No example content/output pair is included in this repo for Life
  Science** — the build for this subject happened in a separate working
  session; only the build notes and final template/schema/fill files
  were available at handoff time. Generate a fresh test case before
  relying on this template in production.

## Integrated Science (`integrated_science`)
- **Classification note**: this sample's content (MRS GREN / seven
  characteristics of living things) is the same topic that appeared as
  a messy, dropped draft inside the original Life Science source file
  (see `LIFE_SCIENCE_NOTES.md`, "the second MRS GREN lesson draft").
  This is a clean, complete, standalone version of that same content,
  arriving as its own file — classified as **Integrated Science** (not
  Life Science or Biology) because the source file is literally titled
  "Fundamentals of Science" and this topic is foundational Form 1-3
  science taught before students branch into Biology/Chemistry/Physics.
  Worth confirming this classification with the content team.
- Same asymmetric-facts-box pattern as Physics's Newton's Laws: of the
  3 `life_process_pair` slides (Movement & Respiration, Sensitivity &
  Growth, Reproduction & Excretion), the middle one has no "Key Facts"
  box. Verified programmatically that the fill correctly omits it there
  while including it on the other two.
- Whole-unit template like Chemistry/Physics — no `_with_unit_intro`
  variant.
- Autofit bug fixed deck-wide (100/100 boxes) before building the schema.

## Chemistry (`chemistry`)
- **Structurally different from every other subject**: this sample's
  natural unit is a WHOLE UNIT bundling 3 sub-sections into one 18-slide
  deck (a repeating divider→content→activity pattern, 3x), not a single
  section. No `_with_unit_intro` variant was built — the unit intro is
  baked into the base template since that's how the sample was
  structured. No cover slide existed to remove (slide 1 is real,
  fillable unit-intro content).
- The 3 repeating sub-section slide types (`subsection_divider`,
  `subsection_content`, `activity`) each have **different box names per
  occurrence** — the underlying template doesn't reuse identical shape
  numbering across the 3 repeats. The fill script accounts for this with
  a per-instance box map; verified programmatically that all 3
  sub-sections filled without cross-contamination.
- Autofit bug fixed deck-wide (94/94 boxes) before building the schema.

## Physics (`physics`)
- Same whole-unit structure as Chemistry — no `_with_unit_intro` variant.
- **The 3 Newton's Law slides are asymmetric**: the 1st and 3rd law
  slides have a "Key Facts" box, the 2nd law slide does not (title +
  body only). The schema and fill script both treat `key_facts_label`/
  `key_facts_body` as optional per-instance rather than forcing a
  uniform structure — verified the 2nd law slide correctly has no facts
  content while 1st/3rd do.
- Design Style Guide slide (source slide 21) removed, same as every
  other subject's dropped color-reference slide.
- Autofit bug fixed deck-wide (105/105 boxes) before building the schema.
- Source file (tall "book page" format, 20"×23.375") mixed real Unit 1
  content with duplicate design variants (two cover designs; several
  pages existed twice with/without footers) and two whole-book Tables of
  Contents spanning the entire Form 1 curriculum (pages 300-899) —
  neither TOC is scoped to a single lesson, so neither was used in the
  `_with_unit_intro` variant (unlike Life Science, whose TOC was
  correctly unit-scoped).
- A pedagogically valuable **4-step problem-solving method** section
  (Understand/Plan/Solve/Look Back) exists in the source but was
  **not included** — its content was duplicated/ambiguous across two
  near-identical source pages and couldn't be mapped reliably without a
  visual design pass to disambiguate. Good candidate to add once the
  intended layout is confirmed with design.
- **Visual QA for Math was verification-by-structure only** (schema
  validation + a full per-slide text dump confirming correct field
  placement) — the image-rendering tool was unavailable during this
  specific build session, so no thumbnail-based visual review was done.
  A visual pass in PowerPoint on the first real generated deck is
  recommended before production use.
- **No example content JSON is included** for Math, only example output
  decks (`examples/math/example_output.pptx`,
  `examples/math_with_unit_intro/example_output.pptx`) — these were
  provided directly rather than generated fresh during this handoff.


## Multi-subject fixes -- second hardening pass (July 2026)

Verified root causes found while extending the ELA fix to all subjects:

1. **Only ELA loaded embedded fonts.** The other 13 subjects' fill
   scripts never called `load_fonts_from_template`, so every box was
   measured with a fallback font. Fixed: all fill scripts load their
   template's fonts and route saving through `save_deck()`.
2. **Fixed line spacing (`lnSpc` in points) baked into templates.**
   Shrinking the font did nothing because each line's height was pinned.
   The fitter now reads line-spacing specs, models them during fitting,
   and scales the pinned values alongside the fonts.
3. **Native `noAutofit` in templates masked unfitted boxes.** "Already
   fitted" is now tracked at runtime, not inferred from XML.
4. **Closed-loop verification.** `save_deck()` re-measures every frame
   before saving and force-shrinks anything still over (up to 3 rounds),
   so generation converges on the same math the auditor uses.
5. **`audit_layout.py`** -- deterministic layout auditor (no rendering):
   flags OVERFLOW and box-vs-box COLLISION per deck, writes
   `<deck>.audit.json`, exit code 1 on findings. Run it on every
   generated deck as a hard QA gate before delivery. Intentional
   overlaps (click-to-reveal answers) can be whitelisted via
   `subjects/<subject>/audit_ignore.json`.
6. **Template geometry repairs:** geography s17 (question box now clears
   the options box), social_studies s6 (intro/callout separated),
   ela_with_unit_intro (16 undersized wide body boxes auto-extended --
   same disease as base ELA).
7. **Spanish roleplay slides** are per-bubble layouts; the fill was
   dumping the whole dialogue into bubble one on top of template example
   text. Now parses exchanges into label/bubble rows discovered by
   coordinates, blanking unused rows.

**Untested subjects:** math, math_with_unit_intro, life_science,
life_science_with_unit_intro have no example content. Generate test
content and run the auditor on them BEFORE production.

## Readability + layout hardening pass (Aug 2026)

Analyzed real production decks (IT, ELA, Integrated Science) pulled from
the team's Drive. Root causes found and fixed:

1. **Fitter had no readability floor** -- it shrank body text to 14-20pt
   to fit boxes. Now enforces role-aware floors: **body text min 22pt**,
   annotations/captions/buttons may go smaller (min 14pt), titles exempt.
   Role is auto-detected by box size + set explicitly via
   `fill_logic.mark_role()`.
2. **Grow-before-shrink** -- when text won't fit, the box now expands
   downward into free space FIRST (bounded by the next shape below), and
   only shrinks as a last resort, never below the role floor.
3. **Round-DOWN font sizing** -- the fitter rounded to nearest 0.5pt,
   which could round 34.86->35.0 and re-break a fit it just found. Now
   floors to 0.5pt so a fit is never undone by rounding. (This single bug
   caused most residual overflow.)
4. **Hardcoded 16pt override removed** from ela_with_unit_intro objectives
   box -- dead pre-fitter code that crushed readable text. This was the
   only such override; all subjects verified clean of hardcoded sizes.
5. **Template geometry healer** (`heal_template.py`) -- detects and repairs
   overlapping boxes in templates: split headings (e.g. "MRS"+"GREN"
   printing on top of each other -> joined on one line) and heading-over-
   body stacks. GUARDRAILS: skips structured layouts (checklists,
   dialogue, decorative grids), caps 6 fixes/slide. Run once per template;
   keeps a .bak.
6. **Precise ink-based collision detection** in the auditor -- measures
   real text ink width by alignment, not box rectangles, so decorative
   split layouts aren't false-flagged while real overlaps are caught.

### Status after this pass (10 active subjects, math parked)
CLEAN: ela, ela_with_unit_intro, history, it, physics.
1-4 findings each: chemistry, geography, integrated_science,
social_studies, spanish -- all traced to genuine TEMPLATE geometry
(boxes placed too low near slide bottom, closing-slide decorative
layouts, template scaffold/instruction boxes). These need template
edits, not fitter changes. Zero real body-text-below-22pt violations
across all subjects.

### Images: still to wire
Templates contain many blip-filled shapes, but most are DECORATIVE
template art (icons, illustrations) that must stay. Auto-discovery
(`find_photo_frame`) picks the largest, which sometimes IS decorative.
Recommended: mark true photo slots in templates (a naming convention
like "PHOTO_SLOT") and place images only into those from explicit
content-JSON `image_id`/`image_query` fields, rather than auto-guessing.
