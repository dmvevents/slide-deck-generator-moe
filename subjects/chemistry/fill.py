"""
Fill logic for the Chemistry template (Atoms, Elements and Molecules
sample). Unlike most other subjects, this template's natural unit is a
WHOLE UNIT with 3 sub-sections bundled in (9.1/9.2/9.3 pattern), not a
single section -- see schema.json note.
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
        set_lines(get_shape(s, "TextBox 10").text_frame, [f"{d.get('unit_number','')} {d.get('title_line1','')}"])
        set_lines(get_shape(s, "TextBox 11").text_frame, [d.get("title_line2", "")])
        set_lines(get_shape(s, "TextBox 19").text_frame, [d.get("section_label", "")])
        set_lines(get_shape(s, "TextBox 20").text_frame, [d.get("hook_text", "")])

    if "unit_goal" in by_type:
        d = by_type["unit_goal"][0]
        s = slides[1]
        set_lines(get_shape(s, "TextBox 16").text_frame, [d.get("goal_statement", "")])
        set_lines(get_shape(s, "TextBox 18").text_frame, [d.get("journey_text", "")])

    if "objectives" in by_type:
        d = by_type["objectives"][0]
        s = slides[2]
        outcomes = d.get("outcomes", [])
        boxes = ["TextBox 21", "TextBox 22", "TextBox 23"]
        for i in range(min(len(outcomes), 3)):
            set_lines(get_shape(s, boxes[i]).text_frame, [outcomes[i]])

    if "bridge_back" in by_type:
        d = by_type["bridge_back"][0]
        s = slides[3]
        set_lines(get_shape(s, "TextBox 17").text_frame, [d.get("recap_text", "")])
        set_lines(get_shape(s, "TextBox 18").text_frame, [d.get("key_takeaways", "")])

    # Sub-section triplets: divider (slides 4,7,10) / content (5,8,11) / activity (6,9,12)
    dividers = by_type.get("subsection_divider", [])
    divider_slides = [4, 7, 10]
    divider_box_map = [
        ("TextBox 13", "TextBox 14", "TextBox 15"),  # 9.1 divider
        ("TextBox 12", "TextBox 13", "TextBox 14"),  # 9.2 divider
        ("TextBox 12", "TextBox 13", "TextBox 14"),  # 9.3 divider
    ]
    for i, slide_idx in enumerate(divider_slides):
        if i >= len(dividers):
            break
        d = dividers[i]
        s = slides[slide_idx]
        t1, t2, hook = divider_box_map[i]
        set_lines(get_shape(s, t1).text_frame, [f"{d.get('subsection_number','')} {d.get('title_line1','')}"])
        set_lines(get_shape(s, t2).text_frame, [d.get("title_line2", "")])
        set_lines(get_shape(s, hook).text_frame, [d.get("hook_text", "")])

    contents = by_type.get("subsection_content", [])
    content_slides = [5, 8, 11]
    content_box_map = [
        # (title1, title2, intro, key_facts_label, key_facts)
        ("TextBox 17", "TextBox 18", "TextBox 19", "TextBox 20", "TextBox 21"),
        ("TextBox 13", "TextBox 14", "TextBox 15", "TextBox 16", "TextBox 17"),
        ("TextBox 19", "TextBox 20", "TextBox 21", "TextBox 22", "TextBox 23"),
    ]
    for i, slide_idx in enumerate(content_slides):
        if i >= len(contents):
            break
        d = contents[i]
        s = slides[slide_idx]
        t1, t2, intro, kf_label, kf_body = content_box_map[i]
        set_lines(get_shape(s, t1).text_frame, [d.get("title_line1", "")])
        set_lines(get_shape(s, t2).text_frame, [d.get("title_line2", "")])
        set_lines(get_shape(s, intro).text_frame, [d.get("intro_text", "")])
        set_lines(get_shape(s, kf_label).text_frame, [d.get("key_facts_label", "")])
        set_lines(get_shape(s, kf_body).text_frame, d.get("key_facts", []))

    activities = by_type.get("activity", [])
    activity_slides = [6, 9, 12]
    activity_box_map = [
        ("TextBox 16", "TextBox 17", "TextBox 18", "TextBox 19"),  # 9.1 activity
        ("TextBox 15", "TextBox 16", "TextBox 17", "TextBox 18"),  # 9.2 activity
        ("TextBox 15", "TextBox 16", "TextBox 17", "TextBox 18"),  # 9.3 activity
    ]
    for i, slide_idx in enumerate(activity_slides):
        if i >= len(activities):
            break
        d = activities[i]
        s = slides[slide_idx]
        num_box, intro_box, title_box, body_box = activity_box_map[i]
        set_lines(get_shape(s, num_box).text_frame, [d.get("activity_number", "")])
        set_lines(get_shape(s, intro_box).text_frame, [d.get("intro_text", "")])
        set_lines(get_shape(s, title_box).text_frame, [d.get("task_title", "")])
        set_lines(get_shape(s, body_box).text_frame, [d.get("task_body", "")])

    if "interactive_section" in by_type:
        d = by_type["interactive_section"][0]
        s = slides[13]
        set_lines(get_shape(s, "TextBox 18").text_frame, [d.get("intro_text", "")])
        set_lines(get_shape(s, "TextBox 19").text_frame, [d.get("simulation_title", "")])
        set_lines(get_shape(s, "TextBox 21").text_frame, [d.get("simulation_body", "")])
        set_lines(get_shape(s, "TextBox 20").text_frame, [d.get("quiz_title", "")])
        set_lines(get_shape(s, "TextBox 22").text_frame, [d.get("quiz_body", "")])

    if "learning_checklist" in by_type:
        d = by_type["learning_checklist"][0]
        s = slides[14]
        set_lines(get_shape(s, "TextBox 20").text_frame, [d.get("unit_number", "")])
        items = d.get("items", [])
        boxes = ["TextBox 21", "TextBox 22", "TextBox 23"]
        for i in range(min(len(items), 3)):
            set_lines(get_shape(s, boxes[i]).text_frame, [items[i]])

    if "quick_recap" in by_type:
        d = by_type["quick_recap"][0]
        s = slides[15]
        set_lines(get_shape(s, "TextBox 26").text_frame, [d.get("unit_number", "")])
        labels = d.get("topic_labels", [])
        label_boxes = ["TextBox 22", "TextBox 23", "TextBox 24"]
        for i in range(min(len(labels), 3)):
            set_lines(get_shape(s, label_boxes[i]).text_frame, [labels[i]])
        points = d.get("points", [])
        point_boxes = ["TextBox 28", "TextBox 29", "TextBox 30"]
        for i in range(min(len(points), 3)):
            set_lines(get_shape(s, point_boxes[i]).text_frame, [points[i]])

    if "next_section_teaser" in by_type:
        d = by_type["next_section_teaser"][0]
        s = slides[16]
        set_lines(get_shape(s, "TextBox 14").text_frame, [d.get("body", "")])
        set_lines(get_shape(s, "TextBox 16").text_frame, [d.get("get_ready_body", "")])

    # Slide 18 (Thank You) left as static template default -- generic
    # closing boilerplate, no schema entry.

    save_deck(prs, out_path)
