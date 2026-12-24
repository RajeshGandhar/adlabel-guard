"""Decide from pixels whether the label can be read.

The wording is known, so this does not read text in general. It finds a known line,
then measures four things: letter height, contrast, how much is inside the frame, and
how well each part of the line still looks like its letters. The last one catches blur,
stickers and busy backgrounds.
"""

import cv2
import numpy as np

from . import rules, text
from .label import all_lines, min_x_height

MIN_CELL_MATCH = 0.62   # tuned on development seeds only, see DECISIONS.md
MIN_VISIBLE = 0.97
SIZE_TOLERANCE = 0.97   # one pixel of rounding on a 26 pixel letter
FIND_AT = 0.55
SEARCH_AT = 7.0         # letter height in pixels at which the picture is searched


def _linear(c):
    c = np.clip(np.asarray(c, np.float64) / 255, 0, 1)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def contrast(fg, bg):
    """WCAG contrast ratio of two BGR colours."""
    a, b = (float(_linear(c) @ (0.0722, 0.7152, 0.2126)) for c in (fg, bg))
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def _grey(image):
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)


def _template(line_text, size, stretch=1.0):
    m, _ = text.mask(line_text, round(float(size), 2))
    if abs(stretch - 1) > 0.01:
        m = cv2.resize(m, (max(4, round(m.shape[1] * stretch)), m.shape[0]), interpolation=cv2.INTER_AREA)
    return cv2.copyMakeBorder(np.ascontiguousarray(m), 1, 1, 1, 1, cv2.BORDER_CONSTANT)


def _best(grey, template):
    if grey.shape[0] < template.shape[0] or grey.shape[1] < template.shape[1]:
        return 0.0, (0, 0)
    score = cv2.matchTemplate(grey, template, cv2.TM_CCOEFF_NORMED)
    lo, hi, lo_at, hi_at = cv2.minMaxLoc(score)
    return (hi, hi_at) if hi >= -lo else (-lo, lo_at)


def _measure(image, grey, line_text, box, size, stretch, frame):
    """Fine-tune the position near `box` = (x, y), then measure the line."""
    x, y = box
    reach = max(3, int(size * 0.22))
    best = (0.0, None)
    # A 1% error in size moves the last letter of a long line by several pixels,
    # so the size is narrowed down in three passes.
    tried = [0.94, 0.97, 1.0, 1.03, 1.06, None, 0.010, -0.010, None, 0.004, -0.004]
    centre = 0.0
    for scale in tried:
        if scale is None:
            if best[1] is None:
                break
            centre = best[1][3]
            continue
        scale += centre
        t = _template(line_text, size * scale, stretch)
        th, tw = t.shape
        x0, y0 = int(round(x)) - reach, int(round(y)) - reach
        if x0 + tw + 2 * reach < 0 or y0 + th + 2 * reach < 0 or x0 > grey.shape[1] or y0 > grey.shape[0]:
            break
        # Outside the frame there is nothing to read; extend with the edge pixels.
        ix0, iy0 = max(x0, 0), max(y0, 0)
        ix1, iy1 = min(x0 + tw + 2 * reach, grey.shape[1]), min(y0 + th + 2 * reach, grey.shape[0])
        if ix1 - ix0 < 3 or iy1 - iy0 < 3:
            break
        window = cv2.copyMakeBorder(
            grey[iy0:iy1, ix0:ix1], iy0 - y0, y0 + th + 2 * reach - iy1,
            ix0 - x0, x0 + tw + 2 * reach - ix1, cv2.BORDER_REPLICATE)
        score, at = _best(window, t)
        if score > best[0]:
            best = (score, (x0 + at[0], y0 + at[1], t, scale))
    t_min = rules.thresholds()["min_contrast"]
    if best[1] is None:
        return {"text": line_text, "readable": False, "visible": 0.0, "match": 0.0, "contrast": 1.0,
                "x_height": 0.0, "size_ok": False, "contrast_ok": False, "reasons": ["outside the frame"]}
    score, (bx, by, t, scale) = best
    th, tw = t.shape
    height, width = grey.shape
    vx = max(0, min(bx + tw - 1, width) - max(bx + 1, 0)) / (tw - 2)
    vy = max(0, min(by + th - 1, height) - max(by + 1, 0)) / (th - 2)
    visible = min(1.0, vx * vy)

    cells = max(3, round(tw / (th * 1.1)))
    edges = np.linspace(0, tw, cells + 1).astype(int)
    worst_match, worst_contrast = 1.0, 21.0
    for a, b in zip(edges, edges[1:]):
        ix0, ix1 = max(bx + a, 0), min(bx + b, width)
        iy0, iy1 = max(by, 0), min(by + th, height)
        if ix1 - ix0 < 0.5 * (b - a) or iy1 - iy0 < 0.5 * th:
            continue  # counted through `visible`
        m = t[iy0 - by:iy1 - by, ix0 - bx:ix1 - bx].ravel()
        if m.std() < 0.05:
            continue
        patch = image[iy0:iy1, ix0:ix1].reshape(-1, 3).astype(np.float32)
        mc = m - m.mean()
        slope = mc @ patch / (mc @ mc)
        base = patch.mean(0) - slope * m.mean()
        g = grey[iy0:iy1, ix0:ix1].ravel()
        gc = g - g.mean()
        match = abs(float(mc @ gc)) / (float(np.sqrt((mc @ mc) * (gc @ gc))) + 1e-6)
        worst_match = min(worst_match, match)
        worst_contrast = min(worst_contrast, contrast(np.clip(base + slope, 0, 255), np.clip(base, 0, 255)))

    x_height = text.x_height_ratio() * size * scale
    size_ok = x_height >= SIZE_TOLERANCE * min_x_height(*frame)
    contrast_ok = worst_contrast >= t_min
    reasons = []
    if visible < MIN_VISIBLE:
        reasons.append("cut off")
    if not size_ok:
        reasons.append("too small")
    if not contrast_ok:
        reasons.append("low contrast")
    if worst_match < MIN_CELL_MATCH:
        reasons.append("covered, blurred or on a busy background")
    return {"text": line_text, "readable": not reasons, "visible": round(visible, 3),
            "match": round(worst_match, 3), "contrast": round(worst_contrast, 2),
            "x_height": round(x_height, 1), "size_ok": size_ok, "contrast_ok": contrast_ok,
            "reasons": reasons, "box": [int(bx), int(by), int(bx + tw), int(by + th)]}


