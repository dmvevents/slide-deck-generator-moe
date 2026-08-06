# Content Generation Rules

These are the rules the LLM call in Stage 2 must follow. They were
originally written as a Claude system prompt; they're reproduced here as
plain requirements so they can be adapted to any model's prompting
conventions (system message, instruction prefix, few-shot examples,
whatever the target model responds best to).

## The task, in one sentence

Given raw lesson content and a JSON schema, produce ONE JSON object
matching that schema, with real lesson content written into every field.

## Hard requirements

1. **Output ONLY valid JSON.** No preamble, no markdown code fences, no
   commentary before or after. The first character of the response must
   be `{`.
   - *Known failure mode:* even when explicitly told not to, models will
     sometimes wrap output in ` ```json ... ``` ` fences anyway. The
     fill scripts defensively strip these before parsing
     (`strip_code_fences()` in the reference pipeline) — replicate this
     defensive parsing regardless of which model you use, don't rely on
     the model obeying the instruction perfectly.

2. **Respect character limits in the schema.** Each field's description
   includes a max length (e.g. "max 150 chars"). These aren't
   suggestions — they map to fixed-size boxes in the real template, and
   text that exceeds the limit either overflows visually or gets
   silently clipped depending on the template's autofit setting (see
   `known_issues.md`).
   - *Known failure mode:* models routinely exceed stated character
     limits by 20-40% even when told the limit is a hard requirement.
   - **This is now solved, not just flagged.** `box_capacity.py` +
     `validate_and_fix.py` measure each box's *real* geometric capacity
     and run a second, narrower LLM call that only asks the model to
     shorten a specific over-length string to a target length — a task
     models are much more reliable at than self-judging length while
     also generating content. See `architecture.md` Stage 3. Currently
     only wired up for ELA; extending `field_capacity_map.json` to the
     other 10 subjects is the natural next step (mechanical work — run
     `box_capacity.py`'s audit function against each template, no new
     design decisions required).

3. **Do not invent content.** Only use facts, names, and details present
   in the source document. This matters especially for: character names,
   specific numbers/dates, quoted text, and answer-key content — these
   must be traceable to the source, not generated from the model's own
   knowledge.

4. **Match reading level and tone** to the stated grade/form level. The
   schema's `note` field (where present) carries context about the
   target audience.

5. **Silently exclude non-lesson content blocks.** Source documents
   sometimes contain sections meant for a different system entirely
   (e.g. a "SIMS Interactive" drag-and-drop spec block in some ELA
   documents) — these should never become slide content. The reference
   pipeline handles this two ways: (a) a system prompt rule telling the
   model to ignore such blocks, AND (b) a regex-based strip in
   `0_prepare_content.py` that removes them before the content even
   reaches the model. Do both — don't rely on the model alone to catch
   this reliably.

## The schema contract

Every `schemas/{subject}/schema.json` file defines the exact shape the
model must produce: a list of slide "blocks," each with a `slide_type`
and a `fields` object. Some slide types repeat (marked with
`repeat_for` in the schema) — e.g. `mini_practice` appears 3 times in
ELA (modeled/guided/independent), `qa_pair` appears twice in History.

**Ordering matters for repeating types.** The fill scripts match
repeated blocks to slides *by position* — the first `qa_pair` block in
the model's output fills the first Q&A slide, the second fills the
second, and so on. This only works if the model's output order matches
the source document's order. This is a real constraint worth testing
against your target model specifically — verify output ordering is
stable before trusting it at volume.

## Recommended validation before compose

Given the two known failure modes above (character limits, code fences),
the reference pipeline's `view_results.py` and the fill scripts include
defensive handling. Recommended additions for a production system:

- Parse and validate against the JSON schema programmatically before
  attempting to compose, not just try/except around the fill call.
- Log/flag any field exceeding its stated character limit rather than
  truncating silently — truncation can cut off mid-sentence or mid-word.
- Consider a cheap validation pass (even a simple length/type checker,
  not necessarily another LLM call) before spending compose-stage effort
  on content that will need regeneration anyway.

## Model requirements to look for when swapping providers

- Reliable structured JSON output at the schema's complexity level (some
  schemas have 12-16 distinct slide types with nested arrays of objects
  — verify the target model handles this depth, not just simple flat
  JSON).
- Reasonable adherence to explicit length constraints (see failure mode
  above — no model is perfect here, but some are notably worse).
- Context window sufficient for: system prompt + full schema + full
  source document text. The largest source documents seen so far run
  ~15,000 characters; budget accordingly with margin.
