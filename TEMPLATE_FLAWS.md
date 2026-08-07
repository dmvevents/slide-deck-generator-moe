# Template Design Flaws — Root Causes for the Design Team

> **Now partly automated.** `lint_template.py` deterministically detects the two
> flaw classes below that the geometry auditor (`audit_layout.py`) cannot see:
> **Flaw B (off-canvas boxes)** and **Flaw C (scaffold/placeholder text that
> leaks into the composed deck)**. Run `python lint_template.py subjects/*/template.pptx`
> to re-check, or `pytest tests/test_lint_template.py`. The linter reproduces
> every Flaw-B/C item listed here (Flaw B + Flaw C are both now FIXED in the
> templates — commits `6952171` and `be346cc`). **Flaw A (overlaps) and Flaw D
> (short boxes) still need a designer's judgment** — they surface as COLLISION/OVERFLOW in the
> geometry auditor and are fixed by hand in PowerPoint. **Math is a full rebuild
> owned by the Math team** (they are revising the template) — not automated here.

These are structural problems baked into the **original template files** that
the generation pipeline **cannot** fix on its own. The fitter now guarantees
readable font sizes and grows/shrinks text within the boxes it's given — but it
cannot move a box that a designer placed in the wrong spot, separate two boxes a
designer stacked on top of each other, or invent space that isn't on the slide.

Each item below needs a **one-time edit in PowerPoint to the template**, after
which every deck generated from it is permanently fixed.

Canvas size for all templates: **20.0 × 11.25 in** (16:9 widescreen).

---

## Summary

| Template | Status | Flaws needing template edits |
|---|---|---|
| **ela** | ✅ clean | none |
| **ela_with_unit_intro** | ✅ clean | none |
| **geography** | ✅ clean | none |
| **history** | ✅ clean | none |
| **it** | ✅ clean | none |
| **chemistry** | ⚠ 3 | 3 overlaps, 1 crowded closing box · ~~2 off-slide buttons~~ ✅ fixed (commit 6952171) |
| **social_studies** | ⚠ 2 | 2 overlaps · ~~1 scaffold-text leak~~ ✅ fixed (commit be346cc) |
| **spanish** | ⚠ 2 | 1 overlap, 1 short box · ~~1 off-slide label~~ ✅ fixed (commit 6952171) |
| **integrated_science** | ⚠ 1 | 1 crowded closing box · ~~1 off-slide button~~ ✅ fixed (commit 6952171) |
| **physics** | ✅ clean | ~~1 off-slide button~~ ✅ fixed (commit 6952171) — now linter-clean AND audit-clean |
| **math / math_with_unit_intro** | ✅ content-fill layout-clean ($0) · ⛔ slide-1 grid parked (team) | concept_compare overflow was a STALE-compose artifact — fresh fill clears it; capacity map trims as 2nd defense. Decorative slide-1 grid still team-rebuild (see audit note) |
| **life_science / …_unit_intro** | ✅ full-length clean ($0) | Full-coverage max-length stress: 18–19 overflow → **0** after `validate_and_fix`, across 3 prose registers (2026-08-08). Capacity-map gap CLOSED — array `element_caps` (comparison.rows[], investigation.steps[], key_points.points[]) + `char_cap` clamps for 7 scalars (incl. the 3 the AST missed). See RESOLVED note below. |

> **Flaw B (off-canvas boxes) — DONE.** All 5 documented off-slide boxes were
> moved back on-canvas (commit `6952171`): spanish slide-2 SECTION 1.2,
> chemistry slides 4 & 17, physics + integrated_science slide 20. `lint_template.py`
> now reports **0 OFF_CANVAS** on all four subjects; the Flaw-B items detailed
> below are retained for the historical record. **Flaw C (scaffold text) is also
> DONE** (commit `be346cc` — the one social_studies marker cleared). **Flaw A
> (overlaps) and D (short boxes) still need a designer's judgment in PowerPoint.**

Everything below is a **template geometry problem**, not a pipeline problem.

---

## Flaw type A — Boxes stacked on top of each other (overlaps)

