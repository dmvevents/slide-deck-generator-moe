"""Derive per-element character caps for ARRAY-of-object text subfields
(e.g. math history.entries[].description) and emit map fragments for
field_capacity_map.json.

WHY A SEPARATE TOOL FROM build_capacity_maps.py
------------------------------------------------
build_capacity_maps.py handles SCALAR fields: one field -> one box, and it
trusts box_capacity.py's width-blind char estimate. That estimate is fine for
the wide single-value boxes scalars land in. It is NOT reliable for the small,
mutually-boxed-in cells that array grids fill: a description box in the top row
of the math history timeline is hemmed in below by the next row, so its true
fitting length depends on font wrap (long words wrap taller than short ones)
AND on how full its neighbours are. Measured against the REAL geometry auditor
(audit_layout via slide_geometry_gate._real_findings), the char estimate is off
by 20-40 chars for these cells.

So this tool derives each element box's cap the honest way: it BISECTS the
maximum description length that composes with ZERO overflow, using pathological
worst-case prose (long words -> most wrap lines) with every sibling box filled
to the schema max (the densest, least-growable layout). A small safety margin
is then subtracted. The result is a cap that is proven-safe by the same auditor
that flags the overflow -- no analytical model in the loop.

$0 / OFFLINE: composes local templates and measures geometry; never calls an
LLM or the network. Run under `env -u ANTHROPIC_API_KEY` to prove it.

USAGE
-----
    python derive_array_caps.py            # derive + print fragments for the
                                           # known math array subfields
    python derive_array_caps.py --write    # also merge fragments into the maps
"""
import argparse
import json
import sys
from pathlib import Path

import app
from slide_geometry_gate import _real_findings

ROOT = Path(__file__).resolve().parent
SUBJ = ROOT / "subjects"

# Safety margin subtracted from each bisected worst-case cap. The bisection
# finds the exact boundary where the auditor flips to overflow; a couple of
# chars of headroom absorb kerning / font-substitution variance across machines.
SAFETY_MARGIN = 2

# Height-maximizing prose. A fixed CHARACTER budget does not map to a fixed
# rendered HEIGHT: how many lines a string wraps to depends on word lengths and
# where the wrap points fall. Empirically (measured against audit_layout on the
# math timeline boxes), medium-length real words -- roughly the natural register
# of the copy the model emits -- wrap TALLER per character than either very long
# words (few, late break points that still overshoot the line) or very short
# words. So the pathological worst case for "will N chars fit?" is medium real
# prose, and we bisect against THAT. A cap safe here is safe for ordinary copy.
_WORST_PROSE = (
    "Archimedes approximated computed areas under curves through method "
    "exhaustion technique studied ratios ancient scholars developed geometry "
    "number theory shaping modern mathematics across many later centuries here"
)


def _worst_prose(n: int) -> str:
    s = _WORST_PROSE
    while len(s) < n:
        s += " " + _WORST_PROSE
    return s[:n].rstrip()


# The array-of-object text subfields we derive caps for. Each descriptor says
# how to build a filled deck of that slide_type so the target box can be
# stress-tested with its siblings at the schema max.
#
#   slide_type   : content block slide_type
#   array_field  : the list field on that block
#   subfield     : the text key on each element to cap
#   boxes        : element-index -> box name (positional, matches fill.py)
#   sibling_max  : schema max length to pack every OTHER element with
#   build        : (entries) -> content dict for the whole deck
ARRAY_FIELDS = {
    "math": [
        {
            "slide_type": "history",
            "array_field": "entries",
            "subfield": "description",
            "boxes": ["TextBox 11", "TextBox 16", "TextBox 21",
                      "TextBox 26", "TextBox 31", "TextBox 36"],
            "sibling_max": 120,
        },
    ],
    "math_with_unit_intro": [
        {
            "slide_type": "history",
            "array_field": "entries",
            "subfield": "description",
            "boxes": ["TextBox 11", "TextBox 16", "TextBox 21",
                      "TextBox 26", "TextBox 31", "TextBox 36"],
            "sibling_max": 120,
        },
    ],
}


def _history_deck(entries):
    return {"slides": [{"slide_type": "history",
                        "fields": {"title": "History", "entries": entries}}]}


def _bisect_box_cap(subject, tmpl, fill, spec, target_idx, slide_no):
    """Max description length (worst-case prose) at which `target_idx`'s box does
    NOT overflow while every sibling holds `sibling_max` chars. Bisected against
    the real auditor."""
    boxes = spec["boxes"]
    n = len(boxes)
    sib = spec["sibling_max"]
    target_box = boxes[target_idx]

    def overflows(length):
        entries = []
        for i in range(n):
            L = length if i == target_idx else sib
            entries.append({"era": str(i), "description": _worst_prose(L)})
        out = "/tmp/_derive_cap.pptx"
        fill.fill_deck_from_content(_history_deck(entries), tmpl, out)
        over, _, _ = _real_findings(out)
        return any(f["slide"] == slide_no and f.get("box") == target_box
                   for f in over)

    lo, hi, best = 0, sib + 20, 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if overflows(mid):
            hi = mid - 1
        else:
            best = mid
            lo = mid + 1
    return best


def _slide_no_for(tmpl, boxes):
    """1-based auditor slide number carrying the element boxes."""
    from pptx import Presentation
    prs = Presentation(tmpl)
    want = set(boxes)
    for i, s in enumerate(prs.slides):
        if want <= {sh.name for sh in s.shapes}:
            return i + 1, i
    raise SystemExit(f"element boxes {boxes} not found in {tmpl}")


def derive(subject):
    tmpl = str(SUBJ / subject / "template.pptx")
    fill = app.load_fill_module(subject)
    fragments = {}
    for spec in ARRAY_FIELDS[subject]:
        slide_no, slide_index = _slide_no_for(tmpl, spec["boxes"])
        worst = [_bisect_box_cap(subject, tmpl, fill, spec, i, slide_no)
                 for i in range(len(spec["boxes"]))]
        caps = [max(0, c - SAFETY_MARGIN) for c in worst]
        key = f'{spec["slide_type"]}.{spec["array_field"]}[].{spec["subfield"]}'
        fragments[key] = {
            "slide_index": slide_index,
            "element_boxes": spec["boxes"],
            "element_caps": caps,
            "_worst_case": worst,
            "_margin": SAFETY_MARGIN,
        }
        print(f"[{subject}] {key}: worst={worst} -> caps={caps} "
              f"(slide_index={slide_index})")
    return fragments


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true",
                    help="merge derived fragments into each subject's map")
    args = ap.parse_args()

    for subject in ARRAY_FIELDS:
        frags = derive(subject)
        if not args.write:
            continue
        map_path = SUBJ / subject / "field_capacity_map.json"
        data = json.loads(map_path.read_text())
        # strip the transient bisection audit trail before persisting
        for key, entry in frags.items():
            data[key] = {k: v for k, v in entry.items()
                         if not k.startswith("_")}
        map_path.write_text(json.dumps(data, indent=2) + "\n")
        print(f"  merged {len(frags)} array field(s) into {map_path}")


if __name__ == "__main__":
    main()
