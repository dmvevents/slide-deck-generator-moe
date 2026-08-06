"""
Fill logic for the Math lesson template (Form 1, built from the Unit 1: Whole
Numbers workbook mockup, tall book-page format).

Slide sequence (this file, base template -- 8 slides, no unit intro):
  0 key_concepts | 1 vocabulary | 2 concept_compare | 3 concept_explain
  4 number_types | 5 examples | 6 practice | 7 history

Note: the source deck had every text box on SHAPE_TO_FIT_TEXT autofit, which
silently clips programmatically-inserted text. Fixed at the template level to
TEXT_TO_FIT_SHAPE (shrinks font to fit instead). `fill_lesson_core` is shared
with the `math_with_unit_intro` variant via an offset.
"""
import re
from pptx import Presentation
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from fill_logic import load_fonts_from_template, save_deck, set_lines, get_shape


def _set(slide, box, lines):
    sh = get_shape(slide, box)
    if sh is None:
        return
    if isinstance(lines, str):
        lines = [lines]
    set_lines(sh.text_frame, lines)


def _apply_unit_label(prs, by_type):
    """Every page carries a 'Unit N' label. Find a unit_label anywhere in the
    content and stamp it onto every matching box across all slides."""
    label = None
    for blocks in by_type.values():
        for fields in blocks:
            if fields.get("unit_label"):
                label = fields["unit_label"]
                break
        if label:
            break
    if not label:
        return
    for slide in prs.slides:
        def walk(shapes):
            for sh in shapes:
                if sh.shape_type == 6:
                    walk(sh.shapes); continue
                if sh.has_text_frame and re.fullmatch(r"Unit\s+\w+", sh.text_frame.text.strip()):
                    set_lines(sh.text_frame, [label])
        walk(slide.shapes)


def fill_lesson_core(slides, off, by_type):
    """Fill the 8 lesson slides starting at index `off`. Shared by the base
    template (off=0) and the unit-intro variant (off=3)."""

    # --- 0. Key Concepts ---
    if "key_concepts" in by_type:
        d = by_type["key_concepts"][0]
        s = slides[off + 0]
        if d.get("title"):
            _set(s, "TextBox 6", d["title"])
        if d.get("concepts"):
            _set(s, "TextBox 10", d["concepts"])

    # --- 1. Vocabulary & Symbols (3x3 grid) ---
    if "vocabulary" in by_type:
        d = by_type["vocabulary"][0]
        s = slides[off + 1]
        if d.get("title"):
            _set(s, "TextBox 57", d["title"])
        terms = d.get("terms", [])
        term_boxes = ["TextBox 60", "TextBox 61", "TextBox 62",
                      "TextBox 63", "TextBox 64", "TextBox 65",
                      "TextBox 66", "TextBox 67", "TextBox 68"]
        def_boxes = ["TextBox 69", "TextBox 70", "TextBox 71",
                     "TextBox 72", "TextBox 73", "TextBox 74",
                     "TextBox 75", "TextBox 76", "TextBox 77"]
        for i in range(min(len(terms), 9)):
            _set(s, term_boxes[i], terms[i].get("term", ""))
            _set(s, def_boxes[i], terms[i].get("definition", ""))

    # --- 2. Concept Compare (two stacked sub-concepts) ---
    if "concept_compare" in by_type:
        d = by_type["concept_compare"][0]
        s = slides[off + 2]
        if d.get("title"):
            _set(s, "TextBox 2", d["title"])
        if d.get("a_heading"):
            _set(s, "TextBox 7", d["a_heading"])
        _set(s, "TextBox 8", d.get("a_body", ""))
        if d.get("b_heading"):
            _set(s, "TextBox 9", d["b_heading"])
        _set(s, "TextBox 10", d.get("b_body", ""))

    # --- 3. Concept Explain (single concept, notes) ---
    if "concept_explain" in by_type:
        d = by_type["concept_explain"][0]
        s = slides[off + 3]
        if d.get("title"):
            _set(s, "TextBox 6", d["title"])
        _set(s, "TextBox 10", d.get("body", ""))

    # --- 4. Number Types (explanation + list) ---
    if "number_types" in by_type:
        d = by_type["number_types"][0]
        s = slides[off + 4]
        if d.get("title"):
            _set(s, "TextBox 19", d["title"])
        _set(s, "TextBox 11", d.get("left_body", ""))
        _set(s, "TextBox 15", d.get("right_body", ""))

    # --- 5. Examples (two worked examples) ---
    if "examples" in by_type:
        d = by_type["examples"][0]
        s = slides[off + 5]
        if d.get("title"):
            _set(s, "TextBox 6", d["title"])
        if d.get("a_heading"):
            _set(s, "TextBox 10", d["a_heading"])
        _set(s, "TextBox 11", d.get("a_body", ""))
        if d.get("b_heading"):
            _set(s, "TextBox 15", d["b_heading"])
        _set(s, "TextBox 16", d.get("b_body", ""))

    # --- 6. Practice Questions (up to 5) ---
    if "practice" in by_type:
        d = by_type["practice"][0]
        s = slides[off + 6]
        if d.get("title"):
            _set(s, "TextBox 3", d["title"])
        questions = d.get("questions", [])
        q_boxes = ["TextBox 20", "TextBox 16", "TextBox 37", "TextBox 33", "TextBox 47"]
        for i in range(min(len(questions), 5)):
            _set(s, q_boxes[i], f"{i + 1}.  {questions[i]}")

    # --- 7. History timeline (up to 6 entries) ---
    if "history" in by_type:
        d = by_type["history"][0]
        s = slides[off + 7]
        if d.get("title"):
            _set(s, "TextBox 3", d["title"])
        entries = d.get("entries", [])
        era_boxes = ["TextBox 10", "TextBox 15", "TextBox 20", "TextBox 25", "TextBox 30", "TextBox 35"]
        desc_boxes = ["TextBox 11", "TextBox 16", "TextBox 21", "TextBox 26", "TextBox 31", "TextBox 36"]
        for i in range(min(len(entries), 6)):
            _set(s, era_boxes[i], entries[i].get("era", ""))
            _set(s, desc_boxes[i], entries[i].get("description", ""))


def fill_deck_from_content(content: dict, template_path: str, out_path: str):
    load_fonts_from_template(template_path)
    by_type = {}
    for block in content["slides"]:
        by_type.setdefault(block["slide_type"], []).append(block["fields"])

    prs = Presentation(template_path)
    slides = list(prs.slides)
    fill_lesson_core(slides, 0, by_type)
    _apply_unit_label(prs, by_type)
    save_deck(prs, out_path)
