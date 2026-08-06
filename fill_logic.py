"""
Shared deck-filling logic for the generic ELA template. Used by both
compose.py (standalone testing) and the webapp (automatic pipeline).
"""
from copy import deepcopy
from pptx import Presentation
from pptx.util import Pt
from pptx.oxml.ns import qn
from fit_text import FontRegistry, fit_text_frame

# Shared font registry for the deck currently being filled. Loaded from the
# template itself (embedded fonts) by fill_deck_from_content(); subjects
# whose fill scripts call set_lines() directly get a safe fallback-metrics
# registry automatically. Fit reports accumulate here per deck for QA.
_REGISTRY = FontRegistry()
FIT_REPORT = []
_FITTED = set()  # id(txBody) of frames already fitted this deck


def load_fonts_from_template(template_path):
    """Call once per deck before filling. Measures text with the template's
    own embedded fonts so fitted sizes match what viewers actually render."""
    global _REGISTRY, FIT_REPORT
    _REGISTRY = FontRegistry.from_pptx(template_path)
    FIT_REPORT = []
    _FITTED.clear()


def set_lines(text_frame, lines, max_pt=None):
    """Replace a frame's text with `lines` (one paragraph each; embedded
    \n characters split into further paragraphs -- raw newlines inside a
    single <a:t> render inconsistently across viewers), then fit the frame
    deterministically: explicit run sizes, no autofit. Pass max_pt to cap
    the largest run (e.g. a designed-smaller list) instead of overriding
    run sizes after the fact, which used to fight the fitter."""
    paragraphs = list(text_frame.paragraphs)
    if not paragraphs or not paragraphs[0].runs:
        # Template box has no styled first run to clone. Write the text
        # plainly (inheriting layout/theme styling) instead of silently
        # dropping the content, then fit as usual.
        text_frame.text = "\n".join(str(l) for l in lines)
        report = fit_text_frame(text_frame, _REGISTRY, max_pt=max_pt)
        FIT_REPORT.append(report)
        _FITTED.add(id(text_frame._txBody))
        return
    template_p = deepcopy(paragraphs[0]._p)
    parent = paragraphs[0]._p.getparent()
    for p in paragraphs:
        parent.remove(p._p)
    flat = []
    for line in lines:
        flat.extend(str(line).split("\n"))
    for line in flat:
        new_p = deepcopy(template_p)
        runs = new_p.findall(qn('a:r'))
        for extra in runs[1:]:
            new_p.remove(extra)
        if runs:
            t = runs[0].find(qn('a:t'))
            t.text = line
        parent.append(new_p)
    report = fit_text_frame(text_frame, _REGISTRY, max_pt=max_pt)
    FIT_REPORT.append(report)
    _FITTED.add(id(text_frame._txBody))


def _iter_frames(shapes):
    for shp in shapes:
        if shp.shape_type == 6:  # group
            yield from _iter_frames(shp.shapes)
        elif shp.has_text_frame:
            yield shp.text_frame


def mark_role(shape_or_frame, role):
    """Tag a text frame's role so the fitter applies the right font floor.

    role: 'title' | 'body' | 'annotation' | 'caption'
    Body (default) floors at 22pt; annotation/caption may go smaller. Call
    this from a subject's fill code when it KNOWS a frame is an image
    caption or fine-print annotation -- that is the only sanctioned way for
    text to render below 22pt, per the readability rule.
    """
    from pptx.oxml.ns import qn as _qn
    tf = shape_or_frame.text_frame if hasattr(shape_or_frame, "text_frame") else shape_or_frame
    bodyPr = tf._txBody.find(_qn("a:bodyPr"))
    if bodyPr is not None:
        bodyPr.set("data-role", role)


def _all_shapes(shapes):
    for shp in shapes:
        yield shp
        if shp.shape_type == 6:
            yield from _all_shapes(shp.shapes)


def _abs_top_bottom(shp):
    """Absolute (top, bottom) EMU for a shape at slide level (ignoring
    group nesting for the coarse vertical-gap calc -- good enough to find
    the next obstacle below a box)."""
    try:
        top = shp.top or 0
        bottom = top + (shp.height or 0)
        return top, bottom
    except (TypeError, AttributeError):
        return None, None


