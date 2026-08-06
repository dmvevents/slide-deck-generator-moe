"""
Fill logic for the Geography template (Intro to Geography -> Regional
Integration, one continuous lesson).

KNOWN TEMPLATE BUG (not caused by this script, flagging for the design
team): the "Disaster Preparedness" label on the real-world-examples slide
is misspelled "Diaster Preparedness" in the source file. Left as-is since
it's treated as a static label -- worth fixing at the source.
"""
from pptx import Presentation
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from fill_logic import load_fonts_from_template, save_deck, set_lines, get_shape  # reuse shared helpers


def fill_deck_from_content(content: dict, template_path: str, out_path: str):
    load_fonts_from_template(template_path)
    by_type = {}
    for block in content["slides"]:
        by_type.setdefault(block["slide_type"], []).append(block["fields"])

    prs = Presentation(template_path)
    slides = list(prs.slides)
    # slides[0] = table-of-contents legend -- untouched. Cover slide removed
    # from the template entirely (design team handles the cover, not the generator).

    if "unit_intro" in by_type:
        d = by_type["unit_intro"][0]
        s = slides[1]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d.get("unit_label", "")])
        set_lines(get_shape(s, "TextBox 5").text_frame, [d["title"]])

    if "prior_knowledge" in by_type:
        d = by_type["prior_knowledge"][0]
        s = slides[2]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d["recap_text"]])
        set_lines(get_shape(s, "TextBox 11").text_frame, [d["investigate_scenario"]])
        set_lines(get_shape(s, "TextBox 20").text_frame, d.get("key_questions", []))

    if "objectives" in by_type:
        d = by_type["objectives"][0]
        s = slides[3]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d.get("intro_line", "")])
        outcomes = d.get("outcomes", [])
        boxes = ["TextBox 8", "TextBox 11", "TextBox 14", "TextBox 17", "TextBox 20"]
        for i, box_name in enumerate(boxes):
            if i < len(outcomes):
                set_lines(get_shape(s, box_name).text_frame, [outcomes[i]])

    if "concept_overview" in by_type:
        d = by_type["concept_overview"][0]
        s = slides[4]
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("intro_line", "")])
        set_lines(get_shape(s, "TextBox 6").text_frame, [d["title"]])
        set_lines(get_shape(s, "TextBox 7").text_frame, [d["body"]])
        set_lines(get_shape(s, "TextBox 8").text_frame, d.get("branch_names", []))

    if "concept_three_part" in by_type:
        d = by_type["concept_three_part"][0]
        s = slides[5]
        items = d.get("items", [])
        label_boxes = ["TextBox 16", "TextBox 18", "TextBox 20"]
        body_boxes = ["TextBox 17", "TextBox 19", "TextBox 21"]
        for i in range(min(len(items), 3)):
            set_lines(get_shape(s, label_boxes[i]).text_frame, [items[i]["label"]])
            set_lines(get_shape(s, body_boxes[i]).text_frame, [items[i]["body"]])

    if "modelled_thinking" in by_type:
        d = by_type["modelled_thinking"][0]
        s = slides[6]
        set_lines(get_shape(s, "TextBox 23").text_frame, [d.get("intro_text", "")])
        set_lines(get_shape(s, "TextBox 28").text_frame, [d.get("guiding_question", "")])
        set_lines(get_shape(s, "TextBox 24").text_frame, [d["step1"]])
        set_lines(get_shape(s, "TextBox 26").text_frame, [d["step2"]])
        set_lines(get_shape(s, "TextBox 27").text_frame, [d["step3"]])

    if "worked_example" in by_type:
        d = by_type["worked_example"][0]
        s = slides[7]
        set_lines(get_shape(s, "TextBox 29").text_frame, [d.get("scenario_intro", "")])
        facts = d.get("facts", [])
        fact_boxes = ["TextBox 25", "TextBox 27", "TextBox 28"]
        for i in range(min(len(facts), 3)):
            set_lines(get_shape(s, fact_boxes[i]).text_frame, [facts[i]])
        set_lines(get_shape(s, "TextBox 30").text_frame, [d.get("quiz_prompt", "")])

    if "reasons_grid" in by_type:
        d = by_type["reasons_grid"][0]
        s = slides[8]
        set_lines(get_shape(s, "TextBox 13").text_frame, [d.get("title", "")])
        reasons = d.get("reasons", [])
        boxes = ["TextBox 12", "TextBox 14", "TextBox 15", "TextBox 16"]
        for i in range(min(len(reasons), 4)):
            r = reasons[i]
            set_lines(get_shape(s, boxes[i]).text_frame, [f"{r['label']}: {r['body']}"])

    if "group_scenario" in by_type:
        d = by_type["group_scenario"][0]
        s = slides[9]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d.get("intro_text", "")])
        set_lines(get_shape(s, "TextBox 6").text_frame, [d.get("character_notes", "")])
        set_lines(get_shape(s, "TextBox 33").text_frame, [d["scenario_body"]])
        set_lines(get_shape(s, "TextBox 34").text_frame, [d.get("collaboration_point", "")])
        # "Boggy terrain" diagram callout left untouched -- part of the
        # illustrative map graphic, not per-lesson text content.

    if "connection_example" in by_type:
        d = by_type["connection_example"][0]
        s = slides[10]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d["example_body"]])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d.get("closing_line", "")])

    if "real_world_examples" in by_type:
        d = by_type["real_world_examples"][0]
        s = slides[11]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d.get("intro_text", "")])
        examples = d.get("examples", [])
        body_boxes = ["TextBox 6", "TextBox 12", "TextBox 16", "TextBox 20"]
        # Labels (Sports/Education/Culture/Disaster Preparedness) left static --
        # see module docstring re: the "Diaster" typo in the source template.
        for i in range(min(len(examples), 4)):
            set_lines(get_shape(s, body_boxes[i]).text_frame, [examples[i]["body"]])

    if "discussion_corner" in by_type:
        d = by_type["discussion_corner"][0]
        s = slides[12]
        set_lines(get_shape(s, "TextBox 7").text_frame, [d.get("scenario_reference", "")])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d["discussion_question"]])

    if "reflection_questions" in by_type:
        d = by_type["reflection_questions"][0]
        s = slides[13]
        qs = d.get("questions", [])
        boxes = ["TextBox 8", "TextBox 9"]
        for i in range(min(len(qs), 2)):
            set_lines(get_shape(s, boxes[i]).text_frame, [qs[i]])

    if "chapter_summary" in by_type:
        d = by_type["chapter_summary"][0]
        s = slides[14]
        points = d.get("points", [])
        boxes = ["TextBox 11", "TextBox 15", "TextBox 19", "TextBox 23"]
        for i in range(min(len(points), 4)):
            set_lines(get_shape(s, boxes[i]).text_frame, [points[i]])

    if "suggested_project" in by_type:
        d = by_type["suggested_project"][0]
        s = slides[15]
        set_lines(get_shape(s, "TextBox 9").text_frame, [d["instructions"]])
        set_lines(get_shape(s, "TextBox 12").text_frame, [d.get("project_title", "")])

    if "check_understanding" in by_type:
        d = by_type["check_understanding"][0]
        s = slides[16]
        set_lines(get_shape(s, "TextBox 13").text_frame, [d["question_stem"]])
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("options", "")])

    save_deck(prs, out_path)
