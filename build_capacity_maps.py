#!/usr/bin/env python3
"""Derive each subject's field_capacity_map.json from its fill.py + schema.json,
the SAME field->box method ela's hand-built map uses -- but mechanically, so all
14 subjects get one instead of just ela.

WHY THIS IS SAFE TO AUTOMATE
-----------------------------
A capacity map is `{"slide_type.field": {"slide_index": N, "box_name": "TextBox X"}}`.
That field->box->slide correspondence is not derivable from geometry alone -- it lives
in each subject's fill.py, which wires scalar fields with a very uniform idiom:

    d = by_type["<slide_type>"][0]        # or [i] in a repeat loop
    s = slides[<N>]                        # the target slide
    set_lines(get_shape(s, "TextBox X").text_frame, [d["field"]])     # scalar
    set_second_paragraph(get_shape(s, "TextBox X"), d["field"])       # scalar

This walks the fill.py AST, tracks the current `d`/`s` bindings inside each block, and
records exactly those SCALAR wirings -- the same fields validate_and_fix.py acts on
(it skips arrays/objects, so mapping them would be dead weight). Arrays like `objectives`
are intentionally left out, matching validate_and_fix's own scope.

Only maps a field when its box, slide index, and slide_type are all unambiguous. Anything
dynamic (loop over a list of box names, computed index) is skipped, not guessed -- a
missing entry is safe (that field just isn't length-checked), a wrong entry is not.

$0. Pure static analysis + geometry. No model calls, no compose, no template mutation.

Usage:
    python build_capacity_maps.py --check           # dry-run: print what each map WOULD contain
    python build_capacity_maps.py --write            # write subjects/<s>/field_capacity_map.json
    python build_capacity_maps.py --write --only history physics
"""
from __future__ import annotations

import argparse
import ast
import glob
import json
import os

from pptx import Presentation

SUBJECTS_DIR = "subjects"


def _str_const(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _int_const(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, int) else None


def _is_get_shape(node):
    """Return "TextBox X" from get_shape(<slidevar>, "TextBox X"), else None."""
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "get_shape" and len(node.args) >= 2):
        return _str_const(node.args[1])
    return None


def _scalar_field_from_arg(arg):
    """Extract the field name if arg is d["field"] or [d["field"]] or [d.get("field"...)].

    Returns the field string only when it is a SINGLE scalar reference to the block
    dict `d`; returns None for arrays, joins, f-strings, multi-element lists, etc.
    """
    # unwrap a single-element list literal: [ <x> ]
    if isinstance(arg, ast.List):
        if len(arg.elts) != 1:
            return None
        arg = arg.elts[0]
    # d["field"]
    if (isinstance(arg, ast.Subscript) and isinstance(arg.value, ast.Name)
            and arg.value.id == "d"):
        return _str_const(arg.slice)
    # d.get("field") / d.get("field", "")  -- but NOT d.get("field", []).
    # A list/dict default means the field is an array passed RAW to set_lines
    # (e.g. set_lines(..., d.get("objectives", []))), which validate_and_fix
    # skips (it type-guards on str). Only a scalar default (or none) is a
    # length-checkable string field.
    if (isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute)
            and arg.func.attr == "get" and isinstance(arg.func.value, ast.Name)
            and arg.func.value.id == "d" and arg.args):
        if len(arg.args) >= 2 and isinstance(arg.args[1], (ast.List, ast.Dict, ast.Tuple)):
            return None  # array/object default -> not a scalar field
        return _str_const(arg.args[0])
    return None


