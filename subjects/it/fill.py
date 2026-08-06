"""
Fill logic for the IT Flipbook template (Ergonomics and Computer Use sample).

Note: this template had a deck-wide autofit bug (SHAPE_TO_FIT_TEXT on every
text box, which only recalculates inside PowerPoint's live editor -- doesn't
resize for programmatically-inserted text, so it silently clips). Fixed at
the template level to TEXT_TO_FIT_SHAPE (shrinks font instead of clipping).
"""
from pptx import Presentation
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from fill_logic import (load_fonts_from_template, save_deck, set_lines,
                        get_shape, replace_picture_fill, write_credits,
                        find_photo_frame)
from image_assets import AssetLibrary  # get_shape already recurses into groups


def fill_deck_from_content(content: dict, template_path: str, out_path: str):
    load_fonts_from_template(template_path)
    by_type = {}
    for block in content["slides"]:
        by_type.setdefault(block["slide_type"], []).append(block["fields"])

    prs = Presentation(template_path)
    slides = list(prs.slides)

    # --- Strand divider(s) -- usually just 1, but supports more ---
    dividers = by_type.get("strand_divider", [])
    if len(dividers) > 0:
        d = dividers[0]
        s = slides[0]
        set_lines(get_shape(s, "TextBox 17").text_frame, [d["strand_title"]])
        set_lines(get_shape(s, "TextBox 18").text_frame, [d.get("unit_label", "")])
    if len(dividers) > 1:
        d = dividers[1]
        s = slides[1]
        set_lines(get_shape(s, "TextBox 17").text_frame, [d["strand_title"]])
        set_lines(get_shape(s, "TextBox 18").text_frame, [d.get("unit_label", "")])

    if "objectives" in by_type:
        d = by_type["objectives"][0]
        s = slides[2]
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("title", "")])
        set_lines(get_shape(s, "TextBox 33").text_frame, [d.get("intro_line", "")])
        set_lines(get_shape(s, "TextBox 23").text_frame, d.get("outcomes", []))

    lib = None
    def _maybe_image(slide, _unused, d, subject="IT"):
        nonlocal lib
        if not (d.get("image_id") or d.get("image_query")):
            return
        try:
            frame = find_photo_frame(slide)
            if frame is None:
                return
            if lib is None:
                lib = AssetLibrary()
            path = lib.resolve(d.get("image_id"), d.get("image_query"), subject)
            if path:
                replace_picture_fill(frame, path)
        except Exception as e:
            print(f"[image] skipped: {e}")

    if "introduction" in by_type:
        d = by_type["introduction"][0]
        s = slides[3]
        set_lines(get_shape(s, "TextBox 25").text_frame, [d["body"]])
        _maybe_image(s, "Freeform 22", d)

    rwa = by_type.get("real_world_application", [])
    rwa_slide_map = [
        (4, "TextBox 25"),
        (5, "TextBox 17"),
        (6, "TextBox 22"),  # slide 8 (index 7) has a stray duplicate box (TextBox 7) too -- filled separately below
    ]
    for i, (slide_idx, box_name) in enumerate(rwa_slide_map):
        if i >= len(rwa):
            break
        s = slides[slide_idx]
        set_lines(get_shape(s, box_name).text_frame, [rwa[i]["scenario"]])
        _maybe_image(s, "Freeform 15", rwa[i])
        if slide_idx == 6:
            # slide 7 (0-indexed 6) has an extra duplicate scenario box -- keep in sync
            extra = get_shape(s, "TextBox 7")
            if extra:
                set_lines(extra.text_frame, [rwa[i]["scenario"]])

    if "concept_examples_grid" in by_type:
        d = by_type["concept_examples_grid"][0]
        s = slides[7]
        set_lines(get_shape(s, "TextBox 17").text_frame, [d.get("heading", "")])
        examples = d.get("examples", [])
        label_boxes = ["TextBox 15", "TextBox 18", "TextBox 19"]
        body_boxes = ["TextBox 16", "TextBox 20", "TextBox 21"]
        for i in range(min(len(examples), 3)):
            set_lines(get_shape(s, label_boxes[i]).text_frame, [examples[i]["label"]])
            set_lines(get_shape(s, body_boxes[i]).text_frame, [examples[i]["body"]])

    if "guided_practice" in by_type:
        d = by_type["guided_practice"][0]
        s = slides[8]
        scenarios = d.get("scenarios", [])
        # (hint_box, scenario_box, question_box) per block -- Hint: label boxes left static
        boxes = [
            ("TextBox 32", "TextBox 37", "TextBox 38"),
            ("TextBox 46", "TextBox 51", "TextBox 52"),
            ("TextBox 59", "TextBox 64", "TextBox 65"),
        ]
        for i in range(min(len(scenarios), 3)):
            item = scenarios[i]
            hint_box, scen_box, q_box = boxes[i]
            set_lines(get_shape(s, hint_box).text_frame, [item["hint"]])
            set_lines(get_shape(s, scen_box).text_frame, [f"Scenario: {item['scenario']}"])
            set_lines(get_shape(s, q_box).text_frame, [f"Question: {item['question']}"])

    if "independent_practice" in by_type:
        d = by_type["independent_practice"][0]
        s = slides[9]
        set_lines(get_shape(s, "TextBox 30").text_frame, [d.get("statement_type", "True or False")])
        set_lines(get_shape(s, "TextBox 31").text_frame, d.get("statements", []))

    if lib is not None:
        write_credits(prs, lib.credits_lines())
    save_deck(prs, out_path)
