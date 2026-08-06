"""
Deterministic text fitting: measure text with the REAL fonts, then write
EXPLICIT font sizes onto every run. No autofit, no fontScale, no reliance
on any viewer recalculating anything.

WHY THE fontScale APPROACH (apply_fontscale.py) FAILED
------------------------------------------------------
Two independent failure modes, verified on real output:
1. LibreOffice (and several other renderers/export paths) IGNORE the
   normAutofit fontScale attribute entirely -> text renders full-size and
   overflows ("choked / overlapping / clipped" symptom).
2. Desktop PowerPoint DOES honor fontScale -- but the character-count
   estimation math behind the written values was wrong in both
   directions: it under-shrunk large boxes (still overflowed) and
   over-shrunk short bodies to 36-45% ("body font far too small"
   symptom). Both complaints came from the same mechanism.

THE ONLY RENDERER-PROOF MECHANISM is an explicit size on the run itself:
every viewer honors <a:rPr sz="1800"/>. So we:
  - extract the template's own embedded fonts (EOT .fntdata -> TTF) and
    measure with PIL using the actual glyph widths,
  - simulate word-wrap per paragraph at candidate sizes,
  - binary-search the largest uniform scale (relative to the template's
    designed sizes, so visual hierarchy between runs is preserved) that
    fits BOTH width and height,
  - write the resulting explicit size onto every run,
  - strip all autofit elements so no viewer second-guesses us.
"""
import io
import struct
import zipfile
from functools import lru_cache

from PIL import ImageFont
from pptx.util import Pt
from pptx.oxml.ns import qn
from lxml import etree

EMU_PER_PT = 12700
MEASURE_SCALE = 4          # measure at 4x point size for sub-pixel accuracy
WIDTH_SAFETY = 0.99        # use 99% of box width
HEIGHT_SAFETY = 0.98       # use 98% of box height
MIN_PT = 9.0               # absolute floor for annotations/captions
LINE_HEIGHT_FUDGE = 1.03   # small buffer over font-metric line height

# --- readability floors by text role ------------------------------------
# Cam's rule: nothing readable-as-body should render below 22pt. Only text
# the pipeline explicitly classifies as an image caption / annotation may
# go smaller (down to MIN_PT). Titles have no floor (they only ever shrink
# when genuinely enormous, and never below body anyway).
BODY_MIN_PT = 22.0         # hard floor for body text
ANNOTATION_MIN_PT = 14.0   # captions / annotations / fine print
TITLE_MIN_PT = 22.0        # titles won't be pushed below this either

# A frame's role is read from a marker the fill layer sets on the shape
# (see fill_logic.mark_role), falling back to a size-based guess so even
# un-marked templates get sensible floors.
ROLE_FLOORS = {
    "title": TITLE_MIN_PT,
    "body": BODY_MIN_PT,
    "annotation": ANNOTATION_MIN_PT,
    "caption": ANNOTATION_MIN_PT,
}


def _role_floor(text_frame, largest_size):
    """Minimum point size allowed for this frame, by its role."""
    role = None
    body = text_frame._txBody
    bodyPr = body.find(qn("a:bodyPr"))
    if bodyPr is not None:
        role = bodyPr.get("data-role")  # set by fill_logic.mark_role
    if role in ROLE_FLOORS:
        return ROLE_FLOORS[role]

    # Heuristic fallback when unmarked.
    box_w, box_h = _box_dims_pt(text_frame)
    text = text_frame.text.strip()
    char_count = len(text)

    #  - very large text is a title/heading
    if largest_size >= 40:
        return TITLE_MIN_PT
    #  - small box holding short text is a button / label / pill / caption
    #    (e.g. "View Answer", "01", a nav chip) -- forcing 22pt breaks these,
    #    so allow annotation floor. "Small" = under ~1.6in tall AND either
    #    physically narrow or holding very little text.
    if box_h is not None and box_h < 115:  # < ~1.6in tall
        if (box_w is not None and box_w < 200) or char_count <= 24:
            return ANNOTATION_MIN_PT
    #  - everything else is body: the safe, readable default
    return BODY_MIN_PT


