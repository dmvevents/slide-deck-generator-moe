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


# ---------------------------------------------------------------------------
# LIFE SCIENCE
# ---------------------------------------------------------------------------
# life_science's array text lives on several slide types (not one timeline like
# math), and it has scalar boxes whose width-blind box_capacity estimate is
# optimistic (results_analysis.intro overflows at the "safe" char count). So we
# build a FULL dense deck -- every field packed toward its schema max -- and
# bisect each target box against the real auditor inside that dense context
# (the densest, least-growable neighbours), exactly as for the math grid.
#
# array targets -> emit "slide_type.array_field[](.subfield)" element_caps
# scalar targets -> emit a `char_cap` clamp on the existing scalar map entry
#
# KEY ROBUSTNESS FIX: a single "worst-case" prose register is NOT provably the
# tallest -- the math derivation already learned that long words wrap SHORTER
# than medium words at the same char count, and life_science found a register
# (medium real words, `_LS_REGISTERS[0]`) that wraps a full line TALLER than
# math's `_WORST_PROSE`. No one register dominates for every box width. So the
# LS bisection takes the MAX rendered height over a DIVERSE register set: a cap
# is "safe" only if NO register in the set overflows the box at that length.
# The regression test asserts 0 overflow for the same set, so the proof is
# self-consistent and conservative for ordinary copy.
_LS_REGISTERS = [
    # medium real words (~7-9 chars) -- the natural register of lesson copy;
    # empirically the tallest-wrapping of the set for most box widths.
    ("Living organisms grow respond reproduce exchange energy across many "
     "systems studied through careful observation measurement and controlled "
     "experiment recorded over repeated trials by attentive science students here"),
    # longer domain words (~11-15 chars) -- late break points, tall in wide boxes.
    ("photosynthesis semipermeability chromatography electronegativity "
     "classification differentiation experimentation characteristics "
     "representation osmoregulation photosynthetic reproduction concentration "
     "measurement observation controlled biological classified developed"),
    # the math worst-case register, kept in the set so LS caps never regress
    # below what that register would require.
    _WORST_PROSE,
]


def _reg_prose(reg, n):
    s = reg
    while len(s) < n:
        s += " " + reg
    return s[:n].rstrip()


def _dense_ls(reg=_WORST_PROSE):
    """A full 11-slide life_science content dict with every field packed to its
    schema max via prose from register `reg` -- the densest layout for stress-
    testing. The target box is overwritten by the caller; siblings stay maxed."""
    def p(n):
        return _reg_prose(reg, n)
    return {"slides": [
        {"slide_type": "objectives", "fields": {
            "goal_statement": p(240),
            "outcomes": [p(40), p(40), p(40), p(40)]}},
        {"slide_type": "connect_recall", "fields": {
            "subheading": p(40), "recall_body": p(420)}},
        {"slide_type": "concept", "fields": {
            "topic_word": p(18), "definition": p(260),
            "detail_heading": p(60), "detail_body": p(280)}},
        {"slide_type": "key_points", "fields": {
            "heading": p(40), "points": [p(110), p(110), p(110)]}},
        {"slide_type": "comparison", "fields": {
            "header_line1": p(26), "header_line2": p(26), "intro": p(150),
            "col_a_label": p(26), "col_b_label": p(26), "caption": p(60),
            "rows": [{"feature": p(22), "a": p(120), "b": p(120)} for _ in range(3)]}},
        {"slide_type": "worked_example", "fields": {
            "example_body": p(420), "misconception": p(300)}},
        {"slide_type": "investigation", "fields": {
            "title": p(45), "aim": p(170), "materials": p(90),
            "steps": [{"step_title": p(30), "step_body": p(180)} for _ in range(5)]}},
        {"slide_type": "results_analysis", "fields": {
            "intro": p(120), "columns": [p(12), p(12), p(12)],
            "analysis_prompts": [p(40), p(40), p(40), p(40)]}},
        {"slide_type": "summary_checklist", "fields": {
            "definitions": [p(40), p(40), p(40)],
            "quick_review": [p(40), p(40), p(40), p(40)],
            "checklist": [p(40), p(40), p(40)]}},
        {"slide_type": "quiz", "fields": {"blurb": p(140)}},
        {"slide_type": "thank_you", "fields": {"blurb": p(220)}},
    ]}


def _ls_block(content, slide_type):
    for b in content["slides"]:
        if b["slide_type"] == slide_type:
            return b["fields"]
    raise KeyError(slide_type)


# array targets: element boxes are positional (match fill.py exactly).
LS_ARRAY = [
    {"key": "comparison.rows[].a", "slide_type": "comparison",
     "array_field": "rows", "subfield": "a",
     "boxes": ["TextBox 17", "TextBox 33", "TextBox 36"]},
    {"key": "comparison.rows[].b", "slide_type": "comparison",
     "array_field": "rows", "subfield": "b",
     "boxes": ["TextBox 31", "TextBox 34", "TextBox 37"]},
    {"key": "investigation.steps[].step_body", "slide_type": "investigation",
     "array_field": "steps", "subfield": "step_body",
     "boxes": ["TextBox 20", "TextBox 23", "TextBox 26",
               "TextBox 29", "TextBox 32"]},
    {"key": "key_points.points[]", "slide_type": "key_points",
     "array_field": "points", "subfield": None,
     "boxes": ["TextBox 29", "TextBox 27", "TextBox 28"]},
]