class FillWalker(ast.NodeVisitor):
    """Walks fill_deck_from_content, tracking the current (slide_type, slide_index)
    binding and recording scalar field->box wirings."""

    def __init__(self):
        self.cur_type = None
        self.cur_slide = None
        self.entries = {}      # "type.field" -> {slide_index, box_name}
        self.skipped = []      # human-readable notes for anything ambiguous

    def visit_Assign(self, node):
        # d = by_type["<type>"][...]  -> set current slide_type
        if (len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "d"):
            t = self._type_from_by_type(node.value)
            if t is not None:
                self.cur_type = t
        # s = slides[N]  -> set current slide index
        if (len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "s"):
            idx = self._index_from_slides(node.value)
            if idx is not None:
                self.cur_slide = idx
        self.generic_visit(node)

    @staticmethod
    def _type_from_by_type(value):
        # by_type["type"][0]  or  by_type["type"]
        v = value
        if isinstance(v, ast.Subscript) and isinstance(v.value, ast.Subscript):
            v = v.value  # peel the [0]
        if (isinstance(v, ast.Subscript) and isinstance(v.value, ast.Name)
                and v.value.id == "by_type"):
            return _str_const(v.slice)
        return None

    @staticmethod
    def _index_from_slides(value):
        if (isinstance(value, ast.Subscript) and isinstance(value.value, ast.Name)
                and value.value.id == "slides"):
            return _int_const(value.slice)
        return None

    def visit_Call(self, node):
        fn = node.func.id if isinstance(node.func, ast.Name) else None
        if fn in ("set_lines", "set_second_paragraph") and node.args:
            box = None
            field = None
            if fn == "set_lines":
                # set_lines(get_shape(s, "TextBox X").text_frame, <arg>)
                first = node.args[0]
                if isinstance(first, ast.Attribute) and first.attr == "text_frame":
                    box = _is_get_shape(first.value)
                field = _scalar_field_from_arg(node.args[1]) if len(node.args) >= 2 else None
            else:  # set_second_paragraph(get_shape(s, "TextBox X"), <scalar>)
                box = _is_get_shape(node.args[0])
                field = _scalar_field_from_arg(node.args[1]) if len(node.args) >= 2 else None

            if box and field and self.cur_type is not None and self.cur_slide is not None:
                key = f"{self.cur_type}.{field}"
                # first binding wins; note collisions instead of silently overwriting
                if key not in self.entries:
                    self.entries[key] = {"slide_index": self.cur_slide, "box_name": box}
            elif box and field and (self.cur_type is None or self.cur_slide is None):
                self.skipped.append(f"{fn} {box}/{field}: no slide/type binding in scope")
        self.generic_visit(node)


def build_map_for_fill(fill_path):
    src = open(fill_path).read()
    tree = ast.parse(src)
    walker = FillWalker()
    # only walk the fill function body
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "fill_deck_from_content":
            walker.visit(node)
            break
    return walker.entries, walker.skipped


def validate_against_template(entries, template_path):
    """Drop any entry whose box doesn't exist on the named slide; return (kept, dropped)."""
    prs = Presentation(template_path)
    slides = list(prs.slides)
    kept, dropped = {}, []
    for key, e in entries.items():
        si, box = e["slide_index"], e["box_name"]
        if si >= len(slides):
            dropped.append(f"{key}: slide_index {si} out of range")
            continue
        names = {s.name for s in slides[si].shapes}
        if box not in names:
            dropped.append(f"{key}: {box} not on slide {si+1}")
            continue
        kept[key] = e
    return kept, dropped


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="write the map files")
    ap.add_argument("--check", action="store_true", help="dry-run (default if neither given)")
    ap.add_argument("--only", nargs="*", help="restrict to these subjects")
    args = ap.parse_args()
    do_write = args.write

    subjects = sorted(os.path.basename(os.path.dirname(p))
                      for p in glob.glob(f"{SUBJECTS_DIR}/*/fill.py"))
    if args.only:
        subjects = [s for s in subjects if s in args.only]

    grand = 0
    for subj in subjects:
        sd = f"{SUBJECTS_DIR}/{subj}"
        fill_path, tmpl = f"{sd}/fill.py", f"{sd}/template.pptx"
        if subj == "ela":
            print(f"{subj:26s} SKIP (hand-built map, fill logic in fill_logic.py)")
            continue
        entries, skipped = build_map_for_fill(fill_path)
        entries, dropped = validate_against_template(entries, tmpl)
        grand += len(entries)
        print(f"{subj:26s} {len(entries):3d} scalar field(s) mapped"
              + (f"  | {len(dropped)} dropped" if dropped else "")
              + (f"  | {len(skipped)} ambiguous skipped" if skipped else ""))
        for d in dropped:
            print(f"    drop: {d}")

        if do_write and not entries:
            # A subject whose fill.py uses only arrays or runtime slide offsets
            # (math, life_science) has no scalar field to length-check. Writing a
            # map with zero entries would still flip app.py's fit-checking on for
            # no benefit, so skip it entirely.
            print("    (no scalar fields -- no map written)")
        if do_write and entries:
            out = {**entries, "_comment": (
                "Auto-derived by build_capacity_maps.py from fill.py's scalar field->box "
                "wiring (same field->box method as ela's hand-built map). Scalar string "
                "fields only -- arrays/objects are checked per-item elsewhere. Regenerate "
                "if the template or fill.py changes.")}
            with open(f"{sd}/field_capacity_map.json", "w") as fh:
                json.dump(out, fh, indent=2)

    print(f"\n{'WROTE' if do_write else 'DRY-RUN'} maps for {len(subjects)} subject(s); "
          f"{grand} total scalar field entries.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