# --------------------------------------------------------------------------
# Font registry: family name -> TTF bytes, sourced from the template's own
# embedded fonts. PowerPoint embeds fonts as EOT-wrapped TTFs (.fntdata).
# --------------------------------------------------------------------------
class FontRegistry:
    def __init__(self):
        self._fonts = {}          # (family_lower, bold) -> ttf bytes
        self._fallback = None     # DejaVuSans bytes
        self.warnings = []

    @classmethod
    def from_pptx(cls, pptx_path):
        reg = cls()
        try:
            with zipfile.ZipFile(pptx_path) as z:
                for name in z.namelist():
                    if name.startswith("ppt/fonts/") and name.endswith(".fntdata"):
                        ttf = _eot_to_ttf(z.read(name))
                        if ttf:
                            fam, bold = _font_identity(ttf)
                            if fam:
                                reg._fonts[(fam.lower(), bold)] = ttf
        except Exception as e:  # never let font loading kill generation
            reg.warnings.append(f"font extraction failed: {e}")
        return reg

    def get(self, family, bold, size_pt):
        key_exact = ((family or "").lower(), bool(bold))
        ttf = self._fonts.get(key_exact)
        if ttf is None:
            # regular<->bold same-family fallback before generic fallback
            ttf = self._fonts.get(((family or "").lower(), not bold))
        if ttf is None:
            ttf = self._get_fallback()
        return _load_pil_font(id(ttf), ttf, int(round(size_pt * MEASURE_SCALE)))

    def _get_fallback(self):
        if self._fallback is None:
            import glob
            for pattern in ("/usr/share/fonts/**/DejaVuSans.ttf",
                            "/usr/share/fonts/**/LiberationSans-Regular.ttf",
                            "/usr/share/fonts/**/*.ttf"):
                hits = glob.glob(pattern, recursive=True)
                if hits:
                    self._fallback = open(hits[0], "rb").read()
                    break
        return self._fallback

    def has(self, family, bold=False):
        return ((family or "").lower(), bool(bold)) in self._fonts


