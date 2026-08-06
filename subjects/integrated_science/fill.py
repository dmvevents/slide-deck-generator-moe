"""
Fill logic for the Integrated Science template (Fundamentals of Science /
MRS GREN sample). Whole-unit template, same family as Chemistry/Physics.
"""
from pptx import Presentation
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from fill_logic import load_fonts_from_template, save_deck, set_lines, get_shape


def fill_deck_from_content(content: dict, template_path: str, out_path: str):
    load_fonts_from_template(template_path)
    by_type = {}
    for block in content["slides"]:
        by_type.setdefault(block["slide_type"], []).append(block["fields"])

    prs = Presentation(template_path)
    slides = list(prs.slides)

    if "unit_intro" in by_type:
        d = by_type["unit_intro"][0]
        s = slides[0]
        set_lines(get_shape(s, "TextBox 16").text_frame, [d.get("title_line1", ""), d.get("title_line2", "")])
        set_lines(get_shape(s, "TextBox 17").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 18").text_frame, [d.get("hook_text", "")])

    if "unit_goal" in by_type:
        d = by_type["unit_goal"][0]
        s = slides[1]
        set_lines(get_shape(s, "TextBox 17").text_frame, [d.get("goal_statement", "")])
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("journey_text", "")])

    if "key_vocabulary" in by_type:
        d = by_type["key_vocabulary"][0]
        s = slides[2]
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("intro_text", "")])
        lines = [f"{t['term']} - {t['definition']}" for t in d.get("terms", [])]
        set_lines(get_shape(s, "TextBox 12").text_frame, lines)

    if "bridge_back" in by_type:
        d = by_type["bridge_back"][0]
        s = slides[3]
        set_lines(get_shape(s, "TextBox 20").text_frame, [d.get("intro_text", "")])
        set_lines(get_shape(s, "TextBox 22").text_frame, [d.get("recap_text", "")])

    if "concept_intro" in by_type:
        d = by_type["concept_intro"][0]
        s = slides[4]
        set_lines(get_shape(s, "TextBox 8").text_frame, [d.get("title_line1", "")])
        set_lines(get_shape(s, "TextBox 9").text_frame, [d.get("title_line2", "")])
        set_lines(get_shape(s, "TextBox 10").text_frame, [d.get("body", "")])

    if "mrs_gren_intro" in by_type:
        d = by_type["mrs_gren_intro"][0]
        s = slides[5]
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("body", "")])
        set_lines(get_shape(s, "TextBox 16").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 17").text_frame, [d.get("processes_list", "")])

    pairs = by_type.get("life_process_pair", [])
    pair_slides = [6, 7, 8]
    pair_box_map = [
        ("TextBox 15", "TextBox 16", "TextBox 17", "TextBox 18", "TextBox 19"),  # Movement & Respiration
        ("TextBox 8", "TextBox 9", "TextBox 10", None, None),                     # Sensitivity & Growth (no facts)
        ("TextBox 10", "TextBox 11", "TextBox 12", "TextBox 13", "TextBox 14"),  # Reproduction & Excretion
    ]
    for i, slide_idx in enumerate(pair_slides):
        if i >= len(pairs):
            break
        d = pairs[i]
        s = slides[slide_idx]
        t1, t2, body, kf_label, kf_body = pair_box_map[i]
        set_lines(get_shape(s, t1).text_frame, [d.get("title_line1", "")])
        set_lines(get_shape(s, t2).text_frame, [d.get("title_line2", "")])
        set_lines(get_shape(s, body).text_frame, [d.get("body", "")])
        if kf_label and d.get("key_facts_label"):
            set_lines(get_shape(s, kf_label).text_frame, [d["key_facts_label"]])
        if kf_body and d.get("key_facts_body"):
            set_lines(get_shape(s, kf_body).text_frame, [d["key_facts_body"]])

    if "nutrition_concept" in by_type:
        d = by_type["nutrition_concept"][0]
        s = slides[9]
        set_lines(get_shape(s, "TextBox 14").text_frame, [d.get("title_line1", "")])
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("title_line2", "")])
        set_lines(get_shape(s, "TextBox 16").text_frame, [d.get("body", "")])
        set_lines(get_shape(s, "TextBox 17").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 18").text_frame, [d.get("types_body", "")])

    if "living_vs_nonliving" in by_type:
        d = by_type["living_vs_nonliving"][0]
        s = slides[10]
        set_lines(get_shape(s, "TextBox 12").text_frame, [d.get("title_line1", "")])
        set_lines(get_shape(s, "TextBox 13").text_frame, [d.get("title_line2", "")])
        set_lines(get_shape(s, "TextBox 14").text_frame, [d.get("body", "")])
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 16").text_frame, [d.get("examples_body", "")])

    activities = by_type.get("activity", [])
    activity_slides = [11, 13]
    activity_box_map = [
        ("TextBox 15", "TextBox 16", "TextBox 17", "TextBox 18"),
        ("TextBox 16", "TextBox 17", "TextBox 18", "TextBox 19"),
    ]
    for i, slide_idx in enumerate(activity_slides):
        if i >= len(activities):
            break
        d = activities[i]
        s = slides[slide_idx]
        num_box, intro_box, sub_box, body_box = activity_box_map[i]
        set_lines(get_shape(s, num_box).text_frame, [d.get("activity_number", "")])
        set_lines(get_shape(s, intro_box).text_frame, [d.get("intro_text", "")])
        set_lines(get_shape(s, sub_box).text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, body_box).text_frame, [d.get("body", "")])

    if "mrs_gren_summary" in by_type:
        d = by_type["mrs_gren_summary"][0]
        s = slides[12]
        set_lines(get_shape(s, "TextBox 10").text_frame, [d.get("body", "")])

    if "quiz" in by_type:
        d = by_type["quiz"][0]
        s = slides[14]
        set_lines(get_shape(s, "TextBox 19").text_frame, [d.get("intro_text", "")])
        qs = d.get("questions", [])
        lines = [f"{i}. {q}" for i, q in enumerate(qs, 1)]
        set_lines(get_shape(s, "TextBox 21").text_frame, lines)

    if "matching_activity" in by_type:
        d = by_type["matching_activity"][0]
        s = slides[15]
        set_lines(get_shape(s, "TextBox 10").text_frame, [d.get("body", "")])

    if "fill_in_blank" in by_type:
        d = by_type["fill_in_blank"][0]
        s = slides[16]
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("sentences", "")])
        set_lines(get_shape(s, "TextBox 17").text_frame, ["  |  ".join(d.get("word_bank", []))])

    if "reflect" in by_type:
        d = by_type["reflect"][0]
        s = slides[17]
        set_lines(get_shape(s, "TextBox 19").text_frame, [d.get("intro_text", "")])
        set_lines(get_shape(s, "TextBox 21").text_frame, d.get("questions", []))

    if "unit_summary" in by_type:
        d = by_type["unit_summary"][0]
        s = slides[18]
        set_lines(get_shape(s, "TextBox 8").text_frame, [d.get("body", "")])

    # Slide 20 (Thank You) left as static template default.

    save_deck(prs, out_path)
