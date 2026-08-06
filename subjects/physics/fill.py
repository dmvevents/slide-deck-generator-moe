"""
Fill logic for the Physics template (Forces and Energy / Newton's Laws
sample).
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
        set_lines(get_shape(s, "TextBox 16").text_frame, [d.get("title", "")])
        set_lines(get_shape(s, "TextBox 17").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 18").text_frame, [d.get("hook_text", "")])

    if "unit_goal" in by_type:
        d = by_type["unit_goal"][0]
        s = slides[1]
        set_lines(get_shape(s, "TextBox 16").text_frame, [d.get("goal_statement", "")])
        set_lines(get_shape(s, "TextBox 20").text_frame, [d.get("journey_text", "")])

    if "key_vocabulary" in by_type:
        d = by_type["key_vocabulary"][0]
        s = slides[2]
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("intro_text", "")])
        lines = [f"{t['term']} - {t['definition']}" for t in d.get("terms", [])]
        set_lines(get_shape(s, "TextBox 8").text_frame, lines)

    if "bridge_back" in by_type:
        d = by_type["bridge_back"][0]
        s = slides[3]
        set_lines(get_shape(s, "TextBox 18").text_frame, [d.get("intro_text", "")])
        set_lines(get_shape(s, "TextBox 20").text_frame, [d.get("recap_text", "")])

    if "concept_intro" in by_type:
        d = by_type["concept_intro"][0]
        s = slides[4]
        set_lines(get_shape(s, "TextBox 8").text_frame, [d.get("title_line1", "")])
        set_lines(get_shape(s, "TextBox 9").text_frame, [d.get("title_line2", "")])
        set_lines(get_shape(s, "TextBox 10").text_frame, [d.get("body", "")])

    sidebars = by_type.get("concept_with_sidebar", [])
    sidebar_slides = [5, 9, 10]
    sidebar_box_map = [
        ("TextBox 13", "TextBox 14", "TextBox 15", "TextBox 16", "TextBox 17"),  # Types of Forces
        ("TextBox 17", "TextBox 18", "TextBox 19", "TextBox 20", "TextBox 21"),  # Gravity & Weight
        ("TextBox 14", "TextBox 15", "TextBox 16", "TextBox 17", "TextBox 18"),  # Friction & Resistance
    ]
    for i, slide_idx in enumerate(sidebar_slides):
        if i >= len(sidebars):
            break
        d = sidebars[i]
        s = slides[slide_idx]
        t1, t2, body, sb_label, sb_body = sidebar_box_map[i]
        set_lines(get_shape(s, t1).text_frame, [d.get("title_line1", "")])
        set_lines(get_shape(s, t2).text_frame, [d.get("title_line2", "")])
        set_lines(get_shape(s, body).text_frame, [d.get("body", "")])
        set_lines(get_shape(s, sb_label).text_frame, [d.get("sidebar_label", "")])
        set_lines(get_shape(s, sb_body).text_frame, [d.get("sidebar_body", "")])

    laws = by_type.get("newtons_law", [])
    law_slides = [6, 7, 8]
    # (title1, title2, body, key_facts_label_or_None, key_facts_body_or_None)
    law_box_map = [
        ("TextBox 12", "TextBox 13", "TextBox 14", "TextBox 15", "TextBox 16"),
        ("TextBox 8", "TextBox 9", "TextBox 10", None, None),  # 2nd law has no facts box
        ("TextBox 14", "TextBox 15", "TextBox 16", "TextBox 17", "TextBox 18"),
    ]
    for i, slide_idx in enumerate(law_slides):
        if i >= len(laws):
            break
        d = laws[i]
        s = slides[slide_idx]
        t1, t2, body, kf_label, kf_body = law_box_map[i]
        set_lines(get_shape(s, t1).text_frame, ["NEWTON'S"])
        set_lines(get_shape(s, t2).text_frame, [f"{d.get('law_number_word','')} LAW"])
        set_lines(get_shape(s, body).text_frame, [d.get("body", "")])
        if kf_label and d.get("key_facts_label"):
            set_lines(get_shape(s, kf_label).text_frame, [d["key_facts_label"]])
        if kf_body and d.get("key_facts_body"):
            set_lines(get_shape(s, kf_body).text_frame, [d["key_facts_body"]])

    activities = by_type.get("activity", [])
    activity_slides = [11, 13]
    activity_box_map = [
        ("TextBox 17", "TextBox 18", "TextBox 19", "TextBox 20"),
        ("TextBox 15", "TextBox 16", "TextBox 17", "TextBox 18"),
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
        set_lines(get_shape(s, body_box).text_frame, [d.get("body_list", "")])

    if "summary_block" in by_type:
        d = by_type["summary_block"][0]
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
        set_lines(get_shape(s, "TextBox 16").text_frame, [d.get("sentences", "")])
        set_lines(get_shape(s, "TextBox 18").text_frame, ["  |  ".join(d.get("word_bank", []))])

    if "reflect" in by_type:
        d = by_type["reflect"][0]
        s = slides[17]
        set_lines(get_shape(s, "TextBox 19").text_frame, [d.get("intro_text", "")])
        qs = d.get("questions", [])
        set_lines(get_shape(s, "TextBox 21").text_frame, qs)

    if "unit_summary" in by_type:
        d = by_type["unit_summary"][0]
        s = slides[18]
        set_lines(get_shape(s, "TextBox 8").text_frame, [d.get("body", "")])

    # Slide 20 (Thank You) left as static template default.

    save_deck(prs, out_path)