def _eot_to_ttf(data):
    """EOT header: uint32 EOTSize, uint32 FontDataSize, ...; the raw font
    is the last FontDataSize bytes (uncompressed EOTs, which is what
    PowerPoint writes)."""
    try:
        _, font_size = struct.unpack("<II", data[:8])
        ttf = data[-font_size:]
        if ttf[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
            return ttf
    except Exception:
        pass
    return None


def _font_identity(ttf_bytes):
    """(family, is_bold) from the name/OS2 tables, without fontTools dep
    at runtime -- PIL can give us the family via getname()."""
    try:
        f = ImageFont.truetype(io.BytesIO(ttf_bytes), 20)
        family, style = f.getname()
        return family, "bold" in (style or "").lower()
    except Exception:
        return None, False


@lru_cache(maxsize=256)
def _load_pil_font(_cache_key, ttf_bytes, size_px):
    if ttf_bytes is None:
        return ImageFont.load_default(size_px)
    return ImageFont.truetype(io.BytesIO(ttf_bytes), size_px)


# --------------------------------------------------------------------------
# Measurement
# --------------------------------------------------------------------------
def _run_style(run, inherited_size_pt):
    size = run.font.size.pt if run.font.size else inherited_size_pt
    family = run.font.name
    bold = bool(run.font.bold)
    return size, family, bold


def _paragraph_segments(paragraph, default_size=18.0):
    """[(text, size_pt, family, bold)] for a paragraph's runs."""
    segs = []
    for r in paragraph.runs:
        size, family, bold = _run_style(r, default_size)
        segs.append((r.text, size, family, bold))
    return segs


def _wrapped_height(segs, scale, box_w_pt, registry, ln_spec=None):
    """Simulate word-wrap for one paragraph at `scale`; return
    (height_pt, fits_width). Mixed-run paragraphs measure each word with
    its own run's font."""
    words = []  # (word_text, font, line_height_pt, space_w_pt)
    max_line_h = 0.0
    for text, size_pt, family, bold in segs:
        eff = size_pt * scale
        font = registry.get(family, bold, eff)
        asc, desc = font.getmetrics()
        metric_h = (asc + desc) / MEASURE_SCALE * LINE_HEIGHT_FUDGE
        if ln_spec and ln_spec[0] == "pts":
            # fixed spacing: applied XML value is scaled by `scale` too
            line_h = ln_spec[1] * scale
        elif ln_spec and ln_spec[0] == "pct":
            line_h = metric_h * ln_spec[1]
        else:
            line_h = metric_h
        max_line_h = max(max_line_h, line_h)
        space_w = font.getlength(" ") / MEASURE_SCALE
        for w in text.split(" "):
            words.append((w, font, line_h, space_w))
    if not words:
        return max(max_line_h, 12.0 * scale), True

    limit = box_w_pt * WIDTH_SAFETY
    lines = 1
    cur = 0.0  # current line's used width
    fits_width = True
    for w, font, line_h, space_w in words:
        w_w = font.getlength(w) / MEASURE_SCALE
        if w_w > limit:
            fits_width = False  # single unbreakable word wider than box
        if cur == 0.0:
            cur = w_w
        elif cur + space_w + w_w <= limit:
            cur += space_w + w_w
        else:
            lines += 1
            cur = w_w
    return lines * max_line_h, fits_width


def _frame_height_at(paras_segs, scale, box_w_pt, registry, para_spacing_pts,
                     line_specs):
    total = 0.0
    fits_w = True
    for segs, (before, after), ln_spec in zip(paras_segs, para_spacing_pts,
                                              line_specs):
        h, fw = _wrapped_height(segs, scale, box_w_pt, registry, ln_spec)
        total += h + (before + after) * scale
        fits_w = fits_w and fw
    return total, fits_w


def _para_line_spec(paragraph):
    """('pts', value) for fixed line spacing, ('pct', factor) for
    percentage spacing, or None for font-metric default."""
    pPr = paragraph._pPr
    if pPr is None:
        return None
    ln = pPr.find(qn("a:lnSpc"))
    if ln is None:
        return None
    pts = ln.find(qn("a:spcPts"))
    if pts is not None and pts.get("val"):
        return ("pts", int(pts.get("val")) / 100.0)
    pct = ln.find(qn("a:spcPct"))
    if pct is not None and pct.get("val"):
        return ("pct", int(pct.get("val")) / 100000.0)
    return None


def _para_spacing(paragraph):
    pPr = paragraph._pPr
    before = after = 0.0
    if pPr is not None:
        for tag, slot in (("a:spcBef", 0), ("a:spcAft", 1)):
            el = pPr.find(qn(tag))
            if el is not None:
                pts = el.find(qn("a:spcPts"))
                if pts is not None and pts.get("val"):
                    val = int(pts.get("val")) / 100.0
                    if slot == 0:
                        before = val
                    else:
                        after = val
    return before, after


def _box_dims_pt(text_frame):
    sp = text_frame._txBody.getparent()
    xfrm = sp.find(qn("p:spPr") + "/" + qn("a:xfrm"))
    if xfrm is None:
        return None, None
    ext = xfrm.find(qn("a:ext"))
    if ext is None:
        return None, None
    w = int(ext.get("cx", 0)) / EMU_PER_PT
    h = int(ext.get("cy", 0)) / EMU_PER_PT

    # Walk ancestor groups: a child shape's coordinates live in the group's
    # child space; if the group is scaled (ext != chExt), rendered size
    # differs from the raw cx/cy. Multiply through every ancestor's factor.
    node = sp.getparent()
    while node is not None and node.tag == qn("p:grpSp"):
        gx = node.find(qn("p:grpSpPr") + "/" + qn("a:xfrm"))
        if gx is not None:
            g_ext = gx.find(qn("a:ext"))
            g_ch = gx.find(qn("a:chExt"))
            if g_ext is not None and g_ch is not None:
                try:
                    sx = int(g_ext.get("cx")) / max(1, int(g_ch.get("cx")))
                    sy = int(g_ext.get("cy")) / max(1, int(g_ch.get("cy")))
                    w *= sx
                    h *= sy
                except (TypeError, ValueError):
                    pass
        node = node.getparent()
    bodyPr = text_frame._txBody.find(qn("a:bodyPr"))
    if bodyPr is not None:
        w -= (int(bodyPr.get("lIns", 91440)) + int(bodyPr.get("rIns", 91440))) / EMU_PER_PT
        h -= (int(bodyPr.get("tIns", 45720)) + int(bodyPr.get("bIns", 45720))) / EMU_PER_PT
    return max(w, 1.0), max(h, 1.0)


def _strip_autofit(text_frame):
    bodyPr = text_frame._txBody.find(qn("a:bodyPr"))
    if bodyPr is None:
        return
    for tag in ("a:normAutofit", "a:spAutoFit", "a:noAutofit"):
        el = bodyPr.find(qn(tag))
        if el is not None:
            bodyPr.remove(el)
    etree.SubElement(bodyPr, qn("a:noAutofit"))


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------
def fit_text_frame(text_frame, registry, max_pt=None, min_pt=None,
                   grow_bounds=None):
    """Fit text to its box the RIGHT way round:

    1. If it already fits at full size, done.
    2. If not, try GROWING the box downward into free space first
       (grow_bounds = max bottom in EMU the box may reach), because a
       reader would rather have a taller box than shrunken text.
    3. Only then shrink -- and never below the frame's role floor
       (22pt for body). If it still won't fit at the floor, stop at the
       floor and report fitted=False so QA flags it, instead of silently
       crushing the text to an unreadable size.

    max_pt: optional cap on the largest run.
    min_pt: explicit floor override; otherwise derived from the frame role.
    grow_bounds: optional max bottom edge (EMU) the box may grow to.
    """
    if not text_frame.text.strip():
        return {"scale": 1.0, "fitted": True, "skipped": "empty"}

    box_w, box_h = _box_dims_pt(text_frame)
    if not box_w or not box_h:
        return {"scale": 1.0, "fitted": True, "skipped": "no-geometry"}

    paras = list(text_frame.paragraphs)
    paras_segs = [_paragraph_segments(p) for p in paras]
    spacing = [_para_spacing(p) for p in paras]
    line_specs = [_para_line_spec(p) for p in paras]

    sizes = [s for segs in paras_segs for (_, s, _, _) in segs if s]
    if not sizes:
        return {"scale": 1.0, "fitted": True, "skipped": "no-runs"}
    largest = max(sizes)

    if min_pt is None:
        min_pt = _role_floor(text_frame, largest)

    start_scale = min(1.0, (max_pt / largest)) if max_pt else 1.0
    floor_scale = min(start_scale, min_pt / largest)

    def height_at(scale, bw=box_w):
        return _frame_height_at(paras_segs, scale, bw, registry, spacing,
                                line_specs)[0]

    def fits(scale, bh=box_h, bw=box_w):
        h, fw = _frame_height_at(paras_segs, scale, bw, registry, spacing,
                                 line_specs)
        return h <= bh * HEIGHT_SAFETY and fw

    grew_to = None
    if fits(start_scale):
        final = start_scale
        fitted = True
    else:
        # --- STEP 2: try growing the box downward before shrinking ---
        needed_h = height_at(start_scale) / HEIGHT_SAFETY
        if grow_bounds is not None:
            sp = text_frame._txBody.getparent()
            xfrm = sp.find(qn("p:spPr") + "/" + qn("a:xfrm"))
            if xfrm is not None:
                off = xfrm.find(qn("a:off"))
                ext = xfrm.find(qn("a:ext"))
                if off is not None and ext is not None:
                    top_emu = int(off.get("y", 0))
                    room_emu = grow_bounds - top_emu
                    needed_emu = int(needed_h * EMU_PER_PT)
                    if needed_emu <= room_emu and needed_emu > int(ext.get("cy", 0)):
                        ext.set("cy", str(needed_emu))
                        box_h = needed_emu / EMU_PER_PT
                        grew_to = round(box_h)

        if fits(start_scale):
            final = start_scale
            fitted = True
        else:
            # --- STEP 3: shrink, but not past the role floor ---
            lo, hi = floor_scale, start_scale
            for _ in range(24):
                mid = (lo + hi) / 2
                if fits(mid):
                    lo = mid
                else:
                    hi = mid
            final = lo
            fitted = fits(final)

    # write explicit sizes. Round DOWN to the nearest 0.5pt (never up):
    # rounding up can re-break a fit the binary search just found (e.g.
    # 34.86 -> 35.0 makes text wrap again). Floor keeps the guarantee.
    import math
    applied_min = None
    for p, segs in zip(paras, paras_segs):
        for run, (_, orig_size, _, _) in zip(p.runs, segs):
            new = max(min_pt, math.floor(orig_size * final * 2) / 2)
            run.font.size = Pt(new)
            applied_min = new if applied_min is None else min(applied_min, new)
        if final < 1.0 and p._pPr is not None:
            for tag in ("a:lnSpc", "a:spcBef", "a:spcAft"):
                el = p._pPr.find(qn(tag))
                if el is not None:
                    pts = el.find(qn("a:spcPts"))
                    if pts is not None and pts.get("val"):
                        pts.set("val", str(max(100, int(int(pts.get("val")) * final))))

    _strip_autofit(text_frame)
    # 'overflow' means: could not fit even at the role floor AFTER any
    # growth. It is advisory -- save_deck's verify rounds may still resolve
    # it by growing a neighbour or re-fitting. The auditor on the SAVED
    # file is the source of truth, not this per-call flag.
    return {"scale": round(final, 3), "fitted": fitted,
            "min_applied_pt": applied_min, "grew_to_pt": grew_to,
            "floor_pt": min_pt, "box": (round(box_w), round(box_h)),
            "overflow": (not fitted) and final <= floor_scale + 1e-6}


def measure_frame(text_frame, registry):
    """(text_height_pt, box_height_pt, largest_run_pt) at current sizes,
    using the same model as fitting -- or (None, None, None) if the frame
    has no measurable geometry/runs."""
    box_w, box_h = _box_dims_pt(text_frame)
    if not box_w or not box_h:
        return None, None, None
    paras = list(text_frame.paragraphs)
    paras_segs = [_paragraph_segments(p) for p in paras]
    sizes = [s for segs in paras_segs for (_, s, _, _) in segs if s]
    if not sizes:
        return None, None, None
    spacing = [_para_spacing(p) for p in paras]
    specs = [_para_line_spec(p) for p in paras]
    th, _ = _frame_height_at(paras_segs, 1.0, box_w, registry, spacing, specs)
    return th, box_h, max(sizes)
