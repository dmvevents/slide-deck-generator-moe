"""
Fill logic for the Life Science lesson template -- UNIT INTRO variant.

Identical lesson mapping to subjects/life_science/fill.py, but with 2 unit-level
slides prepended:
  0 unit_cover | 1 unit_toc | 2..12 = the 11 lesson slides (via offset=2)

Use this ONLY for the first lesson generated in a new unit.

NOTE: `fill_lesson_core` below is kept byte-for-byte in sync with
subjects/life_science/fill.py -- it is regenerated from that file, not hand-edited.
"""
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


def _del(slide, name):
    """Remove a top-level shape by name (used to clear unused TOC rows)."""
    for sh in list(slide.shapes):
        if sh.name == name:
            sh._element.getparent().remove(sh._element)
            return


def fill_lesson_core(slides, off, by_type):
    """Fill the 11 lesson slides starting at index `off`. Shared by both the
    base template (off=0) and the unit-intro variant (off=2)."""

    # --- 0. Objectives ---
    if "objectives" in by_type:
        d = by_type["objectives"][0]
        s = slides[off + 0]
        _set(s, "TextBox 12", d.get("goal_statement", ""))
        outcomes = d.get("outcomes", [])
        lines = ["By the end of this lesson, you will be able to:"] + [f"\u2022 {o}" for o in outcomes]
        _set(s, "TextBox 15", lines)

    # --- 1. Connect & Recall ---
    if "connect_recall" in by_type:
        d = by_type["connect_recall"][0]
        s = slides[off + 1]
        if d.get("subheading"):
            _set(s, "TextBox 26", d["subheading"])
        _set(s, "TextBox 24", d.get("recall_body", ""))

    # --- 2. Concept ("WHAT IS ___") ---
    if "concept" in by_type:
        d = by_type["concept"][0]
        s = slides[off + 2]
        _set(s, "TextBox 17", d.get("topic_word", ""))      # completes "WHAT IS ___"
        _set(s, "TextBox 18", d.get("definition", ""))
        _set(s, "TextBox 19", d.get("detail_heading", ""))
        _set(s, "TextBox 20", d.get("detail_body", ""))

    # --- 3. Key Points ("WHY ___ MATTERS") ---
    if "key_points" in by_type:
        d = by_type["key_points"][0]
        s = slides[off + 3]
        if d.get("heading"):
            _set(s, "TextBox 26", d["heading"])
        pts = d.get("points", [])
        # top-to-bottom order on the slide: TextBox 29, 27, 28
        for box, i in [("TextBox 29", 0), ("TextBox 27", 1), ("TextBox 28", 2)]:
            if i < len(pts):
                _set(s, box, pts[i])

    # --- 4. Comparison (A vs B table) ---
    if "comparison" in by_type:
        d = by_type["comparison"][0]
        s = slides[off + 4]
        if d.get("header_line1"):
            _set(s, "TextBox 26", d["header_line1"])
        if d.get("header_line2"):
            _set(s, "TextBox 27", d["header_line2"])
        _set(s, "TextBox 28", d.get("intro", ""))
        _set(s, "TextBox 14", d.get("col_a_label", ""))
        _set(s, "TextBox 29", d.get("col_b_label", ""))
        rows = d.get("rows", [])
        row_boxes = [
            ("TextBox 30", "TextBox 17", "TextBox 31"),
            ("TextBox 32", "TextBox 33", "TextBox 34"),
            ("TextBox 35", "TextBox 36", "TextBox 37"),
        ]
        for i, (fb, ab, bb) in enumerate(row_boxes):
            if i < len(rows):
                r = rows[i]
                _set(s, fb, r.get("feature", ""))
                _set(s, ab, r.get("a", ""))
                _set(s, bb, r.get("b", ""))
        if d.get("caption"):
            _set(s, "TextBox 38", d["caption"])

    # --- 5. Worked Example ---
    if "worked_example" in by_type:
        d = by_type["worked_example"][0]
        s = slides[off + 5]
        _set(s, "TextBox 14", d.get("example_body", ""))
        _set(s, "TextBox 17", d.get("misconception", ""))

    # --- 6. Investigation ---
    if "investigation" in by_type:
        d = by_type["investigation"][0]
        s = slides[off + 6]
        if d.get("title"):
            _set(s, "TextBox 17", d["title"])
        aim = d.get("aim", "")
        if aim:
            _set(s, "TextBox 33", aim if aim.lower().startswith("aim") else f"Aim: {aim}")
        if d.get("materials"):
            _set(s, "TextBox 35", d["materials"])
        steps = d.get("steps", [])
        step_boxes = [
            ("TextBox 19", "TextBox 20"),
            ("TextBox 22", "TextBox 23"),
            ("TextBox 25", "TextBox 26"),
            ("TextBox 28", "TextBox 29"),
            ("TextBox 31", "TextBox 32"),
        ]
        for i, (tb, bb) in enumerate(step_boxes):
            if i < len(steps):
                _set(s, tb, steps[i].get("step_title", ""))
                _set(s, bb, steps[i].get("step_body", ""))

    # --- 7. Results & Analysis (mostly a worksheet; relabel columns/prompts) ---
    if "results_analysis" in by_type:
        d = by_type["results_analysis"][0]
        s = slides[off + 7]
        if d.get("intro"):
            _set(s, "TextBox 9", d["intro"])
        cols = d.get("columns", [])
        for box, i in [("TextBox 17", 0), ("TextBox 18", 1), ("TextBox 19", 2)]:
            if i < len(cols):
                _set(s, box, cols[i])
        prompts = d.get("analysis_prompts", [])
        for box, i in [("TextBox 41", 0), ("TextBox 43", 1), ("TextBox 45", 2), ("TextBox 47", 3)]:
            if i < len(prompts):
                _set(s, box, prompts[i])

    # --- 8. Summary & Self-Review Checklist ---
    if "summary_checklist" in by_type:
        d = by_type["summary_checklist"][0]
        s = slides[off + 8]
        if d.get("definitions"):
            _set(s, "TextBox 13", d["definitions"])
        if d.get("quick_review"):
            _set(s, "TextBox 19", d["quick_review"])
        checklist = d.get("checklist", [])
        for box, i in [("TextBox 27", 0), ("TextBox 30", 1), ("TextBox 33", 2)]:
            if i < len(checklist):
                _set(s, box, checklist[i])

    # --- 9. Quiz (static launch slide; optional blurb) ---
    if "quiz" in by_type:
        d = by_type["quiz"][0]
        if d.get("blurb"):
            _set(slides[off + 9], "TextBox 16", d["blurb"])

    # --- 10. Thank You (static close; optional blurb) ---
    if "thank_you" in by_type:
        d = by_type["thank_you"][0]
        if d.get("blurb"):
            _set(slides[off + 10], "TextBox 20", d["blurb"])