def _grow_bounds_for(slide, target_shp):
    """How far down (EMU) target_shp may grow before it would collide with
    the next shape beneath it, or the slide's bottom edge. Only shapes that
    horizontally overlap the target count as obstacles."""
    t_top, t_bot = _abs_top_bottom(target_shp)
    if t_top is None:
        return None
    try:
        t_left = target_shp.left or 0
        t_right = t_left + (target_shp.width or 0)
    except (TypeError, AttributeError):
        return None

    slide_h = slide.part.package.presentation_part.presentation.slide_height
    limit = int(slide_h * 0.97)  # keep a bottom margin

    for shp in _all_shapes(slide.shapes):
        if shp is target_shp:
            continue
        s_top, s_bot = _abs_top_bottom(shp)
        if s_top is None:
            continue
        try:
            s_left = shp.left or 0
            s_right = s_left + (shp.width or 0)
        except (TypeError, AttributeError):
            continue
        # must be below the target's top and horizontally overlapping
        h_overlap = min(t_right, s_right) - max(t_left, s_left)
        if s_top >= t_bot - int(0.05 * 914400) and h_overlap > int(0.3 * 914400):
            limit = min(limit, s_top - int(0.06 * 914400))  # small gap
    return max(limit, t_bot)  # never smaller than current box


def save_deck(prs, out_path):
    """Final safety net + closed-loop verification + save.

    For every text frame not already handled: fit it, but allow the box to
    GROW downward into free space before any shrink happens, and never
    shrink below the role floor (22pt body). Anything that still cannot fit
    at the floor is recorded with overflow=True so QA/auditor can flag it,
    rather than being silently crushed.
    """
    from fit_text import measure_frame

    def fit_with_growth(slide, tf, tag, max_pt=None):
        # find the owning shape to compute grow room
        owner = None
        for shp in _all_shapes(slide.shapes):
            if shp.has_text_frame and shp.text_frame._txBody is tf._txBody:
                owner = shp
                break
        gb = _grow_bounds_for(slide, owner) if owner is not None else None
        report = fit_text_frame(tf, _REGISTRY, max_pt=max_pt, grow_bounds=gb)
        report['pass'] = tag
        FIT_REPORT.append(report)
        return report

    for slide in prs.slides:
        for tf in _iter_frames(slide.shapes):
            if tf.text.strip() and id(tf._txBody) not in _FITTED:
                fit_with_growth(slide, tf, 'final-sweep')
                _FITTED.add(id(tf._txBody))

    # verify: re-measure; if still over, grow+refit; if growth can't help
    # (box is boxed-in), shrink toward the role floor as a last resort so
    # the text at least fits rather than spilling out.
    from fit_text import _role_floor
    for _round in range(4):
        dirty = False
        for slide in prs.slides:
            for tf in _iter_frames(slide.shapes):
                if not tf.text.strip():
                    continue
                th, box_h, largest = measure_frame(tf, _REGISTRY)
                if th is None or th <= box_h * 0.99:
                    continue
                dirty = True
                # try growth first
                rep = fit_with_growth(slide, tf, f'verify-round-{_round + 1}')
                # re-measure; if growth didn't resolve it, force a shrink
                # down toward the floor by capping the largest run size
                th2, bh2, lg2 = measure_frame(tf, _REGISTRY)
                if th2 and bh2 and th2 > bh2 * 1.01 and lg2:
                    floor = _role_floor(tf, lg2)
                    cap = max(floor, lg2 * (bh2 / th2) * 0.94)
                    rep2 = fit_text_frame(tf, _REGISTRY, max_pt=cap)
                    rep2['pass'] = f'verify-shrink-{_round + 1}'
                    FIT_REPORT.append(rep2)
        if not dirty:
            break
    prs.save(out_path)


def get_shape(slide_or_shapes, name):
    shapes = slide_or_shapes.shapes if hasattr(slide_or_shapes, 'shapes') else slide_or_shapes
    for shape in shapes:
        if shape.name == name:
            return shape
        if shape.shape_type == 6:  # MSO_SHAPE_TYPE.GROUP
            found = get_shape(shape.shapes, name)
            if found:
                return found
    return None


def set_second_paragraph(shape, text):
    paras = list(shape.text_frame.paragraphs)
    if len(paras) > 1 and paras[1].runs:
        paras[1].runs[0].text = text
        for extra in paras[1].runs[1:]:
            extra.text = ""
        report = fit_text_frame(shape.text_frame, _REGISTRY)
        FIT_REPORT.append(report)
        _FITTED.add(id(shape.text_frame._txBody))


