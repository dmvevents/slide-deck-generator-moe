"""
Checks generated slide content against REAL box capacity (from
box_capacity.py) and asks the LLM to shorten any field that doesn't fit --
instead of either (a) trusting the model's own length judgment, which is
unreliable, or (b) letting the template's autofit shrink text until it's
illegibly small.

This is the "formatting decision bible" concept: the deciding is done by
code measuring real geometry, not by the LLM guessing. The LLM's role is
narrowed to what it's actually reliable at -- rewriting a specific string
to a target length while preserving meaning.

HOW THIS FITS THE PIPELINE
----------------------------
Insert this as a step between "generate content" (Stage 2) and "compose
pptx" (Stage 3):

    raw content --> [LLM generate] --> content.json
                                            |
                                            v
                              [THIS SCRIPT: validate_and_fix]
                                            |
                                            v
                                   corrected content.json --> [fill.py] --> .pptx

HOW TO RUN (example against ELA)
-----------------------------------
    python validate_and_fix.py \
        --content results/some_deck.json \
        --template subjects/ela/template.pptx \
        --map field_capacity_map_ela.json \
        --out results/some_deck_fixed.json
"""
import argparse
import json
import os
# anthropic imported lazily only if used as a fallback -- see below

from box_capacity import get_box_capacity, find_close_neighbors
from pptx import Presentation


REWRITE_SYSTEM_PROMPT = """You shorten text to fit a specific character \
limit while preserving all key information and natural phrasing. \
Return ONLY the rewritten text -- no preamble, no quotes around it, no \
explanation. If the text is a question, keep it phrased as a question. \
If it's a list item, keep it as a single line suitable for a bullet."""


def rewrite_to_fit(provider, text: str, max_chars: int) -> str:
    """One targeted LLM call to shorten a single field. Runs on whatever
    backend `provider` wraps (Anthropic / Bedrock / OpenAI-compatible)."""
    prompt = (
        f"Rewrite this to be under {max_chars} characters "
        f"(currently {len(text)} characters):\n\n{text}"
    )
    return provider.generate_one(REWRITE_SYSTEM_PROMPT, prompt).strip()