# scalar targets: the box_capacity estimate is optimistic; clamp with an
# auditor-bisected char_cap on the existing scalar map entry.
LS_SCALAR = [
    {"key": "results_analysis.intro", "slide_type": "results_analysis",
     "field": "intro", "box": "TextBox 9"},
    {"key": "investigation.aim", "slide_type": "investigation",
     "field": "aim", "box": "TextBox 33"},
    {"key": "quiz.blurb", "slide_type": "quiz",
     "field": "blurb", "box": "TextBox 16"},
    {"key": "thank_you.blurb", "slide_type": "thank_you",
     "field": "blurb", "box": "TextBox 20"},
    # surfaced by the FULL-LENGTH dense audit: box_capacity's char estimate is
    # optimistic for these boxed-in cells too (they overflow at schema max).
    {"key": "connect_recall.subheading", "slide_type": "connect_recall",
     "field": "subheading", "box": "TextBox 26"},
    {"key": "concept.detail_heading", "slide_type": "concept",
     "field": "detail_heading", "box": "TextBox 19"},
    {"key": "comparison.intro", "slide_type": "comparison",
     "field": "intro", "box": "TextBox 28"},
]


def _ls_overflows_content(fill, tmpl, content, box, slide_no):
    out = "/tmp/_derive_ls.pptx"
    fill.fill_deck_from_content(content, tmpl, out)
    over, _, _ = _real_findings(out)
    return any(f["slide"] == slide_no and f.get("box") == box for f in over)


def _bisect_ls_array(fill, tmpl, spec, target_idx, slide_no):
    box = spec["boxes"][target_idx]
    sub = spec["subfield"]

    def overflows(length):
        # a length is unsafe if ANY register in the diverse set overflows the
        # box -- no single register is provably the tallest wrap.
        for reg in _LS_REGISTERS:
            content = _dense_ls(reg)
            arr = _ls_block(content, spec["slide_type"])[spec["array_field"]]
            if sub is None:
                arr[target_idx] = _reg_prose(reg, length)
            else:
                arr[target_idx][sub] = _reg_prose(reg, length)
            if _ls_overflows_content(fill, tmpl, content, box, slide_no):
                return True
        return False

    lo, hi, best = 0, 200, 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if overflows(mid):
            hi = mid - 1
        else:
            best = mid
            lo = mid + 1
    return best


def _bisect_ls_scalar(fill, tmpl, spec, slide_no):
    box, field = spec["box"], spec["field"]

    def overflows(length):
        for reg in _LS_REGISTERS:
            content = _dense_ls(reg)
            _ls_block(content, spec["slide_type"])[field] = _reg_prose(reg, length)
            if _ls_overflows_content(fill, tmpl, content, box, slide_no):
                return True
        return False

    lo, hi, best = 0, 300, 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if overflows(mid):
            hi = mid - 1
        else:
            best = mid
            lo = mid + 1
    return best


def derive_life_science():
    """Derive array element_caps + scalar char_caps for life_science and merge
    into its field_capacity_map.json (also adds the 3 scalars the AST missed)."""
    subject = "life_science"
    tmpl = str(SUBJ / subject / "template.pptx")
    fill = app.load_fill_module(subject)
    map_path = SUBJ / subject / "field_capacity_map.json"
    data = json.loads(map_path.read_text())

    # slide index/number per slide_type (build once from the template order).
    from pptx import Presentation
    slide_type_index = {
        "objectives": 0, "connect_recall": 1, "concept": 2, "key_points": 3,
        "comparison": 4, "worked_example": 5, "investigation": 6,
        "results_analysis": 7, "summary_checklist": 8, "quiz": 9, "thank_you": 10,
    }

    for spec in LS_ARRAY:
        slide_index = slide_type_index[spec["slide_type"]]
        slide_no = slide_index + 1
        worst = [_bisect_ls_array(fill, tmpl, spec, i, slide_no)
                 for i in range(len(spec["boxes"]))]
        caps = [max(0, c - SAFETY_MARGIN) for c in worst]
        data[spec["key"]] = {
            "slide_index": slide_index,
            "element_boxes": spec["boxes"],
            "element_caps": caps,
        }
        print(f"[{subject}] {spec['key']}: worst={worst} -> caps={caps} "
              f"(slide_index={slide_index})")

    for spec in LS_SCALAR:
        slide_index = slide_type_index[spec["slide_type"]]
        slide_no = slide_index + 1
        worst = _bisect_ls_scalar(fill, tmpl, spec, slide_no)
        cap = max(0, worst - SAFETY_MARGIN)
        # add-or-clamp the scalar entry (quiz/thank_you/aim were missing).
        entry = data.get(spec["key"], {})
        entry["slide_index"] = slide_index
        entry["box_name"] = spec["box"]
        entry["char_cap"] = cap
        data[spec["key"]] = entry
        print(f"[{subject}] {spec['key']}: worst={worst} -> char_cap={cap} "
              f"(slide_index={slide_index}, box={spec['box']})")

    return data, map_path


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
    ap.add_argument("--subject", default="math",
                    help="'math' (the ARRAY_FIELDS timeline subjects, default) "
                         "or 'life_science' (full-deck array + scalar caps)")
    args = ap.parse_args()

    if args.subject == "life_science":
        data, map_path = derive_life_science()
        if args.write:
            map_path.write_text(json.dumps(data, indent=2) + "\n")
            print(f"  wrote {map_path}")
        return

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