Two text boxes occupy the same space, so their text prints on top of each other.
The auto-healer fixes the *simple* case (a two-word split title like "MRS"+"GREN"),
but it deliberately refuses to touch these because they sit inside structured
card/label layouts where an automatic move could break the design. **A designer
needs to nudge one box clear of the other.**

**chemistry**
- **Slide 14** — "Interactive Section" slide. The red heading **"BUILD & TEST!"**
  sits on top of the body line "Time to put your knowledge into action…", AND the
  **"QUIZ CHALLENGE"** card title overlaps its own card body ("Test your knowledge
  with…"). Two separate collisions on one slide. *(TextBox 17×18, largest overlap in the set.)*
- **Slide 15** — a heading/body pair overlaps (TextBox 19×20).
- **Slide 18** — closing slide, the **"FOR LEARNING!"** split-title fragment overlaps
  a decorative graphic bottom-right (TextBox 17×18).

**social_studies**
- **Slide 1** — title area, TextBox 5 overlaps TextBox 11.
- **Slide 9** — "Inquiry and Exploration", TextBox 5 overlaps TextBox 8 (faint ghosted
  duplicate of the opening words, top-left).

**spanish**
- **Slide 2** — the bold question **"What do you say when greeting…"** is printed
  directly on top of the body text **"In Spanish just like in English…"**. The
  question box and body box are stacked (TextBox 6×7, the worst overlap measured —
  area 13,057). This is the most visible overlap in the whole set.

> **Fix:** in each template, select the lower/body box and move it down (or shrink
> the heading box) so the two no longer occupy the same vertical band. ~2 min each.

---

## Flaw type B — Buttons / labels pushed off the slide edge

These boxes sit partly or entirely **outside the 20×11.25 canvas**, so their text
is cut off or completely invisible. Almost always a nav button or section label
that was dragged past the edge.

**chemistry**
- **Slide 4** — a **"BACK"** button at x=17.4 in, 7 in wide → extends to **24.4 in**,
  i.e. **4.4 in off the right edge**. Mostly invisible. (TextBox 15)
- **Slide 17** — a button at x=16.5 in, 6 in wide → extends to 22.5 in, **2.5 in off
  the right edge**. (TextBox 13)

**integrated_science** and **physics** (they share this template family)
- **Slide 20** (closing) — a label at x=18.6 in, 3.1 in wide → extends to 21.7 in,
  **1.7 in off the right edge**. (TextBox 18)

**spanish**
- **Slide 2** — a **"SECTION 1.2"** label parked at **x = −71.7 in**. It's 71 inches
  off the *left* edge — completely invisible in every deck. Clearly a stray box that
  got dragged far off-canvas at some point. (TextBox 5)

> **Fix:** select each box and drag it back onto the slide (or delete the stray
> SECTION 1.2 box if it's not meant to show). ~1 min each.

---

## Flaw type C — Scaffold / placeholder text left in the template

Template instruction text that was never removed. When the content generator
doesn't fill that specific box, the placeholder shows through in the final deck.

**social_studies** — ✅ **FIXED (commit `be346cc`).**
- **Slide 9** — a media-placeholder box (TextBox 11) carried
  **"Insert Image / Video / Simulation Here — Keep media inside this frame so text
  remains…"**. The generator never fills this frame, so the placeholder survived into
  composed decks. **Resolved:** the placeholder text was cleared from the template
  while the frame box itself was preserved (still 0×−0.02in, 11.14×9.46in) so the
  generator can still populate it. social_studies was the ONLY template of 14 carrying
  this marker; `lint_template.py` is now scaffold-clean across all 14. Regression
  guard + positive detector test: `tests/test_lint_template.py`
  (`test_social_studies_media_placeholder_no_longer_leaks`,
  `test_scaffold_detector_fires_on_a_media_placeholder`).

> **Note:** this same dashed box is the natural target for the image-pull feature —
> see the images note at the end.

---

## Flaw type D — Boxes too small / too low for their content

A box that is physically too short for the text it receives at the 22 pt minimum,
**and** is boxed in (by a neighbour or the slide edge) so the pipeline can't grow
it. The pipeline holds the 22 pt readability line rather than crushing the text,
so instead the text slightly overshoots the box. The real fix is a taller box or
less content.

**spanish**
- **Slide 2** — the question box **"What do you say when greeting any member of your
  family in the morning?"** is only **0.5 in tall** (room for one line) but the
  question runs two lines. Needs ~0.4 in more height; only 0.1 in is free. (TextBox 6)
  *(Note: this box is also half of the Flaw-A overlap on the same slide — fixing the
  overlap by moving the body box down also frees the room this box needs. One edit
  solves both.)*

**chemistry — slide 18** and **integrated_science — slide 20** (closing slides)
- The **"Thank you for learning with us! Any questions? Take a moment to write
  down…"** body box sits near the slide bottom (y ≈ 9.4–9.6 in) and needs ~0.4 in
  more height than the ~0.2–0.3 in of free space below it. Borderline — it reads
  acceptably in the render, but it's within a hair of clipping and has no growth
  room. Safer to make the box ~0.5 in taller (there is empty canvas above it) or
  trim the closing message.

> **Fix:** make these boxes ~0.5 in taller (pull the top edge up — there's empty
> space above all of them), or shorten the content. ~2 min each.

---

## Special note — MATH templates (parked)

`math` and `math_with_unit_intro` are **not** in the fixable list. Their slide 1
contains a **decorative grid of ~55 text boxes** (many just holding "1" or "x"),
which is a fundamentally different structure from the other subjects. The
auto-healer misread it catastrophically (it tried 721 "fixes"). These should be
**rebuilt from scratch by the team** using the same box structure as a working
subject (e.g. integrated_science) rather than patched. Until then they are
excluded from generation.

### Audit results — math / life_science capacity maps (2026-08-07, $0)

Capacity maps were built for all four subjects (commit `b958b46`) and the geometry
gate run end-to-end on the committed example decks. **Honest verdict: maps are
correct and wired, but the committed decks CANNOT yet demonstrate "pass" — they are
stale** (composed 15:23, *before* the maps existed; maps act only at compose time,
which is API-gated/parked). Findings:

- **Canvas confirmed 20.00 × 23.38 in** (book-page), not 16:9 — matches the
  "linter-bug / not a rebuild" finding. The 20×11.25 stated elsewhere in this doc
  is wrong for math.
- **`math`** — geometry gate on the *committed* deck: **2 overflow, 0 real collision**,
  both the mapped scalars `concept_compare.a_body` / `.b_body`. **UPDATE (2026-08-07, $0):
  re-verified end-to-end and the overflow was a STALE-compose artifact, not a live defect.**
  Refilling the *real* committed body text (a_body=162, b_body=148 chars — lifted verbatim
  from `examples/math/example_output.pptx` slide 3) through the current fill path produces
  **0 concept_compare overflow**: the fitter shrinks font within the readable floor
  (measured floor capacity 381 / 508 chars ≫ the text), so the boxes fit without any trim.
  The capacity map is a second line of defense — driving the same content through
  `validate_and_fix` with a deterministic truncating stub trims a_body 162→68 / b_body
  148→138 (nothing flagged for manual review) and the composed deck is still concept_compare-clean.
  Proven at **$0** (no key, no provider instantiated for fitting content — lazy-provider fix
  in `validate_and_fix.py`). Regression test: `tests/test_capacity_map_fit.py`
  (`test_math_concept_compare_overflow_clears_via_map_trim`,
  `test_fitting_content_never_instantiates_a_provider`).
  *Remaining, separate:* one slide-8 overflow on the history-timeline `entries[].description`
  (an ARRAY field the scalar-only capacity map skips by design) can occur if a description
  runs long (~68 chars vs a ~38-char box limit); not a concept_compare regression, and
  per-item array trimming is a distinct future item.
- **`math_with_unit_intro`** — 6 overflow, 2 real collision. Breakdown: 2 are the same
  floor-bound `concept_compare` scalars; **4 are the decorative slide-1 COVER** —
  `MATHEMATICS` at 202pt, `Form 1` at 67pt, decorative `a²+b²=c²` / `2³=8`. Those live
  in the ~55-box decorative grid this note already flags as **team-rebuild / excluded
  from generation** → false positives for content fill, not map-fixable. The 707
  "collisions" are the intended equation-grid adjacency the real/noise filter excludes.
- **`never <22pt`** — the book-page template renders some text sub-22pt: "Table of content"
  (18pt), "Page N" labels (18–20pt), slide-8 history-timeline body (14pt), slide-2 glossary
  defs (18pt). **RESOLVED as not-a-flaw** (see "Not a flaw" §, sub-22pt entry): no auditor
  gates font size, and `fit_text`'s own role floors sanction 14pt for annotations/captions and
  label pills. Only the glossary-grid case is arguably body prose, and that's a team-owned
  template-geometry choice, not a pipeline/overflow defect.
- **`life_science` / `…_with_unit_intro`** — no `examples/life_science*/` directory ships,
  so there is no committed deck to audit. **UPDATE (2026-08-07, $0): proven layout-clean on
  a deterministic fixture.** A schema-faithful osmosis fixture (concept / investigation /
  results / quiz slide types) was driven through `validate_and_fix` (truncating stub, $0 —
  trimmed concept.detail_heading 38→37, investigation.title 35→32, investigation.materials
  44→11) then filled + audited via the geometry gate: **0 overflow, 0 real collision, 1
  adjacency-noise collision (excluded by the real/noise filter) = CLEAN.** This is the
  first-ever end-to-end life_science layout pass; it needed no model spend. (It also
  surfaced that `investigation.materials`' real box capacity ~11 chars is far below its
  schema-stated 44 — a schema/geometry mismatch the capacity map already absorbs.)

**Bottom line (updated 2026-08-07):** the capacity-map pipeline for math/life_science is
complete AND now end-to-end layout-verified at **$0** — no recompose spend was needed. The
math `concept_compare` overflow proved to be a stale-compose artifact (fresh fill clears it;
the map trims as a second defense); life_science composes clean on a deterministic fixture.
No geometry/template rebuild was done (team-owned, premise false). Still open and SEPARATE:
long history-timeline `entries[].description` (array field, not map-covered) and the
decorative math slide-1 cover grid (team-rebuild, excluded from generation).

### Audit results — Life Science + Math variants, FULL-COVERAGE stress (2026-08-08, $0)

The 2026-08-07 life_science note above ("proven layout-clean, 0 overflow") was measured on a
**minimal short-content** osmosis fixture touching only 4 slide types. A **full-coverage
fixture** — all 11 slide types, every text field padded to (or near) its schema-stated max —
driven through the REAL pipeline (`validate_and_fix` scalar-trim + the compose-time
`set_lines` fitter, truncating stub, **$0/no-key/no-network**) exposes structural gaps the
short fixture never reached. This is the honest upper-bound audit; the earlier "CLEAN" was
fixture-scoped, not a guarantee.

- **`life_science` full-coverage: 15 overflow + 11 real collision** after the pipeline (down
  from 18/11 raw — scalar-trim cleared 3). The residual concentrates on the two ARRAY-heavy
  slides, exactly the [[slide-overlap-audit-gap]] array class the scalar-only map skips:
  - **Slide 5 (`comparison`) — 6 overflow + 4 collision.** `comparison.rows[].a` / `.b`
    (TextBox 17/31/33/34/36/37) — 3 rows × 2 columns of up-to-120-char cells in short boxes
    (24–47pt), text 96pt. **Array-of-object subfield, unmapped → untrimmed.** Same root cause
    and fix pattern as the math `history.entries[].description` gap just closed (commit
    `93e8f2f`): needs per-element caps via `derive_array_caps.py`.
  - **Slide 7 (`investigation`) — 6 overflow + 7 collision.** `investigation.steps[].step_body`
    (TextBox 20/23/26/29/32) — 5 method steps × up-to-180-char bodies; **array, unmapped.**
    Plus `investigation.aim` (TextBox 33) — a **SCALAR missing from the map entirely**.
  - **Slide 4 (`key_points`) — 1 overflow.** `key_points.points[]` (TextBox 29) — array of 3
    × 110-char points; **array, unmapped.**
  - **Slide 8 (`results_analysis`) — 1 overflow.** `results_analysis.intro` (TextBox 9) — a
    **MAPPED scalar that still overflows after trim**: its char-model cap is 105 but 120→105
    chars of real prose still renders 28.5pt over the box. The width-blind `box_capacity`
    estimate is optimistic for this narrow box (same width-blindness that made the math array
    caps need auditor-bisection, not the char model). The cap should be tightened / re-derived
    against the auditor.
  - **Slide 11 (`thank_you`) — 1 overflow.** `thank_you.blurb` (TextBox 20) — a **SCALAR
    missing from the map** (as is `quiz.blurb`). At 220 chars it overflows; unmapped so
    untrimmed.
- **Scalars MISSING from the life_science map:** `investigation.aim`, `quiz.blurb`,
  `thank_you.blurb`. These are one-line additions to `build_capacity_maps.py`'s output (the
  AST extractor missed them — worth checking why; likely a helper-call fill idiom).
- **Array subfields with NO caps (the bulk of the gap):** `comparison.rows[].a/.b`,
  `investigation.steps[].step_body`, `key_points.points[]`, `objectives.outcomes[]`,
  `results_analysis.analysis_prompts[]`, `summary_checklist.definitions/quick_review/checklist[]`.
  These are the life_science analog of the math timeline array field — the SAME structural
  seam, now confirmed present across a second subject family. `derive_array_caps.py` is the
  ready tool (add life_science descriptors + bisect against the auditor).

- **`math` committed deck: 2 overflow, 0 real collision** — unchanged, both the documented
  `concept_compare.a_body/.b_body` (slide 3, ~4.7pt excess, stale-compose artifact; fresh fill
  + map-trim clears them, see 2026-08-07 note).
- **`math_with_unit_intro` committed deck: 6 overflow, 2 real collision.** Breakdown, all
  accounted for: (a) 2 = same `concept_compare` scalars (slide 6, mirror of math slide 3);
  (b) 3 = **decorative slide-1 COVER grid** (TextBox 10 "MATHEMATICS", 13, 40 — the ~55-box
  team-rebuild grid, excluded from generation, false positives); (c) **1 NEW, minor: slide 3
  (`introduction`) TextBox 11 = the decorative numeral "100" in a 0.6in box, 2.7pt excess** —
  chrome, not content fill, same class as the cover grid. The 707 "collisions" are the
  intended equation-grid adjacency the real/noise filter already excludes. **No new
  content-fill defect in the math variants** beyond the documented set.

**Revised bottom line (2026-08-08):** the life_science "layout-clean" claim holds ONLY for
short content; under full-length content it has the **same array-field overflow gap** the math
timeline had, plus 3 unmapped scalars and 1 mapped-but-optimistic scalar cap. This is not a
template-geometry (team-owned) defect — it is the pipeline capacity-map gap, fixable at $0 with
the existing `derive_array_caps.py` + `build_capacity_maps.py` tooling (per-element array caps +
the 3 missing scalars + re-derive `results_analysis.intro`). Logged here as the next in-scope
capacity-map work item; no code fix applied in this pass (audit-only). Math variants carry no
new content-fill defect (only decorative-chrome false positives already owned by the team).

### RESOLVED — life_science pipeline capacity-map gap CLOSED ($0, 2026-08-08)

The gap above is now fixed at $0 (no API spend, local commit only). Evidence: a full-length dense
deck (every field packed toward its schema max) goes from **18–19 overflow → 0 overflow, 0 real
collision, 0 manual-review flags** after `validate_and_fix`, proven across **three diverse prose
registers** (medium real words, long domain words, and math's `_WORST_PROSE`). What changed:

- **`validate_and_fix.py`** — the array-trim matcher now uses `partition("[]")` instead of
  `partition("[].")`, so it handles BOTH array-of-object (`comparison.rows[].a`, trims `elem[sub]`)
  AND array-of-string (`key_points.points[]`, trims `value[idx]` in place). Scalar entries may
  now carry an auditor-bisected `char_cap`; the fitter clamps to `min(box_capacity_estimate,
  char_cap)` — the fix for boxed-in cells where the width-blind char estimate is optimistic.
- **`derive_array_caps.py --subject life_science`** — builds a full 11-slide dense deck and
  bisects each target box against the REAL geometry auditor, taking the MAX rendered height over a
  DIVERSE register set (no single prose register is provably the tallest wrap — the math "long
  words wrap shorter" lesson, deepened: life_science found a medium-word register a full line
  taller than `_WORST_PROSE`). Derived: per-element array `element_caps` for the 4 array fields
  + `char_cap` clamps for 7 scalars — the 4 optimistic mapped scalars (`results_analysis.intro`,
  `connect_recall.subheading`, `concept.detail_heading`, `comparison.intro`) AND the 3 the AST
  never mapped (`investigation.aim`, `quiz.blurb`, `thank_you.blurb`; missed because `aim` uses an
  f-string prefix and the two blurbs bind the slide inline as `slides[off+N]`).
- **`tests/test_capacity_map_fit.py`** — +6 life_science tests: map-shape assertions, a tripwire
  proving the untrimmed deck overflows, a string-array in-place-trim guard, and the full-deck
  clears-to-0-overflow proof PARAMETRIZED over all three registers. Math array/scalar maps are
  byte-identical (no regression); full suite 53 passed.

Push/PR + deck regeneration (live API spend) remain PARKED for Anton.

---

## Not a flaw (things that look wrong but aren't)

- **ELA "Steps:" text** ("…Draw or insert an image of them in the top right
  corner…") is **real generated lesson content**, not scaffold. Leave it.
- The **decorative background art** (atoms, flasks, microscopes, phone graphics)
  overlapping *nothing* is intentional design. The pipeline leaves it alone.
- Boxes that appeared "off-slide" in a first pass but sit inside groups
  (many IT slide-9 hint boxes, most social_studies boxes) are actually **on-slide**
  once group transforms are accounted for. Verified — not flaws.
- **Sub-22pt text on the math book-page (RESOLVED 2026-08-07 — not a flaw).** The audit
  note above flagged "Table of content" (18pt), "Page N" labels (18–20pt), and the slide-8
  history-timeline body (14pt) as sub-22pt. These are **sanctioned by the fitter's own role
  floors**, not defects: `fit_text.py` sets `ANNOTATION_MIN_PT = 14.0` for captions /
  annotations / fine print and treats small short-text pills as labels — its comment says
  outright *"forcing 22pt breaks these."* Crucially, **no auditor gates on font floor** —
  `audit_layout.py` / `lint_template.py` check overflow/collision/off-canvas/scaffold, never
  a minimum size — so there is no "<22pt finding" to close; the 22pt figure is only
  `fit_text`'s BODY-role floor. Classification of the three classes: (1) "Table of content" /
  "Page N" nav+page chrome in ~0.33in boxes = **label/annotation role, correct**; (2) slide-8
  timeline body at exactly 14pt = **at the sanctioned annotation floor** for dense fine print;
  (3) the slide-2 glossary definitions at 18pt are body-like prose baked into the fixed
  book-page glossary grid — the only arguable case, and it's a **team-owned template geometry**
  choice (enlarging means redesigning the glossary grid), not a pipeline defect. Net: **nothing
  to fix at the pipeline layer; no open geometry item created.**

---

## About images (related, for planning)

Every template has 13–60 picture-fill shapes, but **most are decorative template
art that must stay** (the microscope, the flasks, the phone illustration). The
pipeline can't reliably tell "decorative illustration" from "empty photo slot"
on its own. The clean path — separate from the flaws above — is for the team to
**mark true photo slots** in the templates with a naming convention (e.g. name the
shape `PHOTO_SLOT`). The social_studies slide-9 dashed media box is a perfect
example of an intended photo slot. Once slots are named, the pipeline drops repo
images into exactly those and nothing else.
