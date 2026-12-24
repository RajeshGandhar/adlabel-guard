"""Checks 1 and 2 (first half). Sign 200 creatives, run every step, count what survives.

Every file is matched against all 200 records, not only against its own.
"""

import shutil
from collections import defaultdict

import cv2
import numpy as np

from adlabel import core, media, stress
from adlabel.store import Store

from . import creatives
from .common import DETAILS, WORK, pool_map, rate, save, timed, wilson

COUNT, VIDEOS = 200, 20
VIDEO_SIZES = [(540, 960), (640, 360), (540, 540), (480, 600)]
_stores = {}


def store_for(name):
    if name not in _stores:
        _stores[name] = Store(WORK / name)
    return _stores[name]


def video(index):
    """Two seconds with a moving object over a still ad."""
    base = creatives.make(3000 + index, 4000 + index, VIDEO_SIZES[index % len(VIDEO_SIZES)])
    h, w = base.shape[:2]
    colour = tuple(int(c) for c in np.random.default_rng(index).integers(40, 255, 3))
    frames = []
    for t in range(24):
        frame = base.copy()
        cv2.circle(frame, (int(w * (0.1 + t / 30)), int(h * 0.3)), min(w, h) // 14, colour, -1, cv2.LINE_AA)
        frames.append(frame)
    return media.make_video(frames)


def sign_one(job):
    kind, index = job
    data = video(index) if kind == "videos" else media.encode(creatives.registered(index), "image/png")
    signed, record = core.sign(data, DETAILS, store_for(kind))
    (WORK / kind / f"{index}.signed").write_bytes(signed)
    x0, y0, x1, y1 = record["label"]["plate"]
    w, h = record["label"]["frame"]
    return record["id"], round(100 * (x1 - x0) * (y1 - y0) / (w * h), 2)


def check_one(job):
    kind, index, record_id = job
    store, rows = store_for(kind), []
    for name, _, data in stress.run((WORK / kind / f"{index}.signed").read_bytes()):
        result = core.check(data, store)
        if result["match"]["by"] == "metadata":  # the fingerprint has to work without that help
            pictures = core._pictures(data, result["mime"])
            hit, _ = core._find(pictures, store)
            found = hit["id"] if hit else None
            label = core.check_label(pictures, result["record"], hit["affine"]) if hit else result["label"]
        else:
            found, label = result["match"]["id"], result["label"]
        reasons = sorted({r for line in label["lines"] for r in line["reasons"]})
        rows.append({"step": name, "label": label["readable"], "metadata": result["metadata"]["status"],
                     "fingerprint": found == record_id, "wrong_match": found not in (None, record_id),
                     "reasons": reasons})
    return rows


def survey(kind, count, sizes, steps):
    folder = WORK / kind
    shutil.rmtree(folder, ignore_errors=True)
    Store(folder)  # creates the keys once, before the workers start
    signed = pool_map(sign_one, [(kind, i) for i in range(count)], 4)
    checked = pool_map(check_one, [(kind, i, signed[i][0]) for i in range(count)], 2)
    rows = [dict(r, creative=i, size=list(sizes(i))) for i, group in enumerate(checked) for r in group]
    table = {}
    for name, (about, _) in steps.items():
        mine = [r for r in rows if r["step"] == name]
        why = defaultdict(int)
        for r in mine:
            if not r["label"]:
                why[", ".join(r["reasons"]) or "not found"] += 1
        n = len(mine)
        counts = {"label": sum(r["label"] for r in mine), "metadata": sum(r["metadata"] == "valid" for r in mine),
                  "fingerprint": sum(r["fingerprint"] for r in mine)}
        table[name] = {"about": about, "files": n, **counts,
                       **{k + "_percent": rate(v, n) for k, v in counts.items()},
                       "fingerprint_interval": wilson(counts["fingerprint"], n),
                       "wrong_match": sum(r["wrong_match"] for r in mine), "label_lost_because": dict(why)}
    changed = [t for name, t in table.items() if name != "untouched"]
    files = sum(t["files"] for t in changed)
    total = {k + "_percent": rate(sum(t[k] for t in changed), files) for k in ("label", "metadata", "fingerprint")}
    return {"creatives": count, "steps": table, "after_any_export": dict(total, files=files),
            "label_area_percent": {"median": float(np.median([s[1] for s in signed])),
                                   "largest": max(s[1] for s in signed)}}, rows


def main():
    images, rows = survey("images", COUNT, creatives.size_of, stress.IMAGE_STEPS)
    save("survival", {"images": images, "rows": [
        [r["creative"], r["step"], int(r["label"]), r["metadata"], int(r["fingerprint"])] for r in rows]})
    for name, t in images["steps"].items():
        print(f"{name:16s} label {t['label_percent']:6.1f}  metadata {t['metadata_percent']:6.1f}"
              f"  fingerprint {t['fingerprint_percent']:6.1f}  {t['label_lost_because']}")
    print(images["after_any_export"], images["label_area_percent"])


def main_video():
    videos, _ = survey("videos", VIDEOS, lambda i: VIDEO_SIZES[i % len(VIDEO_SIZES)], stress.VIDEO_STEPS)
    save("survival_video", videos)
    for name, t in videos["steps"].items():
        print(f"{name:16s} label {t['label_percent']:6.1f}  metadata {t['metadata_percent']:6.1f}"
              f"  fingerprint {t['fingerprint_percent']:6.1f}  {t['label_lost_because']}")


if __name__ == "__main__":
    import sys
    timed(main_video if "--video" in sys.argv else main)
