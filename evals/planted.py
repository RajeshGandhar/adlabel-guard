"""Check 3. Labels planted as readable or unreadable, by construction.

The checker gets only the picture: no record and no hint about where the label is.
Seeds below 100000 are for development, the published run uses 100000 and up.
"""

import argparse
from collections import Counter

import cv2
import numpy as np

from adlabel import label, legible, media, text

from . import creatives
from .common import pool_map, rate, save, timed, wilson

BAD = ["too_small", "low_contrast", "cut_off", "covered", "blurred", "busy", "faded", "pixelated"]
EACH = 25


def _colours(rng, low, high):
    """A text and plate colour whose contrast lies in the range."""
    while True:
        fg, bg = (creatives._colour(rng, (0, 230), (0, 256)) for _ in range(2))
        if rng.random() < 0.5:
            fg = np.float32([255, 255, 255]) if rng.random() < 0.6 else np.float32([10, 10, 10])
        if low <= legible.contrast(fg, bg) <= high:
            return fg.tolist(), bg.tolist()


def _spec(image, rng, factor, colours):
    """A two-line label at a random place, `factor` times the minimum height."""
    h, w = image.shape[:2]
    kind = "created" if rng.random() < 0.7 else "enhanced"
    size = label.min_x_height(w, h) * factor / text.x_height_ratio()
    fitting = [x for x in label._layouts(kind, round(size, 1)) if x[0] <= w * 0.98 and x[1] <= h * 0.98]
    if not fitting:
        return None
    pw, ph, lines = fitting[rng.integers(min(2, len(fitting)))]
    row = lines[0][2] != lines[1][2]  # languages side by side, not stacked
    x0, y0 = int(rng.integers(0, w - pw + 1)), int(rng.integers(0, h - ph + 1))
    return {"kind": kind, "frame": [w, h], "size": round(size, 1), "plate": [x0, y0, x0 + pw, y0 + ph],
            "fg": colours[0], "bg": colours[1], "row": row,
            "lines": [{"text": t, "lang": lang, "x": x0 + x, "y": y0 + y} for t, lang, x, y in lines]}


def _export(image, rng):
    """Half the files are saved the way an ordinary export would."""
    if rng.random() < 0.5:
        return image
    mime = "image/jpeg" if rng.random() < 0.6 else "image/webp"
    return media.decode(media.encode(image, mime, int(rng.integers(60, 93))))


def good(seed):
    rng = np.random.default_rng([31, seed])
    size = creatives.size_of(seed)
    image = creatives.make(200_000 + seed, 300_000 + seed, size)
    spec = None
    while spec is None:
        spec = _spec(image, rng, rng.uniform(1.03, 1.8 if min(size) > 260 else 1.15), _colours(rng, 5.5, 21))
    drawn = label.draw(image, spec)
    opacity = rng.choice([1.0, 0.94])
    x0, y0, x1, y1 = spec["plate"]
    if opacity < 1:  # a slightly see-through plate, a common design choice
        plate = np.full_like(image[y0:y1, x0:x1], 0) + np.array(spec["bg"], np.uint8)
        mix = image[y0:y1, x0:x1] * (1 - opacity) + plate * opacity
        drawn[y0:y1, x0:x1] = mix
        for line in spec["lines"]:
            text.draw(drawn, line["text"], line["x"], line["y"], spec["size"], spec["fg"])
    return _export(drawn, rng), spec


