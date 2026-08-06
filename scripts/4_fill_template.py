"""
Step 4: Drop generated content into the actual .pptx template.

IMPORTANT -- READ THIS FIRST
-----------------------------
Your Canva-exported template does NOT have real named placeholders -- every
box is just "TextBox 3", "TextBox 5", etc. That means this script maps
content to slides by POSITION within a known slide type, not by a semantic
name. The mapping below (SLIDE_TYPE_MAPS) is built from ONE example slide
(the "intro" slide, slide 1 of your ELA sample). You'll need to extend this
dict with one entry per distinct slide layout your unit's decks reuse --
send me the slide-type catalog and I'll fill the rest in.

WHY run.text AND NOT text_frame.text
--------------------------------------
Setting text_frame.text = "..." wipes out the box's existing font/size/color
formatting. We assign to individual run.text instead, which preserves the
template's styling. This is the difference between decks that look designed
and decks that look like they were dumped into a text box.

HOW TO RUN
----------
    python3 4_fill_template.py \
        --results results/msgbatch_xxx_results.jsonl \
        --template template/ELA_Main_Lesson_Template.pptx \
        --assets assets_manifest.json \
        --out-dir output/
"""

import argparse
import json
import copy
from pathlib import Path
from pptx import Presentation


def strip_code_fences(text: str) -> str:
    """Claude sometimes wraps JSON in ```json ... ``` even when told not to.
    Strip that before parsing instead of failing on it."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
    return text.strip()

# ---------------------------------------------------------------------------
# EDIT / EXTEND THIS per slide type. Each entry says: for this slide_type,
# which shape (by name) holds which JSON field.
# Built from slide 1 of the ELA sample deck as a working example.
# ---------------------------------------------------------------------------
SLIDE_TYPE_MAPS = {
    "intro": {
        "TextBox 3": "title",
        "TextBox 4": "fact_finders_blurb",
        "TextBox 5": "step1_title",       # contains "Step 1:" label + title
        "TextBox 6": "step1_body",
        "TextBox 7": "step2_title",
        "TextBox 8": "step2_body",
    },
    # "comprehension_text": { ... },   # add once you send the slide-type catalog
    # "quiz": { ... },
}


def fill_shape_text(shape, new_text: str):
    """Replace text in a box's first run, preserving formatting. If the box
    has multiple runs (e.g. mixed bold/plain like 'Step 1:' + title), only
    the first run is overwritten -- extend this for multi-run boxes as needed."""
    tf = shape.text_frame
    if not tf.paragraphs or not tf.paragraphs[0].runs:
        return False
    tf.paragraphs[0].runs[0].text = new_text
    # Clear any additional runs in that paragraph so text doesn't duplicate
    for run in tf.paragraphs[0].runs[1:]:
        run.text = ""
    # Clear any additional paragraphs
    for para in tf.paragraphs[1:]:
        for run in para.runs:
            run.text = ""
    return True


def fill_deck(template_path: str, content: dict, out_path: str):
    prs = Presentation(template_path)
    slides = list(prs.slides)

    for slide_spec in content["slides"]:
        idx = slide_spec["slide_index"]  # which slide in the template this maps to
        slide_type = slide_spec["slide_type"]
        fields = slide_spec["fields"]

        if slide_type not in SLIDE_TYPE_MAPS:
            print(f"  WARNING: no mapping for slide_type '{slide_type}' -- skipping slide {idx}")
            continue

        mapping = SLIDE_TYPE_MAPS[slide_type]
        slide = slides[idx]

        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            field_name = mapping.get(shape.name)
            if field_name and field_name in fields:
                fill_shape_text(shape, fields[field_name])

    prs.save(out_path)
    print(f"  Wrote {out_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--template", required=True)
    ap.add_argument("--assets", required=False, help="asset manifest JSON (image linking) -- see asset_manifest_example.json")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    Path(args.out_dir).mkdir(parents=True, exist_ok=True)

    with open(args.results, "r", encoding="utf-8") as f:
        for line in f:
            result = json.loads(line)
            custom_id = result["custom_id"]

            if result["result"]["type"] != "succeeded":
                print(f"SKIPPED {custom_id}: {result['result']['type']}")
                continue

            # Claude's response text -- should be pure JSON per our system prompt
            raw_text = result["result"]["message"]["content"][0]["text"]
            try:
                content = json.loads(strip_code_fences(raw_text))
            except json.JSONDecodeError:
                print(f"SKIPPED {custom_id}: response wasn't valid JSON, needs manual review")
                continue

            out_path = f"{args.out_dir}/{custom_id}.pptx"
            print(f"Filling {custom_id} ...")
            fill_deck(args.template, content, out_path)

    print("\nDone. Open a few output decks and check them against the style bible before scaling up.")


if __name__ == "__main__":
    main()
