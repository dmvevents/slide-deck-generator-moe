"""
Fill logic for the Spanish template (Saludos y despedidas -- Greetings and
Farewells sample).

IMPORTANT: vocab_table slides use a 2-column layout where XML shape order
does NOT match visual left/right reading order. Box pairs below were
verified by actual (left, top) coordinates, not assumed from order --
this template genuinely differs from ELA/SS/History in that respect.

roleplay_dialogue is simplified to one formatted text block rather than
per-speech-bubble fields, to avoid a wrong speaker/line pairing bug.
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
    # slides[0] = table-of-contents -- untouched. Both blank cover slides
    # already removed from the template entirely.

    if "section_intro" in by_type:
        d = by_type["section_intro"][0]
        s = slides[1]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d["spanish_title"]])
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("section_label", "")])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d.get("english_title", "")])
        set_lines(get_shape(s, "TextBox 6").text_frame, [d.get("prompt_question", "")])
        set_lines(get_shape(s, "TextBox 7").text_frame, [d.get("context_note", "")])
        set_lines(get_shape(s, "TextBox 9").text_frame, [""])  # spare box, left blank if unused

    if "lesson_intro" in by_type:
        d = by_type["lesson_intro"][0]
        s = slides[2]
        set_lines(get_shape(s, "TextBox 4").text_frame, [d.get("spanish_header", "")])
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("english_header", "")])
        set_lines(get_shape(s, "TextBox 6").text_frame, [d["objective_text"]])
        set_lines(get_shape(s, "TextBox 7").text_frame, [d.get("cultural_note", "")])

    # Vocab tables: 3 occurrences (Greetings, Farewells, Titles), each on
    # its own slide with position-verified pairs (see docstring).
    vocab_tables = by_type.get("vocab_table", [])
    vocab_slide_pairs = [
        (3, [("TextBox 9", "TextBox 13"), ("TextBox 17", "TextBox 21"),
             ("TextBox 29", "TextBox 25"), ("TextBox 33", "TextBox 37")]),
        (4, [("TextBox 8", "TextBox 12"), ("TextBox 16", "TextBox 20"),
             ("TextBox 28", "TextBox 24"), ("TextBox 32", "TextBox 36"),
             ("TextBox 44", "TextBox 40"), ("TextBox 48", "TextBox 52")]),
        (5, [("TextBox 8", "TextBox 12"), ("TextBox 16", "TextBox 20"),
             ("TextBox 28", "TextBox 24"), ("TextBox 32", "TextBox 36"),
             ("TextBox 44", "TextBox 40")]),
    ]
    for i, (slide_idx, box_pairs) in enumerate(vocab_slide_pairs):
        if i >= len(vocab_tables):
            break
        d = vocab_tables[i]
        s = slides[slide_idx]
        set_lines(get_shape(s, "TextBox 7").text_frame,
                  [f"{d.get('spanish_label','')} {d.get('english_label','')}"])
        pairs = d.get("pairs", [])
        for j, (sp_box, en_box) in enumerate(box_pairs):
            if j < len(pairs):
                set_lines(get_shape(s, sp_box).text_frame, [pairs[j]["spanish"]])
                set_lines(get_shape(s, en_box).text_frame, [pairs[j]["english"]])

    expr_lists = by_type.get("expressions_list", [])
    if len(expr_lists) > 0:
        d = expr_lists[0]
        s = slides[6]
        lines = [f"{p['spanish']} — {p['english']}" for p in d.get("expressions", [])]
        set_lines(get_shape(s, "TextBox 3").text_frame, lines)
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("intro_text", "")])
    if len(expr_lists) > 1:
        d = expr_lists[1]
        s = slides[7]
        lines = [f"{p['spanish']} — {p['english']}" for p in d.get("expressions", [])]
        set_lines(get_shape(s, "TextBox 3").text_frame, lines)

    if "cultural_note" in by_type:
        d = by_type["cultural_note"][0]
        s = slides[8]
        set_lines(get_shape(s, "TextBox 2").text_frame, [d["body"]])
        set_lines(get_shape(s, "TextBox 3").text_frame, [d.get("label", "")])
        set_lines(get_shape(s, "TextBox 8").text_frame, [d.get("subtitle1", "")])
        set_lines(get_shape(s, "TextBox 9").text_frame, [d.get("subtitle2", "")])

    if "grammar_notes" in by_type:
        d = by_type["grammar_notes"][0]
        s = slides[9]
        notes = d.get("notes", [])
        boxes = ["TextBox 2", "TextBox 3", "TextBox 4"]
        for i in range(min(len(notes), 3)):
            n = notes[i]
            set_lines(get_shape(s, boxes[i]).text_frame, [f"{n['title']}\n{n['body']}"])

    dialogues = by_type.get("roleplay_dialogue", [])
    dialogue_slide_map = [
        (10, "TextBox 3", "TextBox 13", "TextBox 18", "TextBox 19"),
        (11, "TextBox 3", "TextBox 13", "TextBox 15", "TextBox 16"),
    ]
    for i, (slide_idx, intro_box, note_box, label_box, dialogue_box) in enumerate(dialogue_slide_map):
        if i >= len(dialogues):
            break
        d = dialogues[i]
        s = slides[slide_idx]
        set_lines(get_shape(s, intro_box).text_frame, [d.get("scenario_intro", "")])
        set_lines(get_shape(s, note_box).text_frame, [d.get("register_note", "")])
        set_lines(get_shape(s, label_box).text_frame, [d.get("section_label", "")])
        _fill_dialogue_rows(s, d.get("dialogue_text", ""),
                            exclude={intro_box, note_box, label_box})

    if "practice_choice" in by_type:
        d = by_type["practice_choice"][0]
        s = slides[12]
        set_lines(get_shape(s, "TextBox 8").text_frame, [d.get("intro_text", "")])
        set_lines(get_shape(s, "TextBox 3").text_frame, [d["question"]])

    if "speak_write_task" in by_type:
        d = by_type["speak_write_task"][0]
        s = slides[13]
        set_lines(get_shape(s, "TextBox 5").text_frame, [d.get("speak_instructions", "")])
        set_lines(get_shape(s, "TextBox 10").text_frame, [d.get("write_instructions", "")])

    if "culture_spotlight" in by_type:
        d = by_type["culture_spotlight"][0]
        s = slides[14]
        set_lines(get_shape(s, "TextBox 6").text_frame, [d["body"]])

    review_blocks = by_type.get("review_questions", [])
    review_slide_map = [(15, "TextBox 5"), (16, "TextBox 5")]
    for i, (slide_idx, box_name) in enumerate(review_slide_map):
        if i >= len(review_blocks):
            break
        d = review_blocks[i]
        s = slides[slide_idx]
        lines = [d.get("intro_text", "")] + list(d.get("questions", []))
        set_lines(get_shape(s, box_name).text_frame, lines)

    if "task_project" in by_type:
        d = by_type["task_project"][0]
        s = slides[17]
        set_lines(get_shape(s, "TextBox 6").text_frame, [d.get("label", "")])
        set_lines(get_shape(s, "TextBox 5").text_frame, [d["instructions"]])

    if "key_takeaways" in by_type:
        d = by_type["key_takeaways"][0]
        s = slides[18]
        set_lines(get_shape(s, "TextBox 3").text_frame, [d["body"]])

    if "learning_checklist" in by_type:
        d = by_type["learning_checklist"][0]
        s = slides[19]
        items = [f"[ ] {i}" for i in d.get("items", [])]
        set_lines(get_shape(s, "TextBox 4").text_frame, items)

    if "quick_recap_reflection" in by_type:
        d = by_type["quick_recap_reflection"][0]
        s = slides[20]
        set_lines(get_shape(s, "TextBox 10").text_frame, [d.get("recap_text", "")])
        set_lines(get_shape(s, "TextBox 11").text_frame, [d.get("reflection_question", "")])

    save_deck(prs, out_path)


import re as _re
from pptx.util import Emu as _Emu


def _fill_dialogue_rows(slide, dialogue_text, exclude=()):
    """The roleplay slides are per-bubble layouts: a narrow speaker-label
    box + a wide speech-bubble box per exchange row, pre-filled with
    example dialogue in the template. Discover the rows by coordinates
    (the same approach the vocab tables use) and place one parsed
    exchange per row. Extra template rows are blanked; extra dialogue
    lines are folded into the last bubble (the fitter shrinks them)."""
    cands = []
    for shp in slide.shapes:
        if not (shp.has_text_frame and shp.name.startswith("TextBox")):
            continue
        if shp.name in exclude:
            continue
        h = _Emu(shp.height).inches
        y = _Emu(shp.top).inches
        if 0.25 <= h <= 0.75 and y > 4.5:
            cands.append(shp)
    rows = {}
    for shp in cands:
        y = _Emu(shp.top).inches
        key = min(rows, key=lambda k: abs(k - y)) if rows else None
        if key is not None and abs(key - y) < 0.2:
            rows[key].append(shp)
        else:
            rows[y] = [shp]
    ordered = []
    for y in sorted(rows):
        row = sorted(rows[y], key=lambda s: s.left)
        label = row[0] if len(row) > 1 and _Emu(row[0].width).inches < 3.5 else None
        bubble = row[-1]
        ordered.append((label, bubble))

    lines = [l for l in (dialogue_text or "").split("\n") if l.strip()]
    for i, (label, bubble) in enumerate(ordered):
        if i < len(lines):
            chunk = lines[i]
            if i == len(ordered) - 1 and len(lines) > len(ordered):
                chunk = "\n".join(lines[i:])
            m = _re.match(r"\s*([^:]{1,40}):\s*(.*)", chunk, _re.S)
            speaker, speech = (m.group(1) + ":", m.group(2)) if m else ("", chunk)
            if label is not None:
                set_lines(label.text_frame, [speaker])
                set_lines(bubble.text_frame, [speech])
            else:
                set_lines(bubble.text_frame, [chunk])
        else:
            if label is not None:
                set_lines(label.text_frame, [""])
            set_lines(bubble.text_frame, [""])