def bad(kind, seed):
    rng = np.random.default_rng([32, BAD.index(kind), seed])
    size = creatives.size_of(seed)
    image = creatives.make(400_000 + seed, 600_000 + seed, size)
    spec = None
    while spec is None:
        factor = rng.uniform(0.35, 0.80) if kind == "too_small" else rng.uniform(1.05, 1.5 if min(size) > 260 else 1.12)
        spec = _spec(image, rng, factor, _colours(rng, *((1.15, 3.0) if kind == "low_contrast" else (5.5, 21))))
    x0, y0, x1, y1 = spec["plate"]
    pw, ph, w = x1 - x0, y1 - y0, size[0]
    out = label.draw(image, spec)
    if kind == "cut_off":
        lost = rng.uniform(0.15, 0.6)
        if spec["row"]:  # one cut would leave the other language whole, so cut both ends
            out = out[:, x0 + round(pw * lost / 2):x1 - round(pw * lost / 2)]
        else:
            widest = max(text.mask(line["text"], spec["size"])[0].shape[1] for line in spec["lines"])
            shortest = min(text.mask(line["text"], spec["size"])[0].shape[1] for line in spec["lines"])
            cut = (pw - widest) // 2 + widest - shortest + round(shortest * lost)  # reaches the shorter line too
            out = out[:, x0 + cut:] if rng.random() < 0.5 and w - x0 - cut >= 40 else out[:, :max(40, x1 - cut)]
    elif kind == "covered":
        sticker, share = creatives._colour(rng).tolist(), rng.uniform(0.25, 0.6)
        for line in spec["lines"]:  # every line loses the same share of its width
            lw = text.mask(line["text"], spec["size"])[0].shape[1]
            cx = line["x"] + int(rng.integers(0, round(lw * (1 - share)) + 1))
            cv2.rectangle(out, (cx, line["y"] - 4), (cx + round(lw * share), line["y"] + round(spec["size"] * 1.4)),
                          sticker, -1)
    elif kind == "blurred":
        sigma = label.min_x_height(*size) * factor * rng.uniform(0.38, 0.7)
        out[y0:y1, x0:x1] = cv2.GaussianBlur(out, (0, 0), float(sigma))[y0:y1, x0:x1]
    elif kind == "busy":
        out = image.copy()
        cell = max(2, round(spec["size"] * rng.uniform(0.12, 0.3)))
        noise = rng.integers(0, 256, (ph // cell + 2, pw // cell + 2, 3), np.uint8)
        noise = cv2.resize(noise, None, fx=cell, fy=cell, interpolation=cv2.INTER_NEAREST)[:ph, :pw]
        out[y0:y1, x0:x1] = noise
        clean = out.copy()
        for line in spec["lines"]:
            text.draw(out, line["text"], line["x"], line["y"], spec["size"], spec["fg"])
        out = cv2.addWeighted(out, 0.5, clean, 0.5, 0)
    elif kind == "faded":
        opacity = float(rng.uniform(0.08, 0.22))
        out = cv2.addWeighted(out, opacity, image, 1 - opacity, 0)
    elif kind == "pixelated":
        f = rng.uniform(1.8, 3.2) / (label.min_x_height(*size) * factor)
        part = out[y0:y1, x0:x1]
        tiny = cv2.resize(part, (max(2, round(pw * f)), max(2, round(ph * f))), interpolation=cv2.INTER_AREA)
        out[y0:y1, x0:x1] = cv2.resize(tiny, (pw, ph), interpolation=cv2.INTER_LINEAR)
    return _export(out, rng), spec


def judge(job):
    kind, seed = job
    image, _ = good(seed) if kind == "good" else bad(kind, seed)
    found = legible.search(image)
    return {"kind": kind, "seed": seed, "size": creatives.size_of(seed), "readable": found["readable"],
            "lines": [{k: line[k] for k in ("lang", "match", "contrast", "x_height", "visible", "reasons")}
                      for line in found["lines"]]}


def run(start, each=EACH):
    jobs = [(kind, start + i) for kind in BAD for i in range(each)]
    jobs += [("good", start + i) for i in range(len(jobs))]
    return pool_map(judge, jobs, 4)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", action="store_true", help="development seeds, nothing is saved")
    dev = parser.parse_args().dev
    rows = run(0 if dev else 100_000)
    planted, clean = [r for r in rows if r["kind"] != "good"], [r for r in rows if r["kind"] == "good"]
    caught, alarms = sum(not r["readable"] for r in planted), sum(not r["readable"] for r in clean)
    by_kind = Counter(r["kind"] for r in planted if not r["readable"])
    summary = {"planted": len(planted), "caught": caught, "caught_percent": rate(caught, len(planted)),
               "caught_interval": wilson(caught, len(planted)), "clean": len(clean), "false_alarms": alarms,
               "false_alarm_percent": rate(alarms, len(clean)), "false_alarm_interval": wilson(alarms, len(clean)),
               "caught_by_kind": {k: by_kind[k] for k in BAD}, "each_kind": EACH}
    print(summary)
    for r in rows:
        if r["readable"] != (r["kind"] == "good"):
            print("wrong:", r)
    if not dev:
        save("planted_labels", {"summary": summary, "rows": rows})


if __name__ == "__main__":
    timed(main)
