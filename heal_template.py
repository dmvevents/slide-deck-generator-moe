"""
Template geometry healer.

Some templates ship with text boxes that physically overlap -- most often
a two-box "split heading" (e.g. one box holds "MRS", the next holds
"GREN", both centered, boxes overlapping so the words print on top of each
other). No amount of text-fitting fixes this; the boxes themselves are
mis-placed. This tool detects overlapping text boxes in a TEMPLATE and
repairs them deterministically, so every deck generated from the healed
template is clean by construction.

Repair strategy, per overlapping pair on a slide:
  * SPLIT HEADING (both short, similar height, side by side, large font):
    treat as one heading -- left-align the first at its left edge, and
    place the second immediately after the first's ink, on the same
    baseline. This turns "MRS"+"GREN" overlapping into "MRS GREN".
  * STACKED (one clearly above the other): push the lower box down just
    enough to clear the upper box's real text.

Usage:
    python heal_template.py subjects/<subject>/template.pptx
    # writes template.pptx.healed and a report; use --inplace to overwrite
    # (a .bak is always kept)

Run the auditor afterwards to confirm.
"""
import shutil
import sys
from pathlib import Path

from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.util import Emu

from fit_text import FontRegistry, MEASURE_SCALE, _paragraph_segments

EMU_IN = 914400


def _ink_width_emu(tf, registry):
    widest = 0.0
    for p in tf.paragraphs:
        line = sum(registry.get(f, b, s).getlength(t) / MEASURE_SCALE
                   for t, s, f, b in _paragraph_segments(p))
        widest = max(widest, line)
    return int(widest * EMU / 72 * 72 / 72 * 12700)  # pt -> emu


def _pt_to_emu(pt):
    return int(pt * 12700)


def _ink_width_pt(tf, registry):
    widest = 0.0
    for p in tf.paragraphs:
        line = sum(registry.get(f, b, s).getlength(t) / MEASURE_SCALE
                   for t, s, f, b in _paragraph_segments(p))
        widest = max(widest, line)
    return widest


def _largest_size(tf):
    sizes = [s for p in tf.paragraphs for (_, s, _, _) in _paragraph_segments(p)]
    return max(sizes) if sizes else 0


def _rect(shp):
    return (shp.left or 0, shp.top or 0, shp.width or 0, shp.height or 0)


def _overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + by + bh - by) - max(ay, by))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    return ix, iy


def _looks_structured(text_shapes):
    """True if this slide has a repeated multi-box structure the healer
    must not touch: checklists (many checkbox glyphs), dialogue layouts
    (repeated 'Name:' speaker labels), grids of identical short tokens.
    These layouts encode their own alignment; nudging individual boxes
    breaks the pairing (checkbox<->item, speaker<->line)."""
    texts = [s.text_frame.text.strip() for s in text_shapes]
    # checkbox glyphs
    checkboxes = sum(1 for t in texts if t in ("☐", "□", "❑", "▢") or
                     (len(t) <= 2 and t and t[0] in "☐□❑▢"))
    if checkboxes >= 2:
        return True
    # speaker labels: short text ending in ':'
    speakers = sum(1 for t in texts if 0 < len(t) <= 24 and t.endswith(":"))
    if speakers >= 3:
        return True
    # grid of identical short tokens (decorative number/letter patterns)
    from collections import Counter
    short = [t for t in texts if 0 < len(t) <= 3]
    if short:
        common, cnt = Counter(short).most_common(1)[0]
        if cnt >= 4:
            return True
    return False


def heal_slide(slide, registry, log, max_fixes=6):
    text_shapes = [s for s in slide.shapes
                   if s.has_text_frame and s.text_frame.text.strip()]

    # Guardrail 1: leave structured layouts (checklists, dialogue, grids)
    # entirely alone -- they manage their own positioning.
    if _looks_structured(text_shapes):
        return 0

    changed = 0
    for i in range(len(text_shapes)):
        for j in range(i + 1, len(text_shapes)):
            # Guardrail 2: never make more than max_fixes edits on one slide;
            # a high count means the healer is misreading the layout.
            if changed >= max_fixes:
                return changed
            a, b = text_shapes[i], text_shapes[j]
            ra, rb = _rect(a), _rect(b)
            ix, iy = _overlap(ra, rb)
            if ix <= 0 or iy <= 0:
                continue
            size_a, size_b = _largest_size(a.text_frame), _largest_size(b.text_frame)

            # SPLIT HEADING: both large font, short text, roughly same row.
            # This is the safe, well-understood repair.
            same_row = abs(ra[1] - rb[1]) < _pt_to_emu(20)
            both_big = size_a >= 40 and size_b >= 40
            both_short = len(a.text_frame.text) <= 20 and len(b.text_frame.text) <= 20
            if same_row and both_big and both_short:
                left, right = (a, b) if ra[0] <= rb[0] else (b, a)
                lrect = _rect(left)
                left_ink = _ink_width_pt(left.text_frame, registry)
                _set_align(left, "l")
                _set_align(right, "l")
                gap = _pt_to_emu(size_a * 0.55)
                right.left = int(lrect[0] + _pt_to_emu(left_ink) + gap)
                right.top = lrect[1]
                right.height = lrect[3]
                log.append(f"    split-heading: '{left.text_frame.text.strip()}' + "
                           f"'{right.text_frame.text.strip()}' joined on one line")
                changed += 1
                continue

            # STACKED: only repair a genuine HEADING-over-content overlap --
            # the upper box is a big-font title/label and the lower box is
            # body text. This avoids shoving body paragraphs or list items
            # around (which is where the healer used to overreach).
            upper, lower = (a, b) if ra[1] <= rb[1] else (b, a)
            upper_size = _largest_size(upper.text_frame)
            lower_size = _largest_size(lower.text_frame)
            upper_is_heading = upper_size >= 32 and len(upper.text_frame.text) <= 40
            if not upper_is_heading:
                continue  # don't touch body-on-body; that's a template design issue
            urect = _rect(upper)
            from audit_layout import _text_height_pt
            uth = _text_height_pt(upper.text_frame,
                                  (upper.width or 0) / 12700, registry)
            new_top = urect[1] + _pt_to_emu(uth) + _pt_to_emu(8)
            if new_top > (lower.top or 0):
                lower.top = int(new_top)
                log.append(f"    stacked: pushed '{lower.text_frame.text.strip()[:20]}' "
                           f"down to clear heading '{upper.text_frame.text.strip()[:20]}'")
                changed += 1
    return changed


def _set_align(shp, algn):
    from pptx.enum.text import PP_ALIGN
    m = {"l": PP_ALIGN.LEFT, "ctr": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}
    for p in shp.text_frame.paragraphs:
        p.alignment = m[algn]


def heal_template(path, inplace=False):
    registry = FontRegistry.from_pptx(path)
    prs = Presentation(path)
    log = []
    total = 0
    for si, slide in enumerate(prs.slides, 1):
        n = heal_slide(slide, registry, log)
        if n:
            log.insert(len(log) - n if n <= len(log) else 0,
                       f"  slide {si}: {n} fix(es)")
        total += n
    if total:
        p = Path(path)
        bak = p.with_suffix(p.suffix + ".bak")
        if not bak.exists():
            shutil.copy(str(p), str(bak))
        out = str(p) if inplace else str(p) + ".healed"
        prs.save(out)
        print(f"{p.name}: {total} geometry fixes -> {Path(out).name}")
        for line in log:
            print(line)
    else:
        print(f"{Path(path).name}: no overlapping boxes found")
    return total


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    inplace = "--inplace" in sys.argv
    for path in args:
        heal_template(path, inplace=inplace)
