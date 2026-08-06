"""
Fill logic for the ELA-with-unit-intro variant.

This is the base ELA deck with 4 unit-level slides prepended: table of
contents, big idea/essential question, welcome message, and unit-wide
objectives. Everything else (per-section content + answer key) is
identical to the base ELA logic, just shifted 4 slides later.

USE THIS VARIANT ONLY FOR THE FIRST SECTION IN A NEW UNIT. Generating it
for every section in a unit would repeat the unit intro on every deck.
"""
from pptx import Presentation
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from fill_logic import load_fonts_from_template, save_deck, set_lines, get_shape, set_second_paragraph


def fill_deck_from_content(content: dict, template_path: str, out_path: str):
    load_fonts_from_template(template_path)
    by_type = {}
    for block in content["slides"]:
        by_type.setdefault(block["slide_type"], []).append(block["fields"])

    prs = Presentation(template_path)
    slides = list(prs.slides)

    # --- Slides 1-4: unit-level intro (new) ---
    if "unit_toc" in by_type:
        d = by_type["unit_toc"][0]
        s = slides[0]
        set_lines(get_shape(s, "TextBox 3").text_frame, [d.get("unit_title", "Table of Contents")])
        set_lines(get_shape(s, "TextBox 4").text_frame, d.get("sections", []))

    if "unit_framing" in by_type:
        d = by_type["unit_framing"][0]
        s = slides[1]
        title_line = f"{d.get('unit_number_label','')} — {d.get('unit_title','')}".strip(" —")
        set_lines(get_shape(s, "TextBox 3").text_frame, [title_line])
        set_lines(get_shape(s, "TextBox 4").text_frame,
                  [f"Big Idea: {d.get('big_idea','')}", "", f"Essential Question: {d.get('essential_question','')}"])

    if "unit_welcome" in by_type:
        d = by_type["unit_welcome"][0]
        s = slides[2]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Welcome!"])
        set_lines(get_shape(s, "TextBox 4").text_frame, [d.get("welcome_message", "")])

    if "unit_objectives" in by_type:
        d = by_type["unit_objectives"][0]
        s = slides[3]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["At the End of This Unit, I Will Be Able To..."])
        set_lines(get_shape(s, "TextBox 4").text_frame, d.get("objectives", []))

    # --- Slides 5 onward: identical to base ELA, shifted +4 ---
    OFFSET = 4

    steps = by_type.get("main_lesson_step", [])
    obj = by_type.get("objectives", [{}])[0] if by_type.get("objectives") else None
    s = slides[0 + OFFSET]
    if obj:
        set_lines(get_shape(s, "TextBox 3").text_frame, [obj.get("goal_statement", "")])
        outcomes_lines = ["By the end of this lesson, I will be able to:"] + [f"- {o}" for o in obj.get("outcomes", [])]
        tb4 = get_shape(s, "TextBox 4")
        set_lines(tb4.text_frame, outcomes_lines)
    if len(steps) > 0:
        set_second_paragraph(get_shape(s, "TextBox 5"), steps[0]["step_title"])
        set_lines(get_shape(s, "TextBox 6").text_frame, [steps[0]["step_body"]])
    if len(steps) > 1:
        set_second_paragraph(get_shape(s, "TextBox 7"), steps[1]["step_title"])
        set_lines(get_shape(s, "TextBox 8").text_frame, [steps[1]["step_body"]])

    if len(steps) > 2:
        s = slides[1 + OFFSET]
        set_second_paragraph(get_shape(s, "TextBox 4"), steps[2]["step_title"])
        set_lines(get_shape(s, "TextBox 5").text_frame, [steps[2]["step_body"]])

    if "bridge_back" in by_type:
        s = slides[2 + OFFSET]
        bb = by_type["bridge_back"][0]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Bridge Back"])
        set_lines(get_shape(s, "TextBox 4").text_frame, [bb["recap_text"]])

    if "vocab" in by_type:
        s = slides[3 + OFFSET]
        vocab = by_type["vocab"][0]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Vocab Vault"])
        lines = [f"{t['term']}: {t['definition']} (e.g., {t['example']})" for t in vocab["terms"]]
        set_lines(get_shape(s, "TextBox 4").text_frame, lines)

    if "mistake_spotter" in by_type:
        s = slides[4 + OFFSET]
        ms = by_type["mistake_spotter"][0]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Mistake Spotter"])
        lines = []
        for m in ms["mistakes"]:
            lines += [f"Mistake: {m['mistake']}", f"Fix: {m['fix']}", f"Revision: {m['revision']}", ""]
        set_lines(get_shape(s, "TextBox 4").text_frame, lines)

    if "pre_reading" in by_type and "poem_text" in by_type:
        s = slides[5 + OFFSET]
        pr = by_type["pre_reading"][0]
        poem = by_type["poem_text"][0]
        set_lines(get_shape(s, "TextBox 4").text_frame, [f'"{poem["title"]}"'])
        tb5 = get_shape(s, "TextBox 5")
        paras = list(tb5.text_frame.paragraphs)
        if len(paras) > 1 and paras[1].runs:
            paras[1].runs[0].text = pr["purpose"]
            for extra in paras[1].runs[1:]:
                extra.text = ""
        tb9_lines = ["Vocab Preview:"] + [f"{v['term']}: {v['definition']}" for v in pr["vocab_preview"]]
        set_lines(get_shape(s, "TextBox 9").text_frame, tb9_lines)
        tb10 = get_shape(s, "TextBox 10")
        paras = list(tb10.text_frame.paragraphs)
        if len(paras) > 1 and paras[1].runs:
            paras[1].runs[0].text = pr["world_reminder"]
        tb11 = get_shape(s, "TextBox 11")
        paras = list(tb11.text_frame.paragraphs)
        if len(paras) > 1 and paras[1].runs:
            paras[1].runs[0].text = pr["quick_prediction"]

        stanzas = poem["stanzas"]
        mid = len(stanzas) // 2 + len(stanzas) % 2
        set_lines(get_shape(slides[6 + OFFSET], "TextBox 5").text_frame, ["\n\n".join(stanzas[:mid])])
        set_lines(get_shape(slides[7 + OFFSET], "TextBox 5").text_frame, ["\n\n".join(stanzas[mid:])])

    if "comprehension_qa" in by_type:
        s = slides[8 + OFFSET]
        qa = by_type["comprehension_qa"][0]
        lines = []
        for q in qa["questions"]:
            lines += [q["question"], f"Answer: {q['answer']}", ""]
        set_lines(get_shape(s, "TextBox 5").text_frame, lines)

    mp = by_type.get("mini_practice", [])
    for i, s in enumerate(slides[9 + OFFSET:12 + OFFSET]):
        if i >= len(mp):
            break
        item = mp[i]
        tb4 = get_shape(s, "TextBox 4")
        set_lines(tb4.text_frame, [item["task"], "", item.get("content", "")])
        tb5 = get_shape(s, "TextBox 5")
        if tb5:
            set_lines(tb5.text_frame, [f"Answer: {item['answer']}"])

    if "check_understanding" in by_type:
        s = slides[12 + OFFSET]
        cu = by_type["check_understanding"][0]
        lines = [f"{i}. {q['question']}" for i, q in enumerate(cu["questions"], 1)]
        lines.append("")
        lines += [f"Answer: {q['answer']}" for q in cu["questions"]]
        set_lines(get_shape(s, "TextBox 5").text_frame, lines)

    if "portfolio_project" in by_type:
        pp = by_type["portfolio_project"][0]
        s = slides[13 + OFFSET]
        set_lines(get_shape(s, "TextBox 4").text_frame, [f"Project name: {pp['title']}"])
        set_lines(get_shape(s, "TextBox 5").text_frame, [f"Purpose: {pp['purpose']}"])
        s = slides[14 + OFFSET]
        lines = ["Steps:"] + [f"{i}. {step}" for i, step in enumerate(pp["steps"], 1)]
        set_lines(get_shape(s, "TextBox 4").text_frame, lines)
        s = slides[15 + OFFSET]
        set_lines(get_shape(s, "TextBox 5").text_frame, ["Example:", pp["example"]])

    if "closing_recap" in by_type:
        cr = by_type["closing_recap"][0]
        s = slides[17 + OFFSET]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Learning Checklist"])
        lines = [f"[ ] {c}" for c in cr["checklist"]]
        set_lines(get_shape(s, "TextBox 4").text_frame, lines)
        s = slides[18 + OFFSET]
        set_lines(get_shape(s, "TextBox 5").text_frame, cr["recap_points"])
        set_lines(get_shape(s, "TextBox 7").text_frame, [cr["reflect_prompt"]])

    answer_entries = by_type.get("answer_key_entry", [])
    for i, entry in enumerate(answer_entries[:6]):
        slide_idx = 19 + OFFSET + i
        if slide_idx >= len(slides):
            break
        s = slides[slide_idx]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Answer Key"])
        body_lines = [f"Question {entry.get('number', i+1)}: {entry['question']}", "", f"Answer: {entry['answer']}"]
        set_lines(get_shape(s, "TextBox 4").text_frame, body_lines)

    save_deck(prs, out_path)
