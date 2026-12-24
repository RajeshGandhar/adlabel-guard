"""sign, check and fix."""

import datetime as dt
import uuid

import cv2
import numpy as np

from . import __version__, fingerprint, label, legible, media, provenance, rules
from .store import Tampered, sha256

REQUIRED = ("title", "ai_parts", "tool", "approved_by")


def _details(details):
    """Validate what the maker declared."""
    out = {k: str(details.get(k) or "").strip()[:300] for k in ("title", "tool", "approved_by", "consent", "notes")}
    out["ai_parts"] = [str(p).strip()[:120] for p in details.get("ai_parts") or [] if str(p).strip()][:20]
    out["uses"] = [u for u in details.get("uses") or [] if u in rules.LISTED_USES or u == "ai_recommendation"]
    missing = [k for k in REQUIRED if not out[k]]
    if missing:
        raise ValueError("Missing: " + ", ".join(missing).replace("_", " "))
    out["kind"] = details.get("kind") or "created"
    if out["kind"] not in label.WORDING:
        raise ValueError("kind must be 'created' or 'enhanced'")
    return out


def _pictures(data, mime, count=5):
    return media.frames(data, count) if mime == "video/mp4" else [(0.0, media.decode(data))]


def sign(data, details, store, parent=None, keep_label=None):
    """Label the creative, record how it was made and write C2PA metadata. Returns (bytes, record)."""
    details, mime = _details(details), media.kind(data)
    if mime == "video/mp4":
        media.probe(data)
    images = [image for _, image in _pictures(data, mime, 3)]
    if keep_label:
        spec, labelled = keep_label, data
    else:
        spec = label.plan(images, details["kind"])
        if mime == "video/mp4":
            labelled = media.transcode(data, lambda image: label.draw(image, spec))
        else:
            labelled = media.encode(label.draw(images[0], spec), mime)
    final = [image for _, image in _pictures(labelled, mime, 3)]
    record = {
        "schema": 1, "id": uuid.uuid4().hex, "made_with": f"AdLabel Guard {__version__}",
        "signed_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        **details, "type": mime, "source_sha256": sha256(data), "label": spec, "replaces": parent,
    }
    record, digest = store.add(record, [fingerprint.make(image, spec["plate"]) for image in final])
    out = provenance.embed(labelled, mime, store.keys, record["id"], digest, details["kind"], details["title"], parent)
    store.issue(record["id"], out)
    return out, record


def check_metadata(data, mime, store):
    """Is the embedded metadata exactly what this machine issued?"""
    meta = provenance.read(data, mime, store.keys)

    def result(status, summary, record=None):
        return {"status": status, "summary": summary, "record_id": meta["record_id"], "record": record,
                "problems": meta["problems"]}

    if meta["state"] == "absent":
        return result("missing", "The file carries no provenance metadata.")
    if meta["state"] == "invalid":
        return result("invalid", "The metadata is broken or the picture was changed after signing.")
    if meta["state"] == "untrusted":
        return result("foreign", "The file has C2PA metadata signed by someone else. This machine cannot vouch for it.")
    try:
        record, digest = store.get(meta["record_id"])
        if digest != meta["record_sha256"]:
            return result("invalid", "The record is not the one this file was signed with.")
        store.prints(meta["record_id"])
        if store.receipt(meta["record_id"]) != sha256(data):
            return result("invalid", "The file differs from the one that was issued.")
    except Tampered as error:
        return result("invalid", str(error))
    except FileNotFoundError:
        return result("invalid", "The metadata points to a record that is not on this machine.")
    return result("valid", "The metadata is valid and matches the signed record.", record)


