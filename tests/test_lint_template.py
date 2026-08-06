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
# Documented Flaw B (off-canvas) — pin the exact known offenders
# --------------------------------------------------------------------------
def test_spanish_section_label_is_far_off_left_edge():
    # TEMPLATE_FLAWS.md: spanish slide 2 "SECTION 1.2" parked at x = -71.7 in.
    findings = lint_deck(SUBJ / "spanish" / "template.pptx")
    hit = [f for f in findings
           if f["type"] == "OFF_CANVAS" and "SECTION" in f["text"].upper()]
    assert hit, f"expected the stray SECTION 1.2 box; got {findings}"
    assert "left=-71" in hit[0]["detail"]


def test_physics_and_intsci_share_offslide_closing_button():
    # Both share a template family; slide 20 button extends to 21.7in > 20.0.
    for subject in ("physics", "integrated_science"):
        findings = lint_deck(SUBJ / subject / "template.pptx")
        off = [f for f in findings if f["type"] == "OFF_CANVAS" and f["slide"] == 20]
        assert off, f"{subject} slide 20 off-canvas button not detected"


def test_chemistry_has_two_offslide_buttons():
    findings = lint_deck(SUBJ / "chemistry" / "template.pptx")
    off = [f for f in findings if f["type"] == "OFF_CANVAS"]
    assert len(off) >= 2, f"expected chemistry's 2 off-slide buttons; got {off}"


# --------------------------------------------------------------------------
# Documented Flaw C (scaffold leak) — judged on the COMPOSED deck
# --------------------------------------------------------------------------
def test_social_studies_media_placeholder_leaks_into_composed_deck(tmp_path):
    content = json.loads(
        (ROOT / "examples" / "social_studies" / "example_content.json").read_text())
    fill = app.load_fill_module("social_studies")
    out = tmp_path / "ss.pptx"
    fill.fill_deck_from_content(
        content, str(SUBJ / "social_studies" / "template.pptx"), str(out))
    findings = lint_deck(out)
    scaffold = [f for f in findings if f["type"] == "SCAFFOLD_TEXT"]
    assert scaffold, "the 'Insert Image / Video / Simulation Here' leak was not caught"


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
