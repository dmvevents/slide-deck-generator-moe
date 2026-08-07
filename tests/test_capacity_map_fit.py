"""Deterministic ($0, no-AI, no-network) regression tests for the capacity-map
copy-trim step (validate_and_fix.py) — the stage between generate and compose
that shortens any scalar field measured to exceed its REAL box capacity.

Two things are pinned here:

  1. Composing content that already fits must be FULLY $0 — validate_and_fix
     must NOT instantiate a model provider (no key, no anthropic import) when
     nothing needs rewriting. This guards the lazy-provider fix; a regression
     to eager `get_provider()` would make every offline compose require a key.

  2. When a scalar field DOES exceed its box, the map trims it via one targeted
     rewrite and the composed deck no longer overflows that mapped box. Proven
     on MATH concept_compare.a_body / .b_body — the exact fields TEMPLATE_FLAWS.md
     documented as the floor-bound overflow — using the REAL over-limit text
     lifted verbatim from examples/math/example_output.pptx (162 / 148 chars).
     A deterministic truncating StubClient stands in for the LLM, so there is
     zero spend while the real measure->trim->compose path is exercised.

Run:  .venv/bin/python -m pytest tests/test_capacity_map_fit.py -q
"""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
import validate_and_fix as vf  # noqa: E402
from slide_geometry_gate import _real_findings  # noqa: E402

SUBJ = ROOT / "subjects"
MATH_TMPL = SUBJ / "math" / "template.pptx"
MATH_MAP = json.loads((SUBJ / "math" / "field_capacity_map.json").read_text())


class _TruncStub:
    """Stand-in for the LLM rewrite call. Parses the "under N characters" target
    out of the prompt and hard-truncates — deterministic, offline, $0. Exercises
    the real rewrite_to_fit -> generate_one contract without a provider."""
    name = "stub-truncate"

    def generate_one(self, system, prompt):
        n = int(re.search(r"under (\d+) characters", prompt).group(1))
        body = prompt.split("\n\n", 1)[1]
        return body[:n].rstrip()


# REAL over-limit text, lifted verbatim from examples/math/example_output.pptx
# slide 3 (concept_compare). a_body=162 chars, b_body=148 chars.
_A_BODY = ("An even number is divisible by 2 with no remainder. You can share an "
           "even number of items equally between two people. Even numbers always "
           "end in 0, 2, 4, 6, or 8.")
_B_BODY = ("An odd number leaves a remainder of 1 when divided by 2. You cannot "
           "share it equally between two people. Odd numbers always end in 1, 3, "
           "5, 7, or 9.")


def _math_content(a_body, b_body):
    """Minimal schema-faithful math deck (all 8 slide types) with the two
    concept_compare bodies parameterised so tests can feed fitting or
    over-limit text."""
    return {"slides": [
        {"slide_type": "key_concepts", "fields": {
            "unit_label": "Unit 1", "title": "Number Concepts",
            "concepts": ["Integers are whole numbers", "Factors divide exactly",
                         "Multiples are products"]}},
        {"slide_type": "vocabulary", "fields": {
            "title": "Key Vocabulary",
            "terms": [{"term": "Even", "definition": "Divisible by two"},
                      {"term": "Odd", "definition": "Not divisible by two"}]}},
        {"slide_type": "concept_compare", "fields": {
            "title": "Even and Odd Numbers",
            "a_heading": "Even Numbers", "a_body": a_body,
            "b_heading": "Odd Numbers", "b_body": b_body}},
        {"slide_type": "concept_explain", "fields": {
            "title": "Divisibility",
            "body": "A number is even when it divides by two exactly."}},
        {"slide_type": "number_types", "fields": {
            "title": "Number Types",
            "left_body": "Even numbers.", "right_body": "Odd numbers."}},
        {"slide_type": "examples", "fields": {
            "title": "Examples", "a_heading": "A", "a_body": "6 is even.",
            "b_heading": "B", "b_body": "7 is odd."}},
        {"slide_type": "practice", "fields": {
            "title": "Practice", "questions": ["Is 8 even?", "Is 5 odd?"]}},
        {"slide_type": "history", "fields": {
            "title": "History",
            "entries": [{"era": "300 BC",
                         "description": "Euclid studied number theory"}]}},
    ]}


