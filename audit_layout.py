"""
Deterministic layout auditor for generated decks.

Detects, WITHOUT rendering:
  1. OVERFLOW  -- a text frame whose measured text height exceeds its box
     (catches anything that bypassed the fitter, or mis-measured boxes)
  2. COLLISION -- two text-bearing boxes whose OCCUPIED text regions
     intersect on the slide (catches template geometry flaws: titles
     overlapping content, stacked labels colliding, etc.)

Usage:
    python audit_layout.py deck.pptx [deck2.pptx ...]

Exit code 0 = clean, 1 = findings. Prints a per-slide report and writes
<deck>.audit.json alongside each input for machine consumption. Wire this
into the batch pipeline as a hard gate: any deck with findings gets
flagged for review instead of shipped.

Note on intentional overlaps: some templates deliberately stack an
"answer reveal" box over a question (shown via click animation in
presentation mode). Those appear as collisions here. Add box-name pairs
to subjects/<subject>/audit_ignore.json as [["Box A","Box B"], ...] to
suppress known-intentional pairs.
"""
import json
import sys
from pathlib import Path

from pptx import Presentation
from pptx.oxml.ns import qn

from fit_text import (FontRegistry, _paragraph_segments, _para_spacing,
                      _para_line_spec, _wrapped_height, EMU_PER_PT)


def _abs_rect_pt(sp):
    """Absolute (left, top, w, h) in points for a shape element, applying
    every ancestor group's offset/child-offset/scale."""
    xfrm = sp.find(qn("p:spPr") + "/" + qn("a:xfrm"))
    if xfrm is None:
        return None
    off, ext = xfrm.find(qn("a:off")), xfrm.find(qn("a:ext"))
    if off is None or ext is None:
        return None
    x, y = int(off.get("x", 0)), int(off.get("y", 0))
    w, h = int(ext.get("cx", 0)), int(ext.get("cy", 0))

    node = sp.getparent()
    while node is not None and node.tag == qn("p:grpSp"):
        gx = node.find(qn("p:grpSpPr") + "/" + qn("a:xfrm"))
        if gx is not None:
            g_off = gx.find(qn("a:off"))
            g_ch_off = gx.find(qn("a:chOff"))
            g_ext = gx.find(qn("a:ext"))
            g_ch_ext = gx.find(qn("a:chExt"))
            if all(e is not None for e in (g_off, g_ch_off, g_ext, g_ch_ext)):
                sx = int(g_ext.get("cx")) / max(1, int(g_ch_ext.get("cx")))
                sy = int(g_ext.get("cy")) / max(1, int(g_ch_ext.get("cy")))
                x = int(g_off.get("x")) + (x - int(g_ch_off.get("x"))) * sx
                y = int(g_off.get("y")) + (y - int(g_ch_off.get("y"))) * sy
                w *= sx
                h *= sy
        node = node.getparent()
    return (x / EMU_PER_PT, y / EMU_PER_PT, w / EMU_PER_PT, h / EMU_PER_PT)


def _iter_text_shapes(shapes):
    for shp in shapes:
        if shp.shape_type == 6:  # group
            yield from _iter_text_shapes(shp.shapes)
        elif shp.has_text_frame and shp.text_frame.text.strip():
            yield shp


def _text_height_pt(tf, box_w_pt, registry):
    paras = list(tf.paragraphs)
    total = 0.0
    for p in paras:
        segs = _paragraph_segments(p)
        before, after = _para_spacing(p)
        h, _ = _wrapped_height(segs, 1.0, box_w_pt, registry,
                               _para_line_spec(p))
        total += h + before + after
    return total


def _text_ink_width_pt(tf, registry):
    """Widest single line's rendered width in points (the actual ink,
    not the box). Used to tell a genuinely overlapping title from two
    short centered words in wide boxes that merely share box rectangles."""
    from fit_text import _paragraph_segments, MEASURE_SCALE
    widest = 0.0
    for p in tf.paragraphs:
        segs = _paragraph_segments(p)
        line_w = 0.0
        for text, size_pt, family, bold in segs:
            font = registry.get(family, bold, size_pt)
            line_w += font.getlength(text) / MEASURE_SCALE
        widest = max(widest, line_w)
    return widest


def _occupied_rect(sp, tf, registry):
    """The region text actually occupies. Height = measured text height;
    width = actual ink width positioned by horizontal alignment inside the
    box (so a centered 3-letter word doesn't claim the whole 5-inch box).
    Both anchored within the declared box."""
    rect = _abs_rect_pt(sp)
    if rect is None:
        return None, None, None
    x, y, w, h = rect
    bodyPr = tf._txBody.find(qn("a:bodyPr"))
    anchor = bodyPr.get("anchor", "t") if bodyPr is not None else "t"
    th = min(_text_height_pt(tf, w, registry), h * 4)

    # horizontal: use real ink width, placed by paragraph alignment
    ink_w = min(w, _text_ink_width_pt(tf, registry)) or w
    algn = "l"
    for p in tf.paragraphs:
        if p.alignment is not None:
            algn = str(p.alignment).lower()
            break
    if "cent" in algn or algn == "2":
        tx = x + max(0, (w - ink_w) / 2)
    elif "right" in algn or algn == "3":
        tx = x + max(0, w - ink_w)
    else:
        tx = x
    tw = ink_w

    if anchor == "ctr":
        ty = y + max(0, (h - th) / 2)
    elif anchor == "b":
        ty = y + max(0, h - th)
    else:
        ty = y
    return (tx, ty, tw, th), (x, y, w, h), th


def _intersect(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    return ix * iy, iy


def audit_deck(pptx_path, ignore_pairs=None):
    ignore_pairs = {frozenset(p) for p in (ignore_pairs or [])}
    registry = FontRegistry.from_pptx(pptx_path)
    prs = Presentation(pptx_path)
    findings = []
    for si, slide in enumerate(prs.slides, 1):
        boxes = []
        for shp in _iter_text_shapes(slide.shapes):
            occ, box, th = _occupied_rect(shp._element, shp.text_frame, registry)
            if occ is None:
                continue
            boxes.append((shp.name, occ, box, th))
            # overflow: measured text taller than declared box (2% grace)
            if th > box[3] * 1.02 + 2:
                findings.append({
                    "slide": si, "type": "OVERFLOW", "box": shp.name,
                    "box_h_pt": round(box[3], 1), "text_h_pt": round(th, 1),
                    "excess_pt": round(th - box[3], 1)})
        # pairwise collisions between occupied text regions
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                (na, occa, _, _), (nb, occb, _, _) = boxes[i], boxes[j]
                if frozenset((na, nb)) in ignore_pairs:
                    continue
                area, iy = _intersect(occa, occb)
                # require meaningful vertical intrusion (> 6pt) and area
                if iy > 6 and area > 400:
                    findings.append({
                        "slide": si, "type": "COLLISION",
                        "boxes": [na, nb],
                        "overlap_v_pt": round(iy, 1),
                        "overlap_area": round(area)})
    return findings


def main(paths):
    any_findings = False
    for p in paths:
        p = Path(p)
        ignore = []
        ig_file = p.parent / "audit_ignore.json"
        if ig_file.exists():
            ignore = json.loads(ig_file.read_text())
        findings = audit_deck(str(p), ignore)
        out = p.with_suffix(".audit.json")
        out.write_text(json.dumps(findings, indent=2))
        status = "CLEAN" if not findings else f"{len(findings)} FINDINGS"
        print(f"{p.name}: {status}")
        for f in findings[:40]:
            print("  ", f)
        any_findings = any_findings or bool(findings)
    return 1 if any_findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
