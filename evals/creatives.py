"""Generated ad creatives. Everything is drawn from a seed, so nothing needs a licence.

`brand` fixes palette, layout, logo and button; `scene` fixes background, product and
words. A lookalike keeps the brand and size of a registered ad and changes the scene.
"""

import cv2
import numpy as np

from adlabel import text

SIZES = [  # width, height, share of the test set
    (1080, 1080, 5), (1080, 1350, 4), (1080, 1920, 4), (1200, 628, 3), (1920, 1080, 2),
    (300, 250, 2), (336, 280, 1), (728, 90, 2), (970, 250, 1), (160, 600, 1), (300, 600, 1), (320, 100, 1),
    (320, 50, 1),
]
_DECK = [(w, h) for w, h, n in SIZES for _ in range(n)]
HEADLINES = ["Glow that lasts", "Monsoon sale is here", "Built for long days", "Taste the morning",
             "Two for one this week", "Walk on clouds", "Fresh every single day", "Your home, brighter",
             "Ride further", "Sound you can feel", "नई शुरुआत, नया अंदाज़", "हर दिन ताज़गी", "त्योहार की खुशियाँ",
             "घर जैसा स्वाद", "Small price, big smile", "Ready in five minutes", "Pack light, go far", "सेहत पहले"]
BRANDS = ["Norvik", "Asharo", "Pelmora", "Zentiva Co", "Kirana Lane", "Ombrella", "Tarang", "Velour & Oak",
          "Junipero", "Saffrona", "Bluetide", "Maati"]
BUTTONS = ["Shop now", "Know more", "अभी खरीदें", "Book today", "Try it free"]


def size_of(index):
    return _DECK[index % len(_DECK)]


def _colour(rng, sat=(60, 220), val=(60, 240)):
    hsv = np.uint8([[[rng.integers(0, 180), rng.integers(*sat), rng.integers(*val)]]])
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0, 0].astype(np.float32)


def _noise(rng, w, h, octaves=6):
    out = np.zeros((h, w), np.float32)
    for o in range(octaves):
        n = 2 ** (o + 1)
        cells = rng.random((max(2, round(n * h / max(w, h)) + 1), max(2, round(n * w / max(w, h)) + 1)))
        out += cv2.resize(cells.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) * 0.62 ** o
    return (out - out.min()) / (np.ptp(out) + 1e-6)