def _mapped_limit(slide_type, field, content):
    """Measure the real box capacity for one mapped field, exactly as
    validate_and_fix does (neighbour-aware vertical margin)."""
    from pptx import Presentation
    from box_capacity import get_box_capacity, find_close_neighbors

    entry = MATH_MAP[f"{slide_type}.{field}"]
    prs = Presentation(str(MATH_TMPL))
    slide = list(prs.slides)[entry["slide_index"]]
    shape = next(s for s in slide.shapes if s.name == entry["box_name"])
    nb = find_close_neighbors(slide, shape)
    margin = 0.3 - min((g for _, g in nb), default=0.3) if nb else 0.0
    return get_box_capacity(shape, vertical_margin_in=max(0.0, margin))["max_chars_at_current_font"]


# --------------------------------------------------------------------------
# 1. Fitting content composes with ZERO provider instantiation ($0, no key)
# --------------------------------------------------------------------------
def test_fitting_content_never_instantiates_a_provider(monkeypatch):
    # Trip-wire: if validate_and_fix regresses to eager get_provider(), this
    # raises and fails loudly. Fitting content must need no rewrite at all.
    import providers

    def _boom():
        raise AssertionError("get_provider() called for content that already fits")

    monkeypatch.setattr(providers, "get_provider", _boom)

    content = _math_content("Even numbers end in 0, 2, 4, 6, 8.",
                            "Odd numbers end in 1, 3, 5, 7, 9.")
    fixed = vf.validate_and_fix(content, str(MATH_TMPL), MATH_MAP, client=None)
    # untouched (already within limits) and no manual-review flag
    assert fixed["slides"][2]["fields"]["a_body"] == "Even numbers end in 0, 2, 4, 6, 8."
    assert "_flagged_for_manual_review" not in fixed


# --------------------------------------------------------------------------
# 2. Over-limit scalar gets trimmed by the map, and the composed deck no
#    longer overflows that mapped box — proven on the documented math case.
# --------------------------------------------------------------------------
def test_math_concept_compare_overflow_clears_via_map_trim(tmp_path):
    a_limit = _mapped_limit("concept_compare", "a_body", None)
    b_limit = _mapped_limit("concept_compare", "b_body", None)
    # sanity: the real committed text is genuinely over the measured limit
    assert len(_A_BODY) > a_limit, (len(_A_BODY), a_limit)

    content = _math_content(_A_BODY, _B_BODY)
    fixed = vf.validate_and_fix(content, str(MATH_TMPL), MATH_MAP,
                                client=_TruncStub())

    a_out = fixed["slides"][2]["fields"]["a_body"]
    b_out = fixed["slides"][2]["fields"]["b_body"]
    assert len(a_out) <= a_limit, (len(a_out), a_limit)
    assert len(b_out) <= b_limit, (len(b_out), b_limit)
    assert "_flagged_for_manual_review" not in fixed, fixed.get("_flagged_for_manual_review")

    # Compose the trimmed content and confirm the two mapped concept_compare
    # boxes (slide 3 TextBox 8 / 10) do not overflow.
    out = tmp_path / "math_trimmed.pptx"
    app.load_fill_module("math").fill_deck_from_content(
        fixed, str(MATH_TMPL), str(out))
    overflows, _real, _noise = _real_findings(str(out))
    cc = [f for f in overflows
          if f["slide"] == 3 and f.get("box") in ("TextBox 8", "TextBox 10")]
    assert cc == [], f"concept_compare boxes still overflow after trim: {cc}"


# --------------------------------------------------------------------------
# 3. The truncating stub actually drives the rewrite contract (guards against
#    the test passing vacuously if generate_one were never called).
# --------------------------------------------------------------------------
def test_stub_rewrite_contract_is_exercised():
    calls = []

    class Recorder(_TruncStub):
        def generate_one(self, system, prompt):
            calls.append(prompt)
            return super().generate_one(system, prompt)

    content = _math_content(_A_BODY, _B_BODY)
    vf.validate_and_fix(content, str(MATH_TMPL), MATH_MAP, client=Recorder())
    assert calls, "rewrite path never invoked for over-limit content"
    assert all("under" in p and "characters" in p for p in calls)
