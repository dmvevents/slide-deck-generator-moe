"""Tests for lint_template.py — the off-canvas + scaffold-text linter that
covers the two TEMPLATE_FLAWS classes audit_layout does not (Flaw B, Flaw C).

$0, no-AI, no-network: runs against the committed template.pptx files (and one
composed deck) only. These pin the documented flaws as regression tripwires so a
box dragged off-slide, or a media-placeholder reintroduced, fails CI.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
from lint_template import lint_deck, CANVAS_W_IN, CANVAS_H_IN  # noqa: E402

SUBJ = ROOT / "subjects"


def _types(findings):
    out = {}
    for f in findings:
        out[f["type"]] = out.get(f["type"], 0) + 1
    return out


# --------------------------------------------------------------------------
# Clean templates must lint clean (the documented ✅ set, off-canvas-wise)
# --------------------------------------------------------------------------
@pytest.mark.parametrize("subject", ["ela", "history", "geography"])
def test_clean_templates_have_no_offcanvas(subject):
    findings = lint_deck(SUBJ / subject / "template.pptx")
    off = [f for f in findings if f["type"] == "OFF_CANVAS"]
    assert off == [], f"{subject} unexpectedly has off-canvas boxes: {off}"


# --------------------------------------------------------------------------
# Documented Flaw B (off-canvas) — FIXED in-template; these now guard that the
# once-off-canvas boxes stay on-canvas (regression tripwires for the fix).
# --------------------------------------------------------------------------
def test_spanish_section_label_is_on_canvas():
    # Was: spanish slide 2 "SECTION 1.2" parked at x = -71.7 in (71 in off left).
    # Now moved into the header band; must no longer be off-canvas.
    findings = lint_deck(SUBJ / "spanish" / "template.pptx")
    hit = [f for f in findings
           if f["type"] == "OFF_CANVAS" and "SECTION" in f["text"].upper()]
    assert hit == [], f"SECTION 1.2 box regressed off-canvas: {hit}"


def test_physics_and_intsci_closing_button_is_on_canvas():
    # Both share a template family; slide 20 "FOR" button was 1.7 in off the
    # right edge. Now moved on-canvas; slide 20 must have no off-canvas boxes.
    for subject in ("physics", "integrated_science"):
        findings = lint_deck(SUBJ / subject / "template.pptx")
        off = [f for f in findings if f["type"] == "OFF_CANVAS" and f["slide"] == 20]
        assert off == [], f"{subject} slide 20 off-canvas button regressed: {off}"


def test_chemistry_has_no_offslide_buttons():
    # Was: two off-slide buttons (slide 4 BACK to 24.4in, slide 17 to 22.5in).
    # Both moved on-canvas; the template must now be off-canvas clean.
    findings = lint_deck(SUBJ / "chemistry" / "template.pptx")
    off = [f for f in findings if f["type"] == "OFF_CANVAS"]
    assert off == [], f"chemistry off-slide buttons regressed: {off}"


# --------------------------------------------------------------------------
# Documented Flaw C (scaffold leak) — judged on the COMPOSED deck
# --------------------------------------------------------------------------
def test_social_studies_media_placeholder_no_longer_leaks(tmp_path):
    # Flaw C (social_studies slide 9 media-frame scaffold) was FIXED in commit
    # be346cc, which cleared the "Insert Image / Video / Simulation Here / Keep
    # media inside this frame" text from the template while keeping the box.
    # This is now a REGRESSION GUARD: the composed deck must stay scaffold-clean.
    # (The predecessor asserted the leak was still present; it was an inverted
    #  tripwire that correctly started failing once the leak was removed.)
    content = json.loads(
        (ROOT / "examples" / "social_studies" / "example_content.json").read_text())
    fill = app.load_fill_module("social_studies")
    out = tmp_path / "ss.pptx"
    fill.fill_deck_from_content(
        content, str(SUBJ / "social_studies" / "template.pptx"), str(out))
    scaffold = [f for f in lint_deck(out) if f["type"] == "SCAFFOLD_TEXT"]
    assert scaffold == [], (
        f"social_studies scaffold leak regressed (Flaw C reintroduced): {scaffold}")


def test_scaffold_detector_fires_on_a_media_placeholder(tmp_path):
    # Positive counterpart to the regression guard above: prove SCAFFOLD_TEXT
    # detection actually works, so the "no longer leaks" assertion can't pass
    # vacuously if the detector itself breaks. Builds a minimal deck carrying
    # the exact marker text and asserts lint_deck flags it.
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank layout
    tb = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1))
    tb.text_frame.text = ("Insert Image / Video / Simulation Here — "
                          "Keep media inside this frame")
    out = tmp_path / "marker.pptx"
    prs.save(str(out))
    scaffold = [f for f in lint_deck(out) if f["type"] == "SCAFFOLD_TEXT"]
    assert scaffold, "SCAFFOLD_TEXT detector failed to flag a known marker"
    assert scaffold[0]["box"] == "TextBox 1"


def test_it_lorem_ipsum_is_a_fill_target_not_a_leak(tmp_path):
    # Guard against false positives: it/template carries Lorem ipsum on slide 8,
    # but fill.py overwrites those boxes, so the COMPOSED deck must be scaffold-clean.
    content = json.loads(
        (ROOT / "examples" / "it" / "example_content.json").read_text())
    fill = app.load_fill_module("it")
    out = tmp_path / "it.pptx"
    fill.fill_deck_from_content(content, str(SUBJ / "it" / "template.pptx"), str(out))
    scaffold = [f for f in lint_deck(out) if f["type"] == "SCAFFOLD_TEXT"]
    assert scaffold == [], f"lorem-ipsum fill-targets wrongly flagged as leaks: {scaffold}"


def test_canvas_constants_match_documented_dimensions():
    assert (CANVAS_W_IN, CANVAS_H_IN) == (20.0, 11.25)


# --------------------------------------------------------------------------
# Dimension-aware canvas: math templates are tall "book pages" (20 x 23.375),
# NOT 16:9. The linter must measure each deck against its OWN slide size, so
# math's lower-half boxes are not false-flagged against a hardcoded 11.25 in.
# --------------------------------------------------------------------------
@pytest.mark.parametrize("subject", ["math", "math_with_unit_intro"])
def test_math_book_page_templates_lint_clean_on_their_own_canvas(subject):
    # Before the per-deck canvas fix these reported 51 / 97 spurious OFF_CANVAS
    # findings (every box below y=11.25 on the 23.375-in-tall page). They must
    # now be clean when measured against the real 20 x 23.375 canvas.
    findings = lint_deck(SUBJ / subject / "template.pptx")
    off = [f for f in findings if f["type"] == "OFF_CANVAS"]
    assert off == [], f"{subject} false-flagged against wrong canvas height: {off}"


@pytest.mark.parametrize("subject",
                         ["life_science", "life_science_with_unit_intro"])
def test_life_science_closing_and_header_boxes_on_canvas(subject):
    # Was: '& QUICK CHECKS' header (right=20.6) + 'FOR' closing word (right=21.7)
    # off the right edge. Both pulled on-canvas; template must be off-canvas clean.
    findings = lint_deck(SUBJ / subject / "template.pptx")
    off = [f for f in findings if f["type"] == "OFF_CANVAS"]
    assert off == [], f"{subject} off-canvas boxes regressed: {off}"