def _find(pictures, store):
    """Match by fingerprint. Returns (hit or None, index of the frame used)."""
    index = store.index()
    order = sorted(range(len(pictures)), key=lambda i: abs(i - len(pictures) // 2))
    for i in order:
        hit = index.match(pictures[i][1])
        if hit:
            return hit, i
    return None, None


def check_label(pictures, record, affine):
    """Check the label in every sampled frame and report the worst one."""
    frames = []
    for time, image in pictures:
        if record:
            spec = record["label"]
            a = np.asarray(affine, float)
            w, h = spec["frame"][0] * a[0][0], spec["frame"][1] * a[1][1]
            x0, y0 = max(0, a[0][2]), max(0, a[1][2])
            shown = (min(image.shape[1], a[0][2] + w) - x0, min(image.shape[0], a[1][2] + h) - y0)
            found = legible.check_known(image, spec, affine, shown)
        else:
            found = legible.search(image)
        frames.append(dict(found, time=round(time, 2)))
    worst = min(frames, key=lambda f: (f["readable"], min([line["match"] for line in f["lines"]], default=0)))
    return dict(worst, frames=[{"time": f["time"], "readable": f["readable"]} for f in frames])


def check(data, store):
    """Run every check on a file. Returns a plain dictionary."""
    mime = media.kind(data)
    info = media.probe(data) if mime == "video/mp4" else {"duration": 0.0, "has_audio": False}
    pictures = _pictures(data, mime)
    metadata = check_metadata(data, mime, store)
    record, affine = metadata.pop("record"), [[1, 0, 0], [0, 1, 0]]
    hit = None
    if record:
        match = {"found": True, "by": "metadata", "id": record["id"], "score": 1.0}
    else:
        hit, _ = _find(pictures, store)
        match = {"found": bool(hit), "by": "fingerprint", "id": hit["id"] if hit else None,
                 "score": hit["score"] if hit else 0.0}
        if hit:
            affine = hit["affine"]
            match["overlap"] = hit["overlap"]
            record, _ = store.get(hit["id"])
    match["summary"] = ("Matched to its record by " + match["by"] + ".") if match["found"] \
        else "No record on this machine matches this file."
    result = {
        "type": "video" if mime == "video/mp4" else "image", "mime": mime,
        "size": [pictures[0][1].shape[1], pictures[0][1].shape[0]], "sha256": sha256(data),
        "duration": round(info["duration"], 2), "has_audio": info["has_audio"],
        "label": check_label(pictures, record, affine), "metadata": metadata, "match": match, "record": record,
        "affine": affine, "damaged_records": list(store.damaged),
        "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    result["rules"] = rules.evaluate(result)
    result["verdict"], result["verdict_text"] = rules.verdict(result["rules"])
    return result


def _moved(spec, affine, size):
    """The recorded label, expressed in the coordinates of the file being fixed."""
    a = np.asarray(affine, float)
    sx, sy = a[0][0], a[1][1]
    x0, y0, x1, y1 = spec["plate"]
    return dict(spec, frame=list(size), size=round(spec["size"] * sy, 2),
                plate=[max(0, round(x0 * sx + a[0][2])), max(0, round(y0 * sy + a[1][2])),
                       min(size[0], round(x1 * sx + a[0][2])), min(size[1], round(y1 * sy + a[1][2]))],
                lines=[dict(line, x=round(line["x"] * sx + a[0][2]), y=round(line["y"] * sy + a[1][2]))
                       for line in spec["lines"]])


def fix(data, store, details=None):
    """Make a file ready again. Needs a matching record, or details for a new one."""
    result = check(data, store)
    if result["metadata"]["status"] == "valid" and result["label"]["readable"]:
        return data, result["record"]
    record = result["record"]
    if record and not details:
        details = {k: record[k] for k in (*REQUIRED, "consent", "notes", "uses", "kind")}
    if not details:
        raise ValueError("No record matches this file. Say how it was made to sign it.")
    parent = record["id"] if record else None
    keep = None
    if record and result["label"]["readable"] and record["label"]["kind"] == (details.get("kind") or "created"):
        keep = _moved(record["label"], result["affine"], result["size"])
    elif record and result["type"] == "image":
        data = _erase(data, _moved(record["label"], result["affine"], result["size"]))
    return sign(data, details, store, parent, keep)


def _erase(data, spec):
    """Paint over what is left of an unreadable label so two labels do not show."""
    image, mime = media.decode(data), media.kind(data)
    x0, y0, x1, y1 = spec["plate"]
    if x1 - x0 < 2 or y1 - y0 < 2:
        return data
    mask = np.zeros(image.shape[:2], np.uint8)
    mask[max(0, y0 - 2):y1 + 2, max(0, x0 - 2):x1 + 2] = 255
    return media.encode(cv2.inpaint(image, mask, 3, cv2.INPAINT_TELEA), mime)
