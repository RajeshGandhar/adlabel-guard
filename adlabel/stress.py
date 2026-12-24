"""What happens to a file between the designer and the live ad.

Each step takes and returns file bytes. Steps save the way ordinary tools do, which
drops metadata. `keeps_metadata` marks the steps that leave the bytes alone or carry
the old metadata across.
"""

import cv2
import numpy as np

from . import media

PLACEMENTS = [(1080, 1080), (1080, 1350), (1080, 1920), (1200, 628), (1920, 1080), (300, 250), (336, 280),
              (300, 600), (728, 90), (970, 250), (160, 600), (320, 100), (320, 50)]


def _scale(image, f):
    size = max(1, round(image.shape[1] * f)), max(1, round(image.shape[0] * f))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_CUBIC)


def _crop(image, x, y, w, h):
    """Crop by fractions of the frame."""
    ih, iw = image.shape[:2]
    x0, y0 = round(x * iw), round(y * ih)
    return image[y0:max(y0 + 1, round((y + h) * ih)), x0:max(x0 + 1, round((x + w) * iw))]


def next_placement(w, h):
    """The nearest different shape in the placement list, which is where a file usually goes next."""
    ratio = w / h
    others = [p for p in PLACEMENTS if abs(np.log(p[0] / p[1] / ratio)) > 0.05]
    return min(others, key=lambda p: (abs(np.log(p[0] / p[1] / ratio)), abs(p[0] - w)))


def fit(image):
    """Resize for another placement with bars, keeping the whole picture."""
    h, w = image.shape[:2]
    pw, ph = next_placement(w, h)
    small = _scale(image, min(pw / w, ph / h))[:ph, :pw]
    out = np.full((ph, pw, 3), 245, np.uint8)
    y, x = (ph - small.shape[0]) // 2, (pw - small.shape[1]) // 2
    out[y:y + small.shape[0], x:x + small.shape[1]] = small
    return out


def cover(image):
    """Resize for another placement by filling it and cutting the overflow."""
    h, w = image.shape[:2]
    pw, ph = next_placement(w, h)
    big = _scale(image, max(pw / w, ph / h))
    y, x = max(0, (big.shape[0] - ph) // 2), max(0, (big.shape[1] - pw) // 2)
    return big[y:y + ph, x:x + pw]


def screenshot(image):
    """The ad inside an app on a phone, captured from the screen."""
    w = image.shape[1]
    sw = 1080 if w >= 600 else max(360, round(w * 1.1))
    ad = _scale(image, sw / w if w >= 600 else 1.0)
    bar, foot = round(sw * 0.13), round(sw * 0.17)
    screen = np.full((ad.shape[0] + bar + foot, sw, 3), 252, np.uint8)
    cv2.circle(screen, (bar // 2, bar // 2), bar // 3, (190, 150, 120), -1, cv2.LINE_AA)
    cv2.rectangle(screen, (bar, bar // 3), (sw // 2, bar // 2), (90, 90, 90), -1)
    cv2.rectangle(screen, (bar, round(bar * 0.6)), (sw // 3, round(bar * 0.7)), (180, 180, 180), -1)
    for i in range(4):
        at = round((i + 0.6) * bar), bar + ad.shape[0] + foot // 2
        cv2.circle(screen, at, bar // 5, (60, 60, 60), 3, cv2.LINE_AA)
    x = (sw - ad.shape[1]) // 2
    screen[bar:bar + ad.shape[0], x:x + ad.shape[1]] = ad
    return screen


def _limit(image, longest):
    f = longest / max(image.shape[:2])
    return _scale(image, f) if f < 1 else image


def still_video(data):
    """Turn a still into a short H.264 clip and take a frame, as happens in a video edit."""
    clip = media.make_video([media.decode(data)] * 3, 25, 28)
    return media.encode(media.frames(clip, 3)[1][1], "image/png")


def _same(data):
    return data


def _picture(change=None, mime=None, quality=92):
    def step(data):
        image = media.decode(data)
        return media.encode(change(image) if change else image, mime or media.kind(data), quality)
    return step


IMAGE_STEPS = {
    "untouched": ("Sent as a file, unchanged", _same),
    "metadata_strip": ("Metadata stripped, picture unchanged", _picture(mime="image/png")),
    "resize_half": ("Resized to half", _picture(lambda im: _scale(im, 0.5))),
    "placement_fit": ("Fitted to another placement, with bars", _picture(fit)),
    "placement_cover": ("Cropped to fill another placement", _picture(cover)),
    "crop_edges": ("5% cut from every edge", _picture(lambda im: _crop(im, .05, .05, .9, .9))),
    "crop_80": ("Centre crop, 80% of each side", _picture(lambda im: _crop(im, .1, .1, .8, .8))),
    "crop_70_corner": ("Top-left crop, 70% of each side", _picture(lambda im: _crop(im, 0, 0, .7, .7))),
    "screenshot": ("Phone screenshot", _picture(screenshot, "image/png")),
    "jpeg_90": ("JPEG quality 90", _picture(mime="image/jpeg", quality=90)),
    "jpeg_70": ("JPEG quality 70", _picture(mime="image/jpeg", quality=70)),
    "jpeg_40": ("JPEG quality 40", _picture(mime="image/jpeg", quality=40)),
    "webp_80": ("WebP quality 80", _picture(mime="image/webp", quality=80)),
    "webp_50": ("WebP quality 50", _picture(mime="image/webp", quality=50)),
    "messenger": ("Messenger, standard (1600 px, JPEG 70)",
                  _picture(lambda im: _limit(im, 1600), "image/jpeg", 70)),
    "messenger_low": ("Messenger, data saver (800 px, JPEG 45)",
                      _picture(lambda im: _limit(im, 800), "image/jpeg", 45)),
    "video_frame": ("Placed in a video, H.264 CRF 28", still_video),
}


def _video(change=None, crf=23):
    return lambda data: media.transcode(data, change or (lambda image: image), crf)


VIDEO_STEPS = {
    "untouched": ("Sent as a file, unchanged", _same),
    "metadata_strip": ("Metadata stripped, picture copied", media.strip_video),
    "reencode_23": ("H.264 re-encode, CRF 23", _video(crf=23)),
    "reencode_32": ("H.264 re-encode, CRF 32", _video(crf=32)),
    "resize_half": ("Resized to half", _video(lambda im: _scale(im, 0.5))),
    "crop_80": ("Centre crop, 80% of each side", _video(lambda im: _crop(im, .1, .1, .8, .8))),
    "messenger": ("Messenger (long side 848 px, CRF 30)", _video(lambda im: _limit(im, 848), 30)),
}


def run(data, names=None):
    """Yield (name, description, bytes) for each step that fits this file type."""
    steps = VIDEO_STEPS if media.kind(data) == "video/mp4" else IMAGE_STEPS
    for name in names or steps:
        yield name, steps[name][0], steps[name][1](data)
