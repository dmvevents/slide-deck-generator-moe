#!/usr/bin/env python3
"""Repair OVERFLOW (and the collisions it causes) on a composed deck by re-fitting
every box whose text is taller than its declared frame.

Root cause of the overlaps the geometry gate finds: a title/body run is authored at a
fixed point size that renders taller than its box, so the text spills into the box
below (e.g. social_studies slide 9: "Inquiry and Exploration" at 48pt renders 115pt in
a 63pt box and lands on "Trait Sorter"). fit_text.fit_text_frame is the deterministic
cure — it first tries to GROW the box downward into free space, then SHRINKS toward the
box's role floor (never below 22pt body), stripping autofit so viewers can't second-guess
the size. On slide 9 that dropped 48pt -> 47.5pt and cleared BOTH the overflow and the
collision.

This is the SURGICAL counterpart to heal_template.py: heal_template *relocates*
neighbours (which can cascade new collisions and leaves the overflow intact); this
*fits the text*, attacking the cause.

$0: pure geometry, no model calls. Writes a NEW file (never mutates the input in place
unless --inplace) and re-audits, so you always see before/after evidence.

Usage:
    python fit_overflow.py deck.pptx --out fixed.pptx        # fit only overflowing boxes
    python fit_overflow.py deck.pptx --inplace               # overwrite (use in a copy dir)
    python fit_overflow.py deck.pptx --out fixed.pptx --all  # fit every text box, not just overflows
"""
from __future__ import annotations

import argparse
import sys

from pptx import Presentation

import audit_layout
import fit_text


def _overflow_boxes_by_slide(pptx_path):
    """slide_index (0-based) -> set of box names that OVERFLOW."""
    out = {}
    for f in audit_layout.audit_deck(pptx_path):
        if f.get("type") == "OVERFLOW":
            out.setdefault(f["slide"] - 1, set()).add(f["box"])
    return out


def fit_overflow(src, dst, fit_all=False):
    targets = None if fit_all else _overflow_boxes_by_slide(src)
    reg = fit_text.FontRegistry()
    prs = Presentation(src)
    changes = []
    for si, slide in enumerate(prs.slides):
        want = None if fit_all else targets.get(si, set())
        if not fit_all and not want:
            continue
        for sh in slide.shapes:
            if not sh.has_text_frame:
                continue
            if not fit_all and (sh.name or "") not in want:
                continue
            before = [r.font.size.pt for p in sh.text_frame.paragraphs
                      for r in p.runs if r.font.size]
            rep = fit_text.fit_text_frame(sh.text_frame, reg)
            after = [r.font.size.pt for p in sh.text_frame.paragraphs
                     for r in p.runs if r.font.size]
            if before != after or rep.get("grew_to_pt"):
                changes.append({"slide": si + 1, "box": sh.name,
                                "before": before, "after": after,
                                "grew_to_pt": rep.get("grew_to_pt")})
    prs.save(dst)
    return changes


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deck")
    ap.add_argument("--out", help="output path (required unless --inplace)")
    ap.add_argument("--inplace", action="store_true", help="overwrite the input file")
    ap.add_argument("--all", action="store_true",
                    help="re-fit every text box, not only overflowing ones")
    args = ap.parse_args()

    if not args.inplace and not args.out:
        ap.error("give --out FILE or --inplace")
    dst = args.deck if args.inplace else args.out

    def _count(p):
        f = audit_layout.audit_deck(p)
        return (sum(x["type"] == "OVERFLOW" for x in f),
                sum(x["type"] == "COLLISION" for x in f))

    b_over, b_coll = _count(args.deck)
    changes = fit_overflow(args.deck, dst, fit_all=args.all)
    a_over, a_coll = _count(dst)

    print(f"fitted {len(changes)} box(es)")
    for c in changes:
        g = f" grew->{c['grew_to_pt']}pt" if c.get("grew_to_pt") else ""
        print(f"  slide {c['slide']:2d}  {c['box']:14s} {c['before']} -> {c['after']}{g}")
    print(f"\nOVERFLOW  {b_over:3d} -> {a_over:3d}")
    print(f"COLLISION {b_coll:3d} -> {a_coll:3d}")
    print(f"wrote {dst}")
    return 0 if a_over <= b_over else 1


if __name__ == "__main__":
    sys.exit(main())
