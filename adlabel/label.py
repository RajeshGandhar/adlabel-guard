"""The visible label: wording, size, plate and placement."""

import cv2
import numpy as np

from . import rules, text

WORDING = {
    "created": {"long": ("Created using AI", "AI से बनाया गया"), "short": ("AI-generated", "AI निर्मित")},
    "enhanced": {"long": ("Enhanced using AI", "AI से बेहतर किया गया"), "short": ("AI-enhanced", "AI संवर्धित")},
}
FG, BG = (255, 255, 255), (17, 17, 17)
HEADROOM = 1.12  # drawn a little above the minimum so ordinary export rounding does not fail it


def all_lines():
    """Every line the tool can draw, as (kind, language, text)."""
    return [(kind, lang, t) for kind, forms in WORDING.items() for pair in forms.values()
            for lang, t in zip(("en", "hi"), pair)]


def min_x_height(w, h):
    t = rules.thresholds()
    return max(t["min_x_height_ratio"] * min(w, h), t["min_x_height_px"])


def font_size(w, h):
    return round(min_x_height(w, h) * HEADROOM / text.x_height_ratio(), 1)


def _layouts(kind, size):
    """Yield plate layouts as (width, height, [(text, language, x, y)])."""
    pad, gap = round(size * 0.42), round(size * 0.28)
    for form in ("long", "short"):
        en, hi = WORDING[kind][form]
        (me, _), (mh, _) = text.mask(en, size), text.mask(hi, size)
        (he, we), (hh, wh) = me.shape, mh.shape
        stacked = (max(we, wh) + 2 * pad, he + gap + hh + 2 * pad,
                   [(en, "en", pad, pad), (hi, "hi", pad, pad + he + gap)])
        height = max(he, hh)
        row = (we + 2 * gap + wh + 2 * pad, height + 2 * pad,
               [(en, "en", pad, pad + (height - he) // 2), (hi, "hi", pad + we + 2 * gap, pad + (height - hh) // 2)])
        yield from (stacked, row)
        # Shallow banners have no room for padding.
        tight = max(2, round(size * 0.12))
        yield (we + gap + wh + 2 * tight, height + 2 * tight,
               [(en, "en", tight, tight + (height - he) // 2), (hi, "hi", tight + we + gap, tight + (height - hh) // 2)])


def _clutter(images):
    """Edge energy, so the label avoids headlines, products and faces."""
    total = 0
    for image in images:
        grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
        total = total + cv2.magnitude(cv2.Sobel(grey, cv2.CV_32F, 1, 0), cv2.Sobel(grey, cv2.CV_32F, 0, 1))
    total = np.minimum(total / len(images), 200)
    return cv2.integral(total / max(1.0, float(np.percentile(total, 95))))


def plan(images, kind="created"):
    """Choose a layout and position. Returns the label specification stored in the record."""
    images = images if isinstance(images, list) else [images]
    h, w = images[0].shape[:2]
    size = font_size(w, h)
    clutter, best = _clutter(images), None
    for rank, (pw, ph, lines) in enumerate(_layouts(kind, size)):
        if pw > w * 0.96 or ph > h * 0.96:
            continue
        xs = np.linspace(min(w * 0.08, w - pw), max(0, w - pw - w * 0.08), 5)
        ys = np.linspace(min(h * 0.08, h - ph), max(0, h - ph - h * 0.08), 9)
        for y in ys:
            for x in xs:
                x0, y0 = int(np.clip(x, 0, w - pw)), int(np.clip(y, 0, h - ph))
                x1, y1 = x0 + pw, y0 + ph
                mean = (clutter[y1, x1] - clutter[y0, x1] - clutter[y1, x0] + clutter[y0, x0]) / (pw * ph)
                # Share of the frame that a crop may remove before it reaches the label.
                inset = min(x0 / w, 1 - x1 / w, y0 / h, 1 - y1 / h)
                cost = 2.0 * mean + 1.2 * max(0.0, 0.15 - inset) + 0.10 * (y0 < h / 2) + 0.05 * rank
                if best is None or cost < best[0]:
                    best = (cost, x0, y0, pw, ph, lines)
    if best is None:
        raise ValueError(f"A readable label does not fit in a {w} x {h} creative.")
    _, x0, y0, pw, ph, lines = best
    return {
        "kind": kind, "frame": [w, h], "size": size, "plate": [x0, y0, x0 + pw, y0 + ph],
        "fg": list(FG), "bg": list(BG),
        "lines": [{"text": t, "lang": lang, "x": x0 + lx, "y": y0 + ly} for t, lang, lx, ly in lines],
    }


def draw(image, spec):
    out = image.copy()
    x0, y0, x1, y1 = spec["plate"]
    out[y0:y1, x0:x1] = spec["bg"]
    for line in spec["lines"]:
        text.draw(out, line["text"], line["x"], line["y"], spec["size"], spec["fg"])
    return out