def fill_deck_from_content(content: dict, template_path: str, out_path: str):
    """content = the parsed JSON dict Claude generated (the 'slides' list),
    template_path = path to generic_ela_shell.pptx, out_path = where to save."""
    load_fonts_from_template(template_path)
    by_type = {}
    for block in content["slides"]:
        by_type.setdefault(block["slide_type"], []).append(block["fields"])

    prs = Presentation(template_path)
    slides = list(prs.slides)

    steps = by_type.get("main_lesson_step", [])
    obj = by_type.get("objectives", [{}])[0]
    s = slides[0]
    if obj:
        set_lines(get_shape(s, "TextBox 3").text_frame, [obj.get("goal_statement", "")])
        outcomes_lines = ["By the end of this lesson, I will be able to:"] + [f"- {o}" for o in obj.get("outcomes", [])]
        tb4 = get_shape(s, "TextBox 4")
        # cap at 16pt via the fitter itself -- overriding run sizes AFTER
        # fitting used to double-shrink this box
        set_lines(tb4.text_frame, outcomes_lines, max_pt=16)
    if len(steps) > 0:
        set_second_paragraph(get_shape(s, "TextBox 5"), steps[0]["step_title"])
        set_lines(get_shape(s, "TextBox 6").text_frame, [steps[0]["step_body"]])
    if len(steps) > 1:
        set_second_paragraph(get_shape(s, "TextBox 7"), steps[1]["step_title"])
        set_lines(get_shape(s, "TextBox 8").text_frame, [steps[1]["step_body"]])

    if len(steps) > 2:
        s = slides[1]
        set_second_paragraph(get_shape(s, "TextBox 4"), steps[2]["step_title"])
        set_lines(get_shape(s, "TextBox 5").text_frame, [steps[2]["step_body"]])

    if "bridge_back" in by_type:
        s = slides[2]
        bb = by_type["bridge_back"][0]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Bridge Back"])
        set_lines(get_shape(s, "TextBox 4").text_frame, [bb["recap_text"]])

    if "vocab" in by_type:
        s = slides[3]
        vocab = by_type["vocab"][0]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Vocab Vault"])
        lines = [f"{t['term']}: {t['definition']} (e.g., {t['example']})" for t in vocab["terms"]]
        set_lines(get_shape(s, "TextBox 4").text_frame, lines)

    if "mistake_spotter" in by_type:
        s = slides[4]
        ms = by_type["mistake_spotter"][0]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Mistake Spotter"])
        lines = []
        for m in ms["mistakes"]:
            lines += [f"Mistake: {m['mistake']}", f"Fix: {m['fix']}", f"Revision: {m['revision']}", ""]
        set_lines(get_shape(s, "TextBox 4").text_frame, lines)

    if "pre_reading" in by_type and "poem_text" in by_type:
        s = slides[5]
        pr = by_type["pre_reading"][0]
        poem = by_type["poem_text"][0]
        set_lines(get_shape(s, "TextBox 4").text_frame, [f'"{poem["title"]}"'])
        tb5 = get_shape(s, "TextBox 5")
        paras = list(tb5.text_frame.paragraphs)
        if len(paras) > 1 and paras[1].runs:
            paras[1].runs[0].text = pr["purpose"]
            for extra in paras[1].runs[1:]:
                extra.text = ""
        tb9_lines = ["Vocab Preview:"] + [f"{v['term']}: {v['definition']}" for v in pr["vocab_preview"]]
        set_lines(get_shape(s, "TextBox 9").text_frame, tb9_lines)
        tb10 = get_shape(s, "TextBox 10")
        paras = list(tb10.text_frame.paragraphs)
        if len(paras) > 1 and paras[1].runs:
            paras[1].runs[0].text = pr["world_reminder"]
        tb11 = get_shape(s, "TextBox 11")
        paras = list(tb11.text_frame.paragraphs)
        if len(paras) > 1 and paras[1].runs:
            paras[1].runs[0].text = pr["quick_prediction"]

        stanzas = poem["stanzas"]
        mid = len(stanzas) // 2 + len(stanzas) % 2
        set_lines(get_shape(slides[6], "TextBox 5").text_frame, ["\n\n".join(stanzas[:mid])])
        set_lines(get_shape(slides[7], "TextBox 5").text_frame, ["\n\n".join(stanzas[mid:])])

    if "comprehension_qa" in by_type:
        s = slides[8]
        qa = by_type["comprehension_qa"][0]
        lines = []
        for q in qa["questions"]:
            lines += [q["question"], f"Answer: {q['answer']}", ""]
        set_lines(get_shape(s, "TextBox 5").text_frame, lines)

    mp = by_type.get("mini_practice", [])
    for i, s in enumerate(slides[9:12]):
        if i >= len(mp):
            break
        item = mp[i]
        tb4 = get_shape(s, "TextBox 4")
        set_lines(tb4.text_frame, [item["task"], "", item.get("content", "")])
        tb5 = get_shape(s, "TextBox 5")
        if tb5:
            set_lines(tb5.text_frame, [f"Answer: {item['answer']}"])

    if "check_understanding" in by_type:
        s = slides[12]
        cu = by_type["check_understanding"][0]
        lines = [f"{i}. {q['question']}" for i, q in enumerate(cu["questions"], 1)]
        lines.append("")
        lines += [f"Answer: {q['answer']}" for q in cu["questions"]]
        set_lines(get_shape(s, "TextBox 5").text_frame, lines)

    if "portfolio_project" in by_type:
        pp = by_type["portfolio_project"][0]
        s = slides[13]
        set_lines(get_shape(s, "TextBox 4").text_frame, [f"Project name: {pp['title']}"])
        set_lines(get_shape(s, "TextBox 5").text_frame, [f"Purpose: {pp['purpose']}"])
        s = slides[14]
        lines = ["Steps:"] + [f"{i}. {step}" for i, step in enumerate(pp["steps"], 1)]
        set_lines(get_shape(s, "TextBox 4").text_frame, lines)
        s = slides[15]
        set_lines(get_shape(s, "TextBox 5").text_frame, ["Example:", pp["example"]])

    if "closing_recap" in by_type:
        cr = by_type["closing_recap"][0]
        s = slides[17]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Learning Checklist"])
        lines = [f"[ ] {c}" for c in cr["checklist"]]
        set_lines(get_shape(s, "TextBox 4").text_frame, lines)
        s = slides[18]
        set_lines(get_shape(s, "TextBox 5").text_frame, cr["recap_points"])
        set_lines(get_shape(s, "TextBox 7").text_frame, [cr["reflect_prompt"]])

    # Answer Key: one slide per comprehension question, up to 6. Reuses the
    # same simple title+body layout as the other fallback slides.
    answer_entries = by_type.get("answer_key_entry", [])
    for i, entry in enumerate(answer_entries[:6]):
        slide_idx = 19 + i  # slides added after closing_recap
        if slide_idx >= len(slides):
            break
        s = slides[slide_idx]
        set_lines(get_shape(s, "TextBox 3").text_frame, ["Answer Key"])
        body_lines = [f"Question {entry.get('number', i+1)}: {entry['question']}",
                      "", f"Answer: {entry['answer']}"]
        set_lines(get_shape(s, "TextBox 4").text_frame, body_lines)

    save_deck(prs, out_path)


