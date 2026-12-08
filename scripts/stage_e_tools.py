"""Stage E repair tools (final/stage_e/STAGE_E_PLAN.md, E2).

R-removal: grounded crop-edit-paste. The object's box (Florence-2-base, in source pixels)
is expanded by a context margin, the source is cropped to it, BAGEL edits only the crop,
and the edited crop is pasted back through a feathered mask over the dilated object box.
Every pixel outside the mask is the source pixel.

R-lighting: highlight-safe gamma curve, out = 255 * (in/255) ** (1/gamma), from the source.
"""

import numpy as np
from PIL import Image, ImageFilter

MIN_CROP = 192          # px; BAGEL needs some context around small objects
MASK_DILATION = 0.15    # mask = object box grown by 15% of its size on each side
MAX_BOX_FRACTION = 0.5  # boxes covering more of the image are unsupported_repair


def box_ok(box, size):
    if not box:
        return False, "no box"
    x0, y0, x1, y1 = box
    if x1 <= x0 or y1 <= y0:
        return False, "empty box"
    fraction = (x1 - x0) * (y1 - y0) / (size[0] * size[1])
    if fraction > MAX_BOX_FRACTION:
        return False, f"box covers {fraction:.0%} of the image"
    return True, None


def expand(box, size, fraction, minimum=0):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    pad_x, pad_y = fraction * w, fraction * h
    x0, x1 = x0 - pad_x, x1 + pad_x
    y0, y1 = y0 - pad_y, y1 + pad_y
    for lo, hi, limit, axis in ((x0, x1, size[0], 0), (y0, y1, size[1], 1)):
        if hi - lo < minimum:
            grow = (minimum - (hi - lo)) / 2
            lo, hi = lo - grow, hi + grow
        lo, hi = max(0, lo), min(limit, hi)
        if axis == 0:
            x0, x1 = lo, hi
        else:
            y0, y1 = lo, hi
    return [int(round(v)) for v in (x0, y0, x1, y1)]


def crop_for_edit(source, box, margin):
    """Crop rectangle (source pixels) for BAGEL: object box plus `margin` x its size per side."""
    return expand(box, source.size, margin, MIN_CROP)


def paste(source, edited_crop, crop, box, feather):
    """Paste the BAGEL-edited crop into the source through a feathered object mask.

    feather is a fraction of the object box's shorter side (Gaussian blur radius)."""
    x0, y0, x1, y1 = crop
    edited_crop = edited_crop.convert("RGB").resize((x1 - x0, y1 - y0), Image.LANCZOS)
    mask_box = expand(box, source.size, MASK_DILATION)
    mask = Image.new("L", source.size, 0)
    inner = Image.new("L", (mask_box[2] - mask_box[0], mask_box[3] - mask_box[1]), 255)
    mask.paste(inner, (mask_box[0], mask_box[1]))
    radius = max(1.0, feather * min(box[2] - box[0], box[3] - box[1]))
    mask = mask.filter(ImageFilter.GaussianBlur(radius))
    # Never let the mask reach outside the edited crop.
    crop_mask = Image.new("L", source.size, 0)
    crop_mask.paste(Image.new("L", (x1 - x0, y1 - y0), 255), (x0, y0))
    mask = Image.fromarray(np.minimum(np.asarray(mask), np.asarray(crop_mask)))
    canvas = source.convert("RGB").copy()
    layer = canvas.copy()
    layer.paste(edited_crop, (x0, y0))
    return Image.composite(layer, canvas, mask)


def gamma(source, value):
    array = np.asarray(source.convert("RGB"), dtype=np.float32) / 255.0
    out = np.power(array, 1.0 / value)
    return Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8))
