"""Draw English and Hindi text.

Pillow needs an extra system library to shape Devanagari and draws it wrongly without
one, so the text is shaped with HarfBuzz and its outlines are filled here.
"""

from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import uharfbuzz as hb

FONT_PATH = Path(__file__).parent / "data" / "fonts" / "Mukta-SemiBold.ttf"
_SHIFT = 4  # fractional bits used by cv2.fillPoly


@lru_cache(maxsize=1)
def _font():
    face = hb.Face(hb.Blob.from_file_path(str(FONT_PATH)))
    return hb.Font(face), face.upem


class _Pen:
    """Collects glyph outlines as flat polygons."""

    def __init__(self):
        self.contours = []

    def move_to(self, x, y, _=None):
        self.contours.append([(x, y)])

    def line_to(self, x, y, _=None):
        self.contours[-1].append((x, y))

    def quadratic_to(self, cx, cy, x, y, _=None):
        x0, y0 = self.contours[-1][-1]
        for i in range(1, 7):
            t = i / 6
            a, b, c = (1 - t) ** 2, 2 * t * (1 - t), t * t
            self.contours[-1].append((a * x0 + b * cx + c * x, a * y0 + b * cy + c * y))

    def cubic_to(self, c1x, c1y, c2x, c2y, x, y, _=None):
        x0, y0 = self.contours[-1][-1]
        for i in range(1, 9):
            t = i / 8
            a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
            self.contours[-1].append(
                (a * x0 + b * c1x + c * c2x + d * x, a * y0 + b * c1y + c * c2y + d * y))

    def close_path(self, _=None):
        pass


@lru_cache(maxsize=512)
def _outline(gid):
    font, _ = _font()
    pen = _Pen()
    funcs = hb.DrawFuncs()
    funcs.set_move_to_func(pen.move_to)
    funcs.set_line_to_func(pen.line_to)
    funcs.set_quadratic_to_func(pen.quadratic_to)
    funcs.set_cubic_to_func(pen.cubic_to)
    funcs.set_close_path_func(pen.close_path)
    font.draw_glyph(gid, funcs)
    return tuple(tuple(c) for c in pen.contours if len(c) > 2)


def _runs(text):
    """Split into Hindi and non-Hindi runs. HarfBuzz shapes one script at a time."""
    runs = []
    for ch in text:
        hindi = "\u0900" <= ch <= "\u097f" or ch in "\u200c\u200d"
        if ch == " " and runs:
            hindi = runs[-1][0]
        if runs and runs[-1][0] == hindi:
            runs[-1][1] += ch
        else:
            runs.append([hindi, ch])
    return runs


@lru_cache(maxsize=512)
def shape(text):
    """Return (glyphs, advance), with glyphs as (id, x, y) in font units."""
    font, _ = _font()
    x, glyphs = 0, []
    for hindi, run in _runs(text):
        buf = hb.Buffer()
        buf.add_str(run)
        buf.direction = "ltr"
        buf.script = "Deva" if hindi else "Latn"
        buf.language = "hi" if hindi else "en"
        hb.shape(font, buf)
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            glyphs.append((info.codepoint, x + pos.x_offset, pos.y_offset))
            x += pos.x_advance
    return glyphs, x


@lru_cache(maxsize=1)
def x_height_ratio():
    """Height of a lowercase x as a share of the font size."""
    ys = [y for c in _outline(shape("x")[0][0][0]) for _, y in c]
    return (max(ys) - min(ys)) / _font()[1]


def width(text, size):
    return shape(text)[1] * size / _font()[1]


@lru_cache(maxsize=96)
def mask(text, size):
    """Coverage of the text, 0 to 1, cropped to its ink. Returns (mask, ascent)."""
    glyphs, _ = shape(text)
    scale = size / _font()[1]
    placed = [[(np.array(c) + (gx, gy)) * (scale, -scale) for c in _outline(g)]
              for g, gx, gy in glyphs]
    points = np.concatenate([c for g in placed for c in g])
    lo, hi = np.floor(points.min(0)) - 1, np.ceil(points.max(0)) + 1
    w, h = (hi - lo).astype(int)
    ss = 4 if size < 80 else 2
    out = np.zeros((h * ss, w * ss), np.uint8)
    for contours in placed:  # glyphs overlap in Hindi, so each is filled on its own
        if not contours:
            continue
        one = np.zeros_like(out)
        polys = [np.round((c - lo) * ss * (1 << _SHIFT)).astype(np.int32) for c in contours]
        cv2.fillPoly(one, polys, 255, shift=_SHIFT)
        np.maximum(out, one, out=out)
    small = cv2.resize(out, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    small.setflags(write=False)
    return small, float(-lo[1])


def draw(image, text, x, y, size, color):
    """Draw text with its ink's top-left corner at (x, y), clipped to the image."""
    m, _ = mask(text, size)
    h, w = m.shape
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, image.shape[1]), min(y + h, image.shape[0])
    if x0 >= x1 or y0 >= y1:
        return image
    part = m[y0 - y:y1 - y, x0 - x:x1 - x, None]
    area = image[y0:y1, x0:x1].astype(np.float32)
    image[y0:y1, x0:x1] = np.round(area * (1 - part) + np.array(color, np.float32) * part)
    return image
