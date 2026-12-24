"""Match a file to its record after it was resized, cropped or screenshotted.

Whole-image hashes fail on crops, so this uses three steps:
1. SIFT features vote for a few candidate records.
2. A geometric fit must place the file on the candidate.
3. The two pictures are compared block by block in the overlap. This is what separates
   the same ad from another ad with the same logo, button and layout.

The label area is left out, because every signed file carries the same words.
"""

import cv2
import numpy as np

AREA = 170_000          # working size in pixels
FEATURES = 420          # per record
LOOK = 700              # per file being matched: many of these sit on the label, which records leave out
THUMB_AREA = 80_000     # size of the stored comparison picture in pixels
BLOCK = 14
VOTERS = 2              # every second feature votes for candidate records
MIN_INLIERS = 7
MIN_AGREE = 0.66        # tuned on development seeds only, see DECISIONS.md
MIN_BLOCKS = 10
TEXTURE = 8.0           # grey-level spread below which a block counts as flat
MIN_SHARE = 0.30        # least part of the original that must still be in the file


def _working(image):
    h, w = image.shape[:2]
    f = min(4.0, (AREA / (h * w)) ** 0.5)
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    if abs(f - 1) > 0.01:
        grey = cv2.resize(grey, None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_CUBIC)
    return grey, grey.shape[1] / w, grey.shape[0] / h


def features(image, skip=None, limit=FEATURES):
    """Return (points in image pixels, descriptors). `skip` is a box to ignore."""
    grey, fx, fy = _working(image)
    mask = None
    if skip is not None:
        mask = np.full(grey.shape, 255, np.uint8)
        x0, y0, x1, y1 = skip
        mask[max(0, int(y0 * fy) - 4):int(y1 * fy) + 5, max(0, int(x0 * fx) - 4):int(x1 * fx) + 5] = 0
    sift = cv2.SIFT_create(nfeatures=limit, contrastThreshold=0.008, edgeThreshold=14)
    points, desc = sift.detectAndCompute(grey, mask)
    if desc is None:
        return np.zeros((0, 2), np.float32), np.zeros((0, 128), np.float32)
    order = np.argsort([-p.response for p in points], kind="stable")[:limit]
    points, desc = [points[i] for i in order], desc[order]
    xy = np.array([p.pt for p in points], np.float32) / (fx, fy)
    desc = np.sqrt(desc / (desc.sum(1, keepdims=True) + 1e-6))
    return xy.astype(np.float32), desc.astype(np.float32)


def make(image, plate):
    """The stored fingerprint of a signed picture."""
    h, w = image.shape[:2]
    xy, desc = features(image, plate)
    f = min(2.0, (THUMB_AREA / (h * w)) ** 0.5)
    size = (max(8, round(w * f)), max(8, round(h * f)))
    thumb = cv2.resize(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), size,
                       interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR)
    return {"xy": xy, "desc": np.round(desc * 255).astype(np.uint8), "thumb": thumb,
            "frame": np.array([w, h], np.int32), "plate": np.array(plate, np.int32)}


def _compare(image_grey, to_image, fp):
    """Share of textured blocks that agree once the file is laid over the record."""
    thumb = fp["thumb"].astype(np.float32)
    th, tw = thumb.shape
    w, h = fp["frame"]
    shrink = np.array([[w / tw, 0, 0], [0, h / th, 0], [0, 0, 1]], np.float64)
    m = np.vstack([to_image, [0, 0, 1]]) @ shrink
    step = float(np.sqrt(abs(np.linalg.det(m[:2, :2]))))
    source = image_grey
    if step > 1.5:  # average before sampling, otherwise fine detail turns into noise
        source = cv2.resize(image_grey, None, fx=1 / step, fy=1 / step, interpolation=cv2.INTER_AREA)
        m = np.diag([source.shape[1] / image_grey.shape[1], source.shape[0] / image_grey.shape[0], 1]) @ m
    flags = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    warped = cv2.warpAffine(source, m[:2], (tw, th), flags=flags, borderValue=0).astype(np.float32)
    inside = cv2.warpAffine(np.full(source.shape, 255, np.uint8), m[:2], (tw, th), flags=flags, borderValue=0) > 250
    x0, y0, x1, y1 = fp["plate"] * np.array([tw / w, th / h, tw / w, th / h])
    inside[max(0, int(y0) - 1):int(y1) + 2, max(0, int(x0) - 1):int(x1) + 2] = False
    # A file that was shrunk has less detail than the record, so soften the record to match.
    soft = float(np.hypot(1.0, 0.6 * max(0.0, 1 / max(step, 0.05) - 1)))
    a, b = cv2.GaussianBlur(thumb, (0, 0), soft), cv2.GaussianBlur(warped, (0, 0), 1.0)
    rows, cols = th // BLOCK, tw // BLOCK

    def blocks(picture):
        cut = picture[:rows * BLOCK, :cols * BLOCK].astype(np.float32)
        return cut.reshape(rows, BLOCK, cols, BLOCK).swapaxes(1, 2).reshape(-1, BLOCK * BLOCK)

    p, q, seen = blocks(a), blocks(b), blocks(inside).mean(1) >= 0.95
    p, q = p - p.mean(1, keepdims=True), q - q.mean(1, keepdims=True)
    sp, sq = p.std(1), q.std(1)
    textured = seen & (np.maximum(sp, sq) >= TEXTURE)  # blocks that are flat in both say nothing
    total = int(textured.sum())
    same = (p * q).mean(1) / (sp * sq + 1e-3) > 0.6
    return (float(same[textured].mean()) if total else 0.0), total