# TOC rows in display order: (title_box, page_box, numtext_box, numpill_group)
_TOC_ROWS = [('TextBox 41', 'TextBox 40', 'TextBox 50', 'Group 48'), ('TextBox 39', 'TextBox 38', 'TextBox 53', 'Group 51'), ('TextBox 37', 'TextBox 36', 'TextBox 56', 'Group 54'), ('TextBox 35', 'TextBox 34', 'TextBox 59', 'Group 57'), ('TextBox 33', 'TextBox 32', 'TextBox 62', 'Group 60'), ('TextBox 31', 'TextBox 30', 'TextBox 65', 'Group 63'), ('TextBox 29', 'TextBox 28', 'TextBox 68', 'Group 66'), ('TextBox 27', 'TextBox 26', 'TextBox 71', 'Group 69'), ('TextBox 25', 'TextBox 24', 'TextBox 74', 'Group 72'), ('TextBox 23', 'TextBox 22', 'TextBox 77', 'Group 75'), ('TextBox 21', 'TextBox 20', 'TextBox 80', 'Group 78'), ('TextBox 19', 'TextBox 18', 'TextBox 83', 'Group 81'), ('TextBox 17', 'TextBox 16', 'TextBox 86', 'Group 84'), ('TextBox 15', 'TextBox 14', 'TextBox 89', 'Group 87'), ('TextBox 13', 'TextBox 12', 'TextBox 92', 'Group 90'), ('TextBox 11', 'TextBox 10', 'TextBox 95', 'Group 93'), ('TextBox 9', 'TextBox 8', 'TextBox 98', 'Group 96'), ('TextBox 7', 'TextBox 6', 'TextBox 101', 'Group 99'), ('TextBox 5', 'TextBox 4', 'TextBox 104', 'Group 102'), ('TextBox 3', 'TextBox 2', 'TextBox 107', 'Group 105')]


def _fill_unit_intro(slides, by_type):
    # --- 0. Unit cover ("LIFE SCIENCES" stays as the fixed subject label) ---
    if "unit_cover" in by_type:
        d = by_type["unit_cover"][0]
        s = slides[0]
        if d.get("unit_title"):
            _set(s, "TextBox 17", d["unit_title"])
        if d.get("unit_blurb"):
            _set(s, "TextBox 18", d["unit_blurb"])

    # --- 1. Table of Contents ---
    # Fill the section titles the model provided; page numbers can't be inferred
    # from a single lesson, so blank them. For rows with no section, delete the
    # whole row (title + page + number pill + number) so the slide doesn't show
    # empty decorative pills.
    if "unit_toc" in by_type:
        sections = by_type["unit_toc"][0].get("sections", [])
        s = slides[1]
        for i, (title_box, page_box, numtext_box, numpill) in enumerate(_TOC_ROWS):
            if i < len(sections):
                _set(s, title_box, sections[i])
                _set(s, page_box, "")          # page numbers left blank
            else:
                _del(s, title_box)
                _del(s, page_box)
                _del(s, numtext_box)
                _del(s, numpill)


def fill_deck_from_content(content: dict, template_path: str, out_path: str):
    load_fonts_from_template(template_path)
    by_type = {}
    for block in content["slides"]:
        by_type.setdefault(block["slide_type"], []).append(block["fields"])

    prs = Presentation(template_path)
    slides = list(prs.slides)
    _fill_unit_intro(slides, by_type)
    fill_lesson_core(slides, 2, by_type)   # 11 lesson slides start at index 2
    save_deck(prs, out_path)
