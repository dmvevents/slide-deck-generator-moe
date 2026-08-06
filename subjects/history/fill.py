"""
Fill logic for the History template (What is History? sample, Unit 1).
qa_pair appears twice in this deck (slides 11 and 14) -- handled as a list,
first occurrence fills the first slide, second fills the second.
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
        set_lines(get_shape(s, "TextBox 7").text_frame, [d["hook_story"]])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d["hook_question"]])

    if "prior_knowledge" in by_type:
        d = by_type["prior_knowledge"][0]
        s = slides[2]
        set_lines(get_shape(s, "TextBox 14").text_frame, [d["recap_text"]])

    if "objectives" in by_type:
        d = by_type["objectives"][0]
        s = slides[3]
        outcomes = d.get("outcomes", [])
        boxes = ["TextBox 10", "TextBox 11", "TextBox 12", "TextBox 16", "TextBox 17", "TextBox 18"]
        for i, box_name in enumerate(boxes):
            if i < len(outcomes):
                set_lines(get_shape(s, box_name).text_frame, [outcomes[i]])

    if "concept_intro" in by_type:
        d = by_type["concept_intro"][0]
        s = slides[4]
        set_lines(get_shape(s, "TextBox 5").text_frame, [d["title"]])
        set_lines(get_shape(s, "TextBox 6").text_frame, [d["body"]])

    if "concept_two_part" in by_type:
        d = by_type["concept_two_part"][0]
        s = slides[5]
        set_lines(get_shape(s, "TextBox 5").text_frame, [d["title"]])
        set_lines(get_shape(s, "TextBox 6").text_frame, [d["body1"]])
        set_lines(get_shape(s, "TextBox 7").text_frame, [d["body2"]])

    if "worked_example" in by_type:
        d = by_type["worked_example"][0]
        s = slides[6]
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("title", "")])
        set_lines(get_shape(s, "TextBox 17").text_frame, [d["scenario_intro"]])
        set_lines(get_shape(s, "TextBox 16").text_frame, [d["scenario_breakdown"]])
        set_lines(get_shape(s, "TextBox 14").text_frame, [d["explanation"]])

    if "personal_relevance" in by_type:
        d = by_type["personal_relevance"][0]
        s = slides[7]
        set_lines(get_shape(s, "TextBox 12").text_frame, [d["title"]])
        set_lines(get_shape(s, "TextBox 13").text_frame, [d["body"]])
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 14").text_frame, [d["personal_body"]])

    if "local_relevance" in by_type:
        d = by_type["local_relevance"][0]
        s = slides[8]
        set_lines(get_shape(s, "TextBox 11").text_frame, [d["title"]])
        set_lines(get_shape(s, "TextBox 12").text_frame, [d["body"]])
        set_lines(get_shape(s, "TextBox 13").text_frame, [d["example_body"]])
        set_lines(get_shape(s, "TextBox 14").text_frame, [d.get("example_caption", "")])

    if "reading_passage" in by_type:
        d = by_type["reading_passage"][0]
        s = slides[9]
        set_lines(get_shape(s, "TextBox 19").text_frame, [d["title"]])
        set_lines(get_shape(s, "TextBox 20").text_frame, [d["hook_sentence"]])
        set_lines(get_shape(s, "TextBox 21").text_frame, [d["body"]])
        set_lines(get_shape(s, "TextBox 22").text_frame, [d.get("fact_snippet", "")])

    qa_pairs = by_type.get("qa_pair", [])
    qa_slide_indices = [10, 13]  # slides 11 and 14 in 1-based original numbering
    for i, slide_idx in enumerate(qa_slide_indices):
        if i < len(qa_pairs):
            item = qa_pairs[i]
            s = slides[slide_idx]
            set_lines(get_shape(s, "TextBox 5").text_frame, [item["answer"]])
            set_lines(get_shape(s, "TextBox 7").text_frame, [item["question"]])

    if "evidence_discussion" in by_type:
        d = by_type["evidence_discussion"][0]
        s = slides[11]
        set_lines(get_shape(s, "TextBox 7").text_frame, [d["opening_scenario"]])
        set_lines(get_shape(s, "TextBox 9").text_frame, [d.get("subtitle1", "")])
        set_lines(get_shape(s, "TextBox 10").text_frame, [d["body1"]])
        set_lines(get_shape(s, "TextBox 11").text_frame, [d.get("subtitle2", "")])
        set_lines(get_shape(s, "TextBox 12").text_frame, [d["body2"]])

    if "skill_builder" in by_type:
        d = by_type["skill_builder"][0]
        s = slides[12]
        set_lines(get_shape(s, "TextBox 14").text_frame, [d.get("items_list", "")])
        set_lines(get_shape(s, "TextBox 16").text_frame, [d["instructions"]])
        set_lines(get_shape(s, "TextBox 17").text_frame, [d.get("task_label", "")])
        set_lines(get_shape(s, "TextBox 18").text_frame, [d["steps"]])
        set_lines(get_shape(s, "TextBox 19").text_frame, [d.get("closing_check", "")])

    if "vocabulary" in by_type:
        d = by_type["vocabulary"][0]
        s = slides[14]
        terms = d.get("terms", [])
        term_boxes = ["TextBox 5", "TextBox 7", "TextBox 9", "TextBox 11", "TextBox 13"]
        def_boxes = ["TextBox 6", "TextBox 8", "TextBox 10", "TextBox 12", "TextBox 14"]
        for i in range(min(len(terms), 5)):
            set_lines(get_shape(s, term_boxes[i]).text_frame, [f"{terms[i]['term']}:"])
            set_lines(get_shape(s, def_boxes[i]).text_frame, [terms[i]["definition"]])

    if "closing_recap" in by_type:
        d = by_type["closing_recap"][0]
        s = slides[15]
        takeaways = d.get("takeaways", [])
        boxes = ["TextBox 5", "TextBox 6"]
        for i, box_name in enumerate(boxes):
            if i < len(takeaways):
                set_lines(get_shape(s, box_name).text_frame, [takeaways[i]])
        set_lines(get_shape(s, "TextBox 13").text_frame, [d.get("reflection_prompt", "")])

    save_deck(prs, out_path)