def _background(rng, w, h):
    kind = rng.choice(["clouds", "bokeh", "city", "lowpoly", "weave", "studio"], p=[.25, .15, .2, .15, .1, .15])
    a, b, c = _colour(rng), _colour(rng), _colour(rng)
    n = _noise(rng, w, h)[..., None]
    img = a * (1 - n) + b * n
    s = min(w, h)
    if kind == "clouds":
        m = _noise(rng, w, h, 8)[..., None]
        img = img * (1 - m ** 2) + c * m ** 2
    elif kind == "bokeh":
        layer = img.copy()
        for _ in range(rng.integers(20, 60)):
            cv2.circle(layer, (int(rng.integers(0, w)), int(rng.integers(0, h))), int(s * rng.uniform(.02, .12)),
                       _colour(rng, (20, 160), (160, 255)).tolist(), -1, cv2.LINE_AA)
        img = img * .5 + layer * .5
    elif kind == "city":
        x, base = 0, int(h * rng.uniform(.6, .95))
        while x < w:
            bw, bh = int(s * rng.uniform(.06, .2)) + 2, int(h * rng.uniform(.15, .6))
            tone = (a * rng.uniform(.2, .8)).tolist()
            cv2.rectangle(img, (x, base - bh), (x + bw, h), tone, -1)
            step = max(4, bw // 5)
            for wy in range(base - bh + step, h, step * 2):
                for wx in range(x + step // 2, x + bw - step // 2, step):
                    if rng.random() < .55:
                        cv2.rectangle(img, (wx, wy), (wx + step // 2, wy + step), c.tolist(), -1)
            x += bw
    elif kind == "lowpoly":
        pts = np.stack([rng.uniform(-.1, 1.1, 90) * w, rng.uniform(-.1, 1.1, 90) * h], 1)
        for _ in range(110):
            tri = pts[rng.choice(90, 3, replace=False)]
            centre = tri.mean(0)
            tri = centre + (tri - centre) * .45
            tone = (a * rng.random() + b * rng.random()).clip(0, 255).tolist()
            cv2.fillPoly(img, [tri.astype(np.int32)], tone, cv2.LINE_AA)
    elif kind == "weave":
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        f, t = rng.uniform(18, 60) / s, rng.uniform(0, np.pi)
        warp = 6 * _noise(rng, w, h, 4)
        wave = np.sin((xx * np.cos(t) + yy * np.sin(t)) * f * 2 + warp) * np.sin((yy * np.cos(t) - xx * np.sin(t)) * f)
        img += wave[..., None] * 38
    else:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.hypot((xx - w * rng.uniform(.2, .8)) / w, (yy - h * rng.uniform(.2, .8)) / h)[..., None]
        img = img * .3 + (a * .4 + 150) * (1 - d) * .7
    grain = rng.normal(0, rng.uniform(1, 5), (h, w, 1)).astype(np.float32)
    return np.clip(img + grain, 0, 255).astype(np.float32)


def _product(img, rng, cx, cy, r):
    """A shaded object with its own pattern, standing in for a pack shot."""
    r = max(6, int(r))
    size = 2 * r + 1
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32) / r
    kind = rng.integers(0, 4)
    if kind == 0:
        mask = xx ** 2 + yy ** 2 < .92
    elif kind == 1:
        mask = ((np.abs(xx) < .42) & (yy > -.45) & (yy < .95)) | ((np.abs(xx) < .16) & (yy > -.95) & (yy <= -.45))
    elif kind == 2:
        mask = (np.abs(xx) < .85) & (np.abs(yy) < .6)
    else:
        angle, radius = np.arctan2(yy, xx), np.hypot(xx, yy)
        mask = radius < .62 + .25 * np.sin(angle * rng.integers(3, 8) + rng.uniform(0, 6))
    a, b = _colour(rng), _colour(rng)
    pattern = _noise(rng, size, size, 5)
    pattern = (np.sin(pattern * rng.uniform(8, 40)) > 0).astype(np.float32)[..., None]
    light = np.clip(1.05 - .45 * xx - .35 * yy, .3, 1.5)[..., None]
    body = np.clip((a * pattern + b * (1 - pattern)) * light, 0, 255)
    alpha = cv2.GaussianBlur(mask.astype(np.float32), (3, 3), 0)[..., None]
    x0, y0 = int(cx) - r, int(cy) - r
    h, w = img.shape[:2]
    ix0, iy0, ix1, iy1 = max(x0, 0), max(y0, 0), min(x0 + size, w), min(y0 + size, h)
    if ix0 >= ix1 or iy0 >= iy1:
        return
    s = np.s_[iy0 - y0:iy1 - y0, ix0 - x0:ix1 - x0]
    img[iy0:iy1, ix0:ix1] = img[iy0:iy1, ix0:ix1] * (1 - alpha[s]) + body[s] * alpha[s]


def _write(img, words, x, y, size, colour, max_width):
    size = min(size, size * max_width / max(1, text.width(words, size)))
    if size >= 6:
        text.draw(img, words, x, y, round(float(size), 1), tuple(float(c) for c in colour))
    return size


def make(brand, scene, size):
    """Draw one creative as a BGR uint8 image."""
    w, h = size
    s = min(w, h)
    b = np.random.default_rng([11, brand])
    r = np.random.default_rng([22, scene])
    img = _background(r, w, h)
    ink = (255, 255, 255) if img.mean() < 135 else (20, 20, 20)
    flat = w / h > 2.2 or h / w > 2.2
    left = b.random() < .5
    accent = _colour(b, (140, 230), (90, 200))
    name, button = BRANDS[b.integers(len(BRANDS))], BUTTONS[b.integers(len(BUTTONS))]
    headline = HEADLINES[r.integers(len(HEADLINES))]
    for _ in range(int(r.integers(1, 4))):
        if w / h > 2.2:
            px, py = w * r.uniform(.4, .75), h * r.uniform(.3, .7)
        elif h / w > 2.2:
            px, py = w * r.uniform(.25, .75), h * r.uniform(.35, .7)
        else:
            px, py = w * (r.uniform(.5, .8) if left else r.uniform(.2, .5)), h * r.uniform(.35, .7)
        _product(img, r, px, py, s * r.uniform(.14, .32) * (1.2 if flat else 1))
    m = s * .06
    tx = m if left or flat else w * .42
    if w / h > 2.2:
        _write(img, name, m, h * .1, h * .24, ink, w * .2)
        _write(img, headline, m, h * .5, h * .3, ink, w * .36)
        bw, bh = int(w * .13), int(h * .42)
        bx, by = int(w - bw - m), int((h - bh) / 2)
    else:
        _write(img, name, tx, m, s * .07, ink, w * .4)
        _write(img, headline, tx, h * .15, s * .1, ink, w - tx - m)
        bw, bh = int(s * .3), int(s * .1)
        bx, by = int(tx), int(h - bh - m)
    cv2.rectangle(img, (bx, by), (bx + bw, by + bh), accent.tolist(), -1)
    _write(img, button, bx + bw * .12, by + bh * .3, bh * .5, (255, 255, 255), bw * .76)
    return np.clip(img, 0, 255).astype(np.uint8)


def registered(index):
    """Creative `index` of the 200 in the test set."""
    return make(index, 1000 + index, size_of(index))


def other(index, registered_count=200):
    """One of the other images: even ones are lookalikes of a registered ad.

    Large sizes are drawn at half scale to save time. Fingerprints are taken at a
    smaller working size anyway.
    """
    twin = (index // 2) % registered_count
    w, h = size_of(twin if index % 2 == 0 else index)
    size = (w // 2, h // 2) if max(w, h) > 1000 else (w, h)
    if index % 2 == 0:
        return make(twin, 500_000 + index, size), "lookalike"
    return make(10_000 + index, 500_000 + index, size), "unrelated"
