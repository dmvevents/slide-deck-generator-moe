"""
Fill logic for the Social Studies template (Family/Belonging/Identity sample).

CONFIDENCE NOTE: Slide 11 (discussion_callouts) has some genuine ambiguity in
which text box pairs with which label -- the labels ("Beyond the Classroom",
"Evidence Corner", etc.) look like static recurring section headers rather
than per-lesson content, so this version leaves those labels untouched and
only fills the body text underneath. Flag if that's wrong.
"""
from pptx import Presentation
from pptx.util import Pt
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from fill_logic import load_fonts_from_template, save_deck, set_lines, get_shape, set_second_paragraph  # reuse shared helpers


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
        set_lines(get_shape(s, "TextBox 4").text_frame, [d["title"]])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d.get("unit_label", "")])
        set_lines(get_shape(s, "TextBox 9").text_frame, [d["intro_text"]])
        set_lines(get_shape(s, "TextBox 10").text_frame, d.get("objectives", []))

    if "step_into_story" in by_type:
        d = by_type["step_into_story"][0]
        s = slides[2]
        set_lines(get_shape(s, "TextBox 11").text_frame, [d["story_part1"]])
        set_lines(get_shape(s, "TextBox 12").text_frame, [d["story_part2"]])

    if "what_you_already_know" in by_type:
        d = by_type["what_you_already_know"][0]
        s = slides[3]
        set_lines(get_shape(s, "TextBox 7").text_frame, [d["recap_text"]])

    if "what_youll_discover" in by_type:
        d = by_type["what_youll_discover"][0]
        s = slides[4]
        outcomes = d.get("outcomes", [])
        half = len(outcomes) // 2 + len(outcomes) % 2
        set_lines(get_shape(s, "TextBox 7").text_frame, [d.get("intro_line", "")] + outcomes[:half])
        set_lines(get_shape(s, "TextBox 8").text_frame, outcomes[half:])

    if "explore_the_topic" in by_type:
        d = by_type["explore_the_topic"][0]
        s = slides[5]
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d["intro_text"]])
        set_lines(get_shape(s, "TextBox 11").text_frame, [d.get("key_term_callout", "")])
        paras = d.get("body_paragraphs", [])
        for i, box_name in enumerate(["TextBox 12", "TextBox 13", "TextBox 14", "TextBox 15"]):
            if i < len(paras):
                set_lines(get_shape(s, box_name).text_frame, [paras[i]])

    if "concept_block" in by_type:
        d = by_type["concept_block"][0]
        s = slides[6]
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d["intro_text"]])
        items = d.get("items", [])
        for i, box_name in enumerate(["TextBox 11", "TextBox 14", "TextBox 17"]):
            if i < len(items):
                item = items[i]
                set_lines(get_shape(s, box_name).text_frame, [f"{item['label']}\n{item['body']}"])

    if "concept_grid" in by_type:
        d = by_type["concept_grid"][0]
        s = slides[7]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d.get("title", "")])
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d["intro_text"]])
        set_lines(get_shape(s, "TextBox 9").text_frame, d.get("items", []))

    if "case_study" in by_type:
        d = by_type["case_study"][0]
        s = slides[8]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d.get("title", "")])
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d["scenario"]])
        # media placeholder box (Group 9 / TextBox 11) intentionally left as
        # template's own instructional text -- no schema field for real media yet.

    if "discussion_callouts" in by_type:
        d = by_type["discussion_callouts"][0]
        s = slides[9]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d.get("prompt_intro", "")])
        set_lines(get_shape(s, "TextBox 11").text_frame, [d.get("evidence_body", "")])
        set_lines(get_shape(s, "TextBox 15").text_frame, [d.get("local_context_body", "")])
        set_lines(get_shape(s, "TextBox 19").text_frame, [d.get("closing_question", "")])
        # Labels ("Beyond the Classroom", "Evidence Corner", etc.) left untouched --
        # treated as static recurring section scaffolding, not per-lesson content.

    if "skill_builder" in by_type:
        d = by_type["skill_builder"][0]
        s = slides[10]
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("subtitle", "")])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d["instructions"]])
        set_lines(get_shape(s, "TextBox 9").text_frame, d.get("scenarios", []))

    if "test_your_understanding" in by_type:
        d = by_type["test_your_understanding"][0]
        s = slides[11]
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("subtitle", "")])
        qs = d.get("questions", [])
        for i, box_name in enumerate(["TextBox 10", "TextBox 13", "TextBox 16"]):
            if i < len(qs):
                set_lines(get_shape(s, box_name).text_frame, [qs[i]])
        set_lines(get_shape(s, "TextBox 20").text_frame, [d.get("reminder", "")])

    if "check_your_responses" in by_type:
        d = by_type["check_your_responses"][0]
        s = slides[12]
        lines = [f"{a['number']}. {a['answer']}" for a in d.get("answers", [])]
        set_lines(get_shape(s, "TextBox 7").text_frame, lines)

    if "vocabulary" in by_type:
        d = by_type["vocabulary"][0]
        s = slides[13]
        terms = d.get("terms", [])
        term_boxes = ["TextBox 6", "TextBox 8", "TextBox 10", "TextBox 12",
                      "TextBox 15", "TextBox 17", "TextBox 19", "TextBox 21"]
        def_boxes = ["TextBox 7", "TextBox 9", "TextBox 11", "TextBox 13",
                     "TextBox 16", "TextBox 18", "TextBox 20", "TextBox 22"]
        for i in range(min(len(terms), 8)):
            set_lines(get_shape(s, term_boxes[i]).text_frame, [f"{terms[i]['term']}:"])
            set_lines(get_shape(s, def_boxes[i]).text_frame, [terms[i]["definition"]])

    if "closing_recap" in by_type:
        d = by_type["closing_recap"][0]
        s = slides[14]
        set_lines(get_shape(s, "TextBox 7").text_frame, [d.get("reflection_prompt", "")])
        set_lines(get_shape(s, "TextBox 11").text_frame, d.get("takeaways", []))

    save_deck(prs, out_path)
