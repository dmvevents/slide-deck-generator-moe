#!/usr/bin/env python3
"""Catalogue-wide slide GEOMETRY gate — the overlap/overflow check lint_template.py
does not do.

Two auditors, two jobs:
  * lint_template.py  — objectively-broken, no-judgment cases on the RAW template:
                        OFF_CANVAS + SCAFFOLD_TEXT. Overlaps are out of scope BY DESIGN.
  * this gate         — runs audit_layout on the COMPOSED decks (real filled text),
                        so it measures ACTUAL rendered text height and catches:
                          OVERFLOW  — text taller than its declared box (font too big)
                          COLLISION — a box's text descends into the box below it

Why a filter: audit_layout's raw COLLISION count is dominated by intended adjacency
(equation grids on math book-pages, decorative frames) where each box fits its own
declared height. Those are not defects. A collision is only counted REAL here when one
of the two colliding boxes is ITSELF overflowing on that slide — i.e. text spilled out
and landed on a neighbour. That single rule cut 798 raw collisions to 54 real ones
across the 12-deck catalogue (2026-08-07).

$0: pure geometry, no model calls. Exit code = number of REAL findings (0 = clean),
so it drops straight into CI or a pre-ship check.

Usage:
    python slide_geometry_gate.py                      # audit every examples/*/example_output.pptx
    python slide_geometry_gate.py path/to/deck.pptx    # audit one composed deck
    python slide_geometry_gate.py --json report.json   # also write a machine-readable report
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

import audit_layout


def _real_findings(pptx_path):
    """Return (overflows, real_collisions, noise_collisions) for one composed deck.

    A COLLISION is REAL only if one of its boxes also OVERFLOWS on the same slide.
    """
    findings = audit_layout.audit_deck(pptx_path)
    overflows = [f for f in findings if f.get("type") == "OVERFLOW"]

    over_by_slide = {}
    for f in overflows:
        over_by_slide.setdefault(f["slide"], set()).add(f["box"])

    real, noise = [], []
    for f in findings:
        if f.get("type") != "COLLISION":
            continue
        spilled = over_by_slide.get(f["slide"], set())
        (real if set(f.get("boxes", [])) & spilled else noise).append(f)
    return overflows, real, noise


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("decks", nargs="*",
                    help="composed .pptx paths (default: examples/*/example_output.pptx)")
    ap.add_argument("--json", metavar="FILE", help="write a machine-readable report here")
    ap.add_argument("--strict", action="store_true",
                    help="count intended-adjacency collisions as findings too (noisy)")
    args = ap.parse_args()

    decks = args.decks or sorted(glob.glob("examples/*/example_output.pptx"))
    if not decks:
        print("no composed decks found (examples/*/example_output.pptx)", file=sys.stderr)
        return 2

    report = {"decks": [], "totals": {"overflow": 0, "collision_real": 0, "collision_noise": 0}}
    total_real = 0
    print(f"{'deck':26s} {'OVERFLOW':>9s} {'COLLISION':>10s} {'(adjacency)':>12s}  slides")
    print("-" * 78)
    for p in decks:
        name = os.path.basename(os.path.dirname(p)) or os.path.basename(p)
        try:
            over, real, noise = _real_findings(p)
        except Exception as e:  # a broken deck must fail loud, not silently pass
            print(f"{name:26s}  ERROR: {str(e)[:44]}")
            report["decks"].append({"deck": name, "error": str(e)})
            total_real += 1
            continue

        counted = over + real + (noise if args.strict else [])
        slides = sorted({f["slide"] for f in counted})
        total_real += len(counted)
        report["totals"]["overflow"] += len(over)
        report["totals"]["collision_real"] += len(real)
        report["totals"]["collision_noise"] += len(noise)
        report["decks"].append({
            "deck": name, "overflow": over, "collision_real": real,
            "collision_noise_count": len(noise), "slides": slides,
        })
        print(f"{name:26s} {len(over):9d} {len(real):10d} {len(noise):12d}  {slides}")

    t = report["totals"]
    print("-" * 78)
    print(f"{'TOTAL':26s} {t['overflow']:9d} {t['collision_real']:10d} "
          f"{t['collision_noise']:12d}")
    print(f"\nREAL findings (exit code): {total_real}"
          f"   [strict={args.strict}; adjacency collisions "
          f"{'counted' if args.strict else 'excluded'}]")

    if args.json:
        with open(args.json, "w") as fh:
            json.dump(report, fh, indent=2)
        print(f"report -> {args.json}")

    return min(total_real, 255)


if __name__ == "__main__":
    raise SystemExit(main())