# --- image slot filling ----------------------------------------------------

def replace_picture_fill(shape, image_path, cover=True):
    """Swap the image inside a blip-filled shape (Freeform photo frames,
    picture shapes, picture-filled autoshapes) while preserving the
    shape's geometry, mask, and styling.

    cover=True center-crops the source (via a:srcRect) so it fills the
    shape's aspect ratio without distortion, like CSS object-fit: cover.
    """
    from pptx.oxml.ns import qn as _qn
    from PIL import Image as _Image

    el = shape._element
    blips = el.findall('.//' + _qn('a:blip'))
    if not blips:
        raise ValueError(f"shape {shape.name!r} has no picture fill")
    blip = blips[0]

    slide_part = shape.part
    image_part, rId = slide_part.get_or_add_image_part(image_path)
    blip.set(_qn('r:embed'), rId)

    fill = blip.getparent()
    for tag in ('a:srcRect',):
        old = fill.find(_qn(tag))
        if old is not None:
            fill.remove(old)
    if cover:
        with _Image.open(image_path) as im:
            iw, ih = im.size
        sw = shape.width or 1
        sh = shape.height or 1
        img_ar, shp_ar = iw / ih, sw / sh
        src = fill.makeelement(_qn('a:srcRect'), {})
        if img_ar > shp_ar:      # image wider than slot: crop sides
            crop = (1 - shp_ar / img_ar) / 2
            src.set('l', str(int(crop * 100000)))
            src.set('r', str(int(crop * 100000)))
        elif img_ar < shp_ar:    # image taller than slot: crop top/bottom
            crop = (1 - img_ar / shp_ar) / 2
            src.set('t', str(int(crop * 100000)))
            src.set('b', str(int(crop * 100000)))
        fill.insert(list(fill).index(blip) + 1, src)


def write_credits(prs, lines, title="Image credits"):
    """Append image attribution to the LAST slide's speaker notes --
    keeps the deck design untouched while satisfying license terms."""
    if not lines:
        return
    slide = prs.slides[-1]
    notes = slide.notes_slide.notes_text_frame
    existing = notes.text
    block = title + ":\n" + "\n".join(lines)
    notes.text = (existing + "\n\n" + block) if existing.strip() else block


def find_photo_frame(slide):
    """Locate the slide's main replaceable photo frame: the largest
    picture-filled shape that is plausibly a content image (not a
    full-slide background, not a tiny icon). Returns None if the slide
    has no such frame."""
    from pptx.oxml.ns import qn as _qn
    from pptx.util import Emu as _Emu

    def walk(shapes):
        for shp in shapes:
            if shp.shape_type == 6:
                yield from walk(shp.shapes)
            else:
                yield shp

    best, best_area = None, 0.0
    for shp in walk(slide.shapes):
        try:
            if not shp._element.findall('.//' + _qn('a:blip')):
                continue
            w, h = _Emu(shp.width).inches, _Emu(shp.height).inches
        except (AttributeError, TypeError):
            continue
        if not (2.0 <= w <= 13.0 and 1.8 <= h <= 10.0):
            continue  # backgrounds and icons
        if w * h > best_area:
            best, best_area = shp, w * h
    return best