def _report(kind, lines, need_all):
    good = [line for line in lines if line["readable"]]
    readable = bool(lines) and (len(good) == len(lines) if need_all else bool(good))
    if readable:
        summary = "The label can be read."
    elif not lines:
        summary = "No label was found."
    else:
        reasons = sorted({r for line in lines for r in line["reasons"]})
        summary = "The label cannot be read: " + ", ".join(reasons) + "."
    return {"readable": readable, "kind": kind, "lines": lines, "summary": summary}


def check_known(image, spec, affine, content=None):
    """Check the label recorded in `spec`. `affine` maps the signed frame to this image.

    `content` is the size of the ad inside the image. A screenshot is judged against
    the ad's own size, not the size of the phone around it.
    """
    grey = _grey(image)
    affine = np.asarray(affine, np.float64)
    sx, sy = float(np.hypot(*affine[:, 0])), float(np.hypot(*affine[:, 1]))
    frame = content or (image.shape[1], image.shape[0])
    lines = []
    for line in spec["lines"]:
        x, y = affine @ (line["x"], line["y"], 1.0)
        lines.append(dict(_measure(image, grey, line["text"], (x - 1, y - 1), spec["size"] * sy,
                                   sx / sy, frame), lang=line["lang"]))
    return _report(spec["kind"], lines, need_all=True)


def search(image):
    """Look for any wording the tool knows, with no record to say where it is."""
    h, w = image.shape[:2]
    grey = _grey(image)
    smallest = min_x_height(w, h)
    base = SEARCH_AT / text.x_height_ratio()
    found = []
    for step in range(22):
        x_height = smallest * 0.55 * 1.11 ** step
        factor = SEARCH_AT / x_height
        if factor > 2.0:
            continue
        small = cv2.resize(grey, None, fx=factor, fy=factor,
                           interpolation=cv2.INTER_AREA if factor < 1 else cv2.INTER_LINEAR)
        for kind, lang, line_text in all_lines():
            score, (x, y) = _best(small, _template(line_text, base))
            if score >= FIND_AT:
                found.append((score, kind, lang, line_text, x / factor, y / factor, x_height / text.x_height_ratio()))
    # Two wordings can share most of their letters ("Created using AI", "Enhanced using AI"),
    # so measure the best place for each wording before choosing between them.
    found.sort(reverse=True, key=lambda f: f[0])
    measured, seen = [], set()
    for _, kind, lang, line_text, x, y, size in found:
        if line_text in seen:
            continue
        seen.add(line_text)
        line = _measure(image, grey, line_text, (x, y), size, 1.0, (w, h))
        if line["match"] >= 0.35:
            measured.append(dict(line, lang=lang, kind=kind))
    measured.sort(reverse=True, key=lambda line: line["match"])
    lines = []
    for line in measured:
        if line["kind"] == measured[0]["kind"] and line["lang"] not in [chosen["lang"] for chosen in lines]:
            lines.append(line)
    return _report(lines[0]["kind"] if lines else None, lines, need_all=False)