class Index:
    """All fingerprints in memory."""

    def __init__(self, items):
        self.items = list(items)  # (record id, fingerprint)
        self.desc = np.concatenate([fp["desc"] for _, fp in self.items]).astype(np.float32) / 255 \
            if self.items else np.zeros((0, 128), np.float32)
        self.desc /= np.linalg.norm(self.desc, axis=1, keepdims=True) + 1e-6
        self.owner = np.repeat(np.arange(len(self.items)), [len(fp["desc"]) for _, fp in self.items])

    def match(self, image, candidates=6):
        """Return the best record for this picture, or None."""
        xy, desc = features(image, limit=LOOK)
        if len(desc) < MIN_INLIERS or not len(self.desc):
            return None
        sims = desc[::VOTERS] @ self.desc.T
        votes = np.zeros(len(self.items))
        # A letter from a common headline matches many records about equally well, a detail of
        # the product matches one. So a vote counts by how clearly the best match beats the third.
        near = np.argpartition(sims, -min(3, sims.shape[1]), axis=1)[:, -3:]
        close = np.sqrt(np.maximum(0, 2 - 2 * np.take_along_axis(sims, near, 1)))
        best_at, third = close.argmin(1), close.max(1)
        rows = np.arange(len(near))
        np.add.at(votes, self.owner[near[rows, best_at]], 1 - close[rows, best_at] / (third + 1e-6))
        grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        best = None
        for i in np.argsort(-votes)[:candidates]:
            if votes[i] <= 0:
                break
            hit = self._verify(grey, xy, desc @ self.desc[self.owner == i].T, self.items[i][1])
            if hit and (best is None or hit["score"] > best["score"]):
                best = dict(hit, id=self.items[i][0])
        return best

    @staticmethod
    def _verify(grey, xy, sims, fp):
        if sims.shape[1] < 2:
            return None
        order = np.argpartition(sims, -2, axis=1)[:, -2:]
        pair = np.take_along_axis(sims, order, 1)
        first = pair.argmax(1)
        top, second = pair.max(1), pair.min(1)
        # Distances of unit vectors: d^2 = 2 - 2 s. Keep clear winners.
        keep = (2 - 2 * top) < 0.72 * (2 - 2 * second)
        if keep.sum() < MIN_INLIERS:
            return None
        src = fp["xy"][order[np.arange(len(order)), first]][keep]
        dst = xy[keep]
        reach = max(3.0, 0.006 * max(grey.shape))
        affine, inliers = cv2.estimateAffine2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=reach,
                                               maxIters=3000, confidence=0.995)
        if affine is None or inliers.sum() < MIN_INLIERS:
            return None
        a, b = affine[:, 0], affine[:, 1]
        sx, sy = np.hypot(*a), np.hypot(*b)
        # Exports scale and shift. They do not rotate, mirror or shear.
        if min(sx, sy) < 1e-3 or max(sx, sy) / min(sx, sy) > 1.6 or abs(affine[1, 0]) > 0.06 * sx \
                or abs(affine[0, 1]) > 0.06 * sy or a[0] <= 0 or b[1] <= 0:
            return None
        ok = inliers.ravel() == 1
        fit = [np.polyfit(src[ok, k], dst[ok, k], 1) if np.ptp(src[ok, k]) > 1 else (affine[k, k], affine[k, 2])
               for k in (0, 1)]
        affine = np.array([[fit[0][0], 0, fit[0][1]], [0, fit[1][0], fit[1][1]]])
        # An export is either a piece of the original or contains all of it. Two different ads
        # that share a headline line up only there and hang over the edges.
        h, w = grey.shape
        x0, y0 = affine[:, 2]
        x1, y1 = affine @ (*fp["frame"], 1.0)
        shared = max(0.0, min(x1, w) - max(x0, 0.0)) * max(0.0, min(y1, h) - max(y0, 0.0))
        of_record, of_file = shared / ((x1 - x0) * (y1 - y0)), shared / (w * h)
        if max(of_record, of_file) < 0.9 or of_record < MIN_SHARE:
            return None
        agree, blocks = _compare(grey, affine, fp)
        if blocks < MIN_BLOCKS or agree < MIN_AGREE:
            return None
        return {"score": round(agree, 3), "inliers": int(ok.sum()), "blocks": blocks,
                "overlap": round(float(of_record), 3), "affine": affine.round(5).tolist()}
