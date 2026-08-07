"""Deterministic template linter for the two TEMPLATE_FLAWS classes the
geometry auditor does NOT catch:

  * OFF_CANVAS   -- a text box that sits partly/entirely outside the
                    20.0 x 11.25 in slide canvas (Flaw type B). audit_layout
                    only measures OVERFLOW/COLLISION *within* boxes, so a
                    button dragged to x=-71.7in is invisible to it.
  * SCAFFOLD_TEXT -- leftover template instruction/placeholder text that was
                    never removed (Flaw type C), e.g. "Insert Image / Video /
                    Simulation Here". If the generator doesn't fill that box,
                    the placeholder shows through.

This turns the static TEMPLATE_FLAWS.md prose into an executable check so a
template regression (a box dragged off-slide, a placeholder reintroduced) is
caught by CI instead of by eye. It reuses audit_layout's group-aware geometry
(`_abs_rect_pt`) rather than reimplementing the transform math.

Design judgment flaws (overlaps that need a designer to nudge, boxes that need
to be made taller) are intentionally OUT of scope -- those are reported by the
geometry auditor as COLLISION/OVERFLOW and fixed in PowerPoint by the design
team. This linter only flags the objectively-broken, no-judgment cases.

CLI:
    python lint_template.py subjects/spanish/template.pptx [more.pptx ...]
Exit code is the number of findings (0 = clean), so it drops into CI.
"""
from __future__ import annotations

import sys
from pathlib import Path

from pptx import Presentation
from pptx.oxml.ns import qn

from audit_layout import _abs_rect_pt, _iter_text_shapes

# Most templates in this repo are 20.0 x 11.25 in (16:9), but NOT all: the
# math / math_with_unit_intro templates are tall "book page" pages
# (20.0 x 23.375 in). Measuring a box against a hardcoded 11.25 in height
# therefore false-flags every box on the lower half of a math page as
# OFF_CANVAS. The canvas is read PER-DECK from the presentation's own
# slide_width/slide_height (see _canvas_pt), so the linter is correct for
# any page geometry. These constants remain only as the documented default.
CANVAS_W_IN = 20.0
CANVAS_H_IN = 11.25
PT_PER_IN = 72.0
EMU_PER_IN = 914400.0


def _canvas_pt(prs) -> tuple[float, float]:
    """Actual (width, height) of this deck's slides in points, read from the
    presentation rather than assumed, so non-16:9 templates (e.g. math's tall
    book page) are measured against their real edges."""
    return (prs.slide_width / EMU_PER_IN * PT_PER_IN,
            prs.slide_height / EMU_PER_IN * PT_PER_IN)

# A box is only flagged if it pokes out by more than this, so hairline
# rounding / intentional bleed doesn't trip the linter.
EDGE_TOLERANCE_PT = 2.0  # ~0.03 in

# Phrases that only ever appear as un-removed template scaffolding and are NOT
# a box the generator fills. IMPORTANT: judge SCAFFOLD_TEXT on the *composed*
# deck, not the raw template — many templates carry filler like "Lorem ipsum"
# in boxes that fill.py always overwrites (e.g. it/template slide 8), so those
# are legitimate fill-targets, not leaks. This list is deliberately limited to
# instruction text for boxes the generator does NOT fill (media-frame prompts),
# which therefore survive into the final deck (per TEMPLATE_FLAWS.md Flaw C).
# Real generated lesson content (e.g. ELA's "Draw or insert an image..." step
# text) must NOT be on this list.
SCAFFOLD_MARKERS = (
    "insert image / video / simulation here",
    "keep media inside this frame",
)


def _text_of(shp) -> str:
    try:
        return shp.text_frame.text
    except Exception:  # noqa: BLE001
        return ""


def lint_deck(pptx_path) -> list[dict]:
    """Return a list of findings (empty = clean). Never raises on a normal
    deck; a genuinely unreadable file will raise from Presentation()."""
    prs = Presentation(str(pptx_path))
    findings: list[dict] = []
    canvas_w_pt, canvas_h_pt = _canvas_pt(prs)
    canvas_w_in, canvas_h_in = canvas_w_pt / PT_PER_IN, canvas_h_pt / PT_PER_IN

    for si, slide in enumerate(prs.slides, start=1):
        for shp in _iter_text_shapes(slide.shapes):
            # --- OFF_CANVAS ---------------------------------------------
            rect = _abs_rect_pt(shp._element)
            if rect is not None:
                left, top, w, h = rect
                right, bottom = left + w, top + h
                off = []
                if left < -EDGE_TOLERANCE_PT:
                    off.append(f"left={left/PT_PER_IN:.1f}in")
                if top < -EDGE_TOLERANCE_PT:
                    off.append(f"top={top/PT_PER_IN:.1f}in")
                if right > canvas_w_pt + EDGE_TOLERANCE_PT:
                    off.append(f"right={right/PT_PER_IN:.1f}in>{canvas_w_in:g}")
                if bottom > canvas_h_pt + EDGE_TOLERANCE_PT:
                    off.append(f"bottom={bottom/PT_PER_IN:.1f}in>{canvas_h_in:g}")
                if off:
                    findings.append({
                        "slide": si, "type": "OFF_CANVAS", "box": shp.name,
                        "detail": ", ".join(off),
                        "text": _text_of(shp)[:40],
                    })

            # --- SCAFFOLD_TEXT ------------------------------------------
            low = _text_of(shp).strip().lower()
            for marker in SCAFFOLD_MARKERS:
                if marker in low:
                    findings.append({
                        "slide": si, "type": "SCAFFOLD_TEXT", "box": shp.name,
                        "detail": f"matched {marker!r}",
                        "text": _text_of(shp)[:60],
                    })
                    break

    return findings


def main(paths) -> int:
    total = 0
    for p in paths:
        try:
            findings = lint_deck(p)
        except Exception as e:  # noqa: BLE001
            print(f"{p}: ERROR reading deck: {e}")
            total += 1
            continue
        if not findings:
            print(f"{p}: clean")
            continue
        print(f"{p}: {len(findings)} finding(s)")
        for f in findings:
            print(f"  slide {f['slide']:>2} {f['type']:<13} {f['box']}: "
                  f"{f['detail']}  {f['text']!r}")
        total += len(findings)
    return total


if __name__ == "__main__":
    sys.exit(main([Path(a) for a in sys.argv[1:]]))