def validate_and_fix(content: dict, template_path: str, field_capacity_map: dict,
                      client=None, max_retries: int = 2) -> dict:
    """
    field_capacity_map format: {
        "slide_type.field_name": {"slide_index": 0, "box_name": "TextBox 3"},
        ...
    }
    Build this once per subject with box_capacity.py's audit_template(),
    save it alongside the schema -- it doesn't change unless the template
    does.
    """
    prs = Presentation(template_path)
    slides = list(prs.slides)
    # `client` kept for backwards-compat; prefer the provider abstraction
    # so shortening runs on whatever backend is configured. The provider is
    # instantiated LAZILY -- only when a field is actually over its limit and
    # a rewrite is needed. This keeps composing a deck whose content already
    # fits fully $0 (no provider, no API key required), which is exactly the
    # case for pre-validated content and offline layout audits.
    def _get_client():
        nonlocal client
        if client is None:
            from providers import get_provider
            client = get_provider()
        return client

    flagged_for_review = []

    def _trim(text, limit):
        """Shorten `text` to <= limit chars via up to max_retries targeted
        rewrites; fall back to the best attempt. Returns (result, still_over)."""
        current = text
        for _ in range(max_retries):
            current = rewrite_to_fit(_get_client(), current, limit)
            if len(current) <= limit:
                return current, False
        return current, len(current) > limit

    for block in content["slides"]:
        slide_type = block["slide_type"]

        # -- array text fields. Each element position maps to its own box with
        # its own real capacity; the scalar loop below skips non-str values by
        # design, so these are handled here. Two map-key shapes are supported:
        #   "slide_type.array_field[].subfield"  -> array-of-OBJECT (each element
        #       is a dict; the given subfield string is trimmed, e.g.
        #       comparison.rows[].a, history.entries[].description)
        #   "slide_type.array_field[]"           -> array-of-STRING (each element
        #       is itself the string, e.g. key_points.points[])
        # Both carry {"element_boxes": [...], "element_caps": [int, ...]}.
        for field_name, value in list(block["fields"].items()):
            if not isinstance(value, list):
                continue
            for arr_key, arr_entry in field_capacity_map.items():
                prefix, sep, sub = arr_key.partition("[]")
                if not sep or prefix != f"{slide_type}.{field_name}":
                    continue
                sub = sub.lstrip(".")  # ".subfield" -> "subfield"; "" for str arrays
                caps = arr_entry.get("element_caps") or []
                for idx, elem in enumerate(value):
                    if idx >= len(caps):
                        break  # more elements than boxes -> extras aren't rendered
                    if sub:  # array-of-object: trim elem[sub]
                        if not isinstance(elem, dict) or sub not in elem:
                            continue
                        sub_val = elem[sub]
                    else:    # array-of-string: the element IS the string
                        sub_val = elem
                    if not isinstance(sub_val, str) or len(sub_val) <= caps[idx]:
                        continue
                    trimmed, still_over = _trim(sub_val, caps[idx])
                    if sub:
                        elem[sub] = trimmed
                    else:
                        value[idx] = trimmed
                    if still_over:
                        flagged_for_review.append({
                            "slide_type": slide_type,
                            "field": f"{field_name}[{idx}]" + (f".{sub}" if sub else ""),
                            "original_length": len(sub_val), "limit": caps[idx],
                            "best_attempt_length": len(trimmed),
                        })

        for field_name, value in list(block["fields"].items()):
            if not isinstance(value, str):
                continue  # only checking simple string fields here;
                          # array/object fields handled in the block above

            key = f"{slide_type}.{field_name}"
            if key not in field_capacity_map:
                continue  # no capacity data for this field -- skip, don't guess

            map_entry = field_capacity_map[key]
            slide = slides[map_entry["slide_index"]]
            shape = next((s for s in slide.shapes if s.name == map_entry["box_name"]), None)
            if not shape:
                continue

            neighbors = find_close_neighbors(slide, shape)
            margin = 0.3 - min((g for _, g in neighbors), default=0.3) if neighbors else 0.0
            cap = get_box_capacity(shape, vertical_margin_in=max(0.0, margin))
            if not cap:
                continue

            limit = cap["max_chars_at_current_font"]

            # box_capacity's char estimate is WIDTH-BLIND: for boxed-in cells it
            # can be optimistic (says N fits, real font-wrap overflows). When the
            # map carries an auditor-bisected `char_cap` for this field, clamp to
            # it -- proven-safe against the real geometry auditor, never looser.
            hard_cap = map_entry.get("char_cap")
            if isinstance(hard_cap, int):
                limit = min(limit, hard_cap)

            if len(value) <= limit:
                continue  # fits comfortably, nothing to do

            # Over the safe limit -- try shortening, up to max_retries times
            current_text = value
            for attempt in range(max_retries):
                current_text = rewrite_to_fit(_get_client(), current_text, limit)
                if len(current_text) <= limit:
                    block["fields"][field_name] = current_text
                    break
            else:
                # still doesn't fit after retries -- fall back to the
                # absolute ceiling (font shrunk to the readable floor)
                # rather than looping forever
                if len(current_text) <= cap["max_chars_at_min_font"]:
                    block["fields"][field_name] = current_text
                else:
                    flagged_for_review.append({
                        "slide_type": slide_type, "field": field_name,
                        "original_length": len(value), "limit": limit,
                        "best_attempt_length": len(current_text),
                    })
                    block["fields"][field_name] = current_text  # use best attempt anyway

    if flagged_for_review:
        content["_flagged_for_manual_review"] = flagged_for_review

    return content


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--content", required=True)
    ap.add_argument("--template", required=True)
    ap.add_argument("--map", required=True, help="field_capacity_map JSON file")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(args.content) as f:
        content = json.load(f)
    with open(args.map) as f:
        field_map = json.load(f)

    fixed = validate_and_fix(content, args.template, field_map)

    with open(args.out, "w") as f:
        json.dump(fixed, f, indent=2)

    if "_flagged_for_manual_review" in fixed:
        print(f"WARNING: {len(fixed['_flagged_for_manual_review'])} field(s) still over "
              f"limit after retries -- see _flagged_for_manual_review in output.")
    print(f"Saved corrected content to {args.out}")
