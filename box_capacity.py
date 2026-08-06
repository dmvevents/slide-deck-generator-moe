"""
Computes the REAL capacity of a text box -- how much text it can actually
hold before either shrinking below a readable font size, or (for boxes
with a close neighbor) growing into another box.

This replaces guessed "max N characters" numbers in schema files with
numbers calculated from the template's actual geometry. It's the
calculator half of the fit-checking system -- see validate_and_fix.py
for the other half (the LLM-rewrite loop that uses these numbers).

WHY THIS EXISTS
----------------
LLMs are unreliable at self-policing character limits (see
docs/generation_rules.md -- routinely 20-40% over even when told a limit
is a hard requirement). Rather than trust the model's judgment on fit,
this computes fit deterministically and only asks the model to do what
it's actually good at: rewriting text to a target length.
"""
from pptx import Presentation
from pptx.util import Pt


# Never shrink a box's font below this, no matter how much text is
# requested to fit -- past this point, flag for manual review instead
# of producing illegibly small text.
MIN_READABLE_PT = 12


def get_box_capacity(shape, min_font_pt=MIN_READABLE_PT, vertical_margin_in=0.0, font_override_pt=None):
    """
    Returns dict: {
        'current_font_pt': the font size currently set on the box,
        'max_chars_at_current_font': best-effort estimate of how much text
            fits at the CURRENT font size without shrinking or overflowing,
        'max_chars_at_min_font': the absolute ceiling -- how much text
            could fit if the font shrinks all the way to min_font_pt,
        'usable_height_in': box height minus any reserved margin (for
            boxes with a close neighbor below -- see find_close_neighbors),
    }

    font_override_pt: use this if the fill script sets a different font
    size than whatever is currently saved in the template (e.g. ELA's
    outcomes box is explicitly set to 16pt at fill time regardless of
    the template's raw default) -- otherwise the calculator will compute
    capacity for the wrong font size.
    """
    if shape.width is None or shape.height is None:
        return None

    box_w_pt = shape.width / 12700
    box_h_in = shape.height / 914400
    usable_h_in = max(0.1, box_h_in - vertical_margin_in)
    usable_h_pt = usable_h_in * 72

    font_sizes = [r.font.size.pt for para in shape.text_frame.paragraphs
                  for r in para.runs if r.font.size]
    current_font = font_override_pt or (font_sizes[0] if font_sizes else 18)

    def chars_that_fit(font_pt):
        avg_char_w_pt = font_pt * 0.5  # rough average glyph width
        chars_per_line = max(1, box_w_pt / avg_char_w_pt)
        line_height_pt = font_pt * 1.2
        num_lines = max(1, int(usable_h_pt / line_height_pt))
        return int(chars_per_line * num_lines)

    return {
        "current_font_pt": current_font,
        "max_chars_at_current_font": chars_that_fit(current_font),
        "max_chars_at_min_font": chars_that_fit(min_font_pt),
        "usable_height_in": usable_h_in,
    }


def find_close_neighbors(slide, shape, threshold_in=0.3):
    """
    Returns list of shapes on the same slide whose top edge sits within
    threshold_in of this shape's bottom edge -- i.e. boxes at real risk
    of collision if this shape's text grows. This is what makes a field
    like ELA's goal_statement need a TIGHTER limit than its own box
    height would otherwise suggest.
    """
    if shape.top is None or shape.height is None:
        return []
    my_bottom_in = (shape.top + shape.height) / 914400
    neighbors = []
    for other in slide.shapes:
        if other is shape or other.top is None:
            continue
        other_top_in = other.top / 914400
        gap = other_top_in - my_bottom_in
        if -0.5 < gap < threshold_in:  # negative gap = already overlapping
            neighbors.append((other, gap))
    return neighbors


def audit_template(template_path, box_names_to_check):
    """
    Prints a capacity report for a list of (slide_index, box_name) pairs.
    Use this to generate REAL char limits for a schema.json instead of
    guessing them.
    """
    prs = Presentation(template_path)
    slides = list(prs.slides)

    for slide_idx, box_name in box_names_to_check:
        slide = slides[slide_idx]
        shape = next((s for s in slide.shapes if s.name == box_name), None)
        if not shape:
            print(f"Slide {slide_idx+1} {box_name}: NOT FOUND")
            continue

        neighbors = find_close_neighbors(slide, shape)
        margin = 0.0
        if neighbors:
            closest_gap = min(gap for _, gap in neighbors)
            # reserve extra margin if a neighbor is uncomfortably close
            margin = max(0.0, 0.3 - closest_gap)

        cap = get_box_capacity(shape, vertical_margin_in=margin)
        if not cap:
            continue

        warn = " <-- HAS CLOSE NEIGHBOR(S), reduced usable height" if neighbors else ""
        print(f"Slide {slide_idx+1} {box_name}: current_font={cap['current_font_pt']}pt "
              f"safe_limit={cap['max_chars_at_current_font']} chars, "
              f"absolute_max={cap['max_chars_at_min_font']} chars{warn}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python box_capacity.py path/to/template.pptx")
        sys.exit(1)

    # Example: audit ELA slide 1's title/outcomes pair specifically
    audit_template(sys.argv[1], [(0, "TextBox 3"), (0, "TextBox 4")])
