"""Read and write images and short videos."""

import io

import av
import cv2
import numpy as np
from PIL import Image, ImageOps

MAX_PIXELS = 50_000_000
MAX_SECONDS = 180
MIMES = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}
SUFFIX = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "video/mp4": ".mp4"}
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class Unsupported(ValueError):
    """The file is not something this tool can check."""


def kind(data):
    """Return the MIME type from the content, not the file name."""
    if data[4:8] == b"ftyp":
        return "video/mp4"
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format in MIMES and getattr(im, "n_frames", 1) == 1:
                return MIMES[im.format]
    except Exception as error:
        raise Unsupported("Use a PNG, JPEG, WebP or MP4 file.") from error
    raise Unsupported("Use a still PNG, JPEG or WebP, or an MP4 video.")


def decode(data):
    """Image bytes to BGR, upright, with transparency on white."""
    try:
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
                im = im.convert("RGBA")
                im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im)
            rgb = np.asarray(im.convert("RGB"))
    except Exception as error:
        raise Unsupported(f"The image could not be read: {error}") from error
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def encode(image, mime, quality=95):
    im = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    out = io.BytesIO()
    if mime == "image/png":
        im.save(out, "PNG", compress_level=1)
    elif mime == "image/jpeg":
        im.save(out, "JPEG", quality=quality, subsampling=0 if quality >= 90 else 2)
    else:
        im.save(out, "WEBP", quality=quality, method=2)
    return out.getvalue()


def _open(data):
    try:
        container = av.open(io.BytesIO(data))
        if not container.streams.video:
            raise Unsupported("The file has no video track.")
        return container
    except av.error.FFmpegError as error:
        raise Unsupported("The video could not be read.") from error


def _upright(frame):
    """Phones store the turn as a note beside the picture. Apply it."""
    image = frame.to_ndarray(format="bgr24")
    turns = round((frame.rotation or 0) / 90) % 4
    return np.ascontiguousarray(np.rot90(image, turns)) if turns else image


def probe(data):
    """Return {"duration", "has_audio"} of an MP4, or refuse it."""
    with _open(data) as container:
        stream = container.streams.video[0]
        duration = float(container.duration or 0) / av.time_base
        if stream.codec_context.width * stream.codec_context.height > MAX_PIXELS or duration > MAX_SECONDS:
            raise Unsupported(f"Videos can be at most {MAX_SECONDS} seconds.")
        return {"duration": duration, "has_audio": bool(container.streams.audio)}


def frames(data, count=5):
    """Return [(seconds, image)] spread over the video, including both ends."""
    with _open(data) as container:
        stream = container.streams.video[0]
        total = stream.frames or sum(1 for _ in container.decode(stream))
        container.seek(0)
        wanted, out = {round(i) for i in np.linspace(0, max(0, total - 1), count)}, []
        for at, frame in enumerate(container.decode(stream)):
            if at in wanted:
                out.append((float(frame.time or 0), _upright(frame)))
            if at >= total - 1:
                break
    if not out:
        raise Unsupported("No frame could be read from the video.")
    return out


def transcode(data, change, crf=18):
    """Re-encode the picture through `change(image)`. Sound is copied, other metadata is dropped."""
    sink = io.BytesIO()
    with _open(data) as source, av.open(sink, "w", format="mp4") as target:
        video = source.streams.video[0]
        sound = source.streams.audio[0] if source.streams.audio else None
        out = target.add_stream("libx264", rate=video.average_rate or 25,
                                options={"crf": str(crf), "preset": "veryfast"})
        out.codec_context.pix_fmt, out.codec_context.thread_count = "yuv420p", 2
        out.codec_context.time_base = video.time_base
        for tag in ("colorspace", "color_primaries", "color_trc", "color_range"):
            setattr(out.codec_context, tag, getattr(video.codec_context, tag))
        copied = target.add_stream_from_template(sound) if sound else None
        waiting, first = [], True  # sound is held back until the first picture sets the size
        for packet in source.demux([s for s in (video, sound) if s]):
            if packet.stream is sound:
                if packet.dts is not None:
                    waiting.append(packet)
            for frame in packet.decode() if packet.stream is video else ():
                image = change(_upright(frame))
                image = np.ascontiguousarray(image[:image.shape[0] // 2 * 2, :image.shape[1] // 2 * 2])
                if first:
                    out.codec_context.height, out.codec_context.width = image.shape[:2]
                    first = False
                new = av.VideoFrame.from_ndarray(image, format="bgr24")
                new.pts, new.time_base = frame.pts, frame.time_base
                target.mux(out.encode(new))
            while waiting and not first:
                held = waiting.pop(0)
                held.stream = copied
                target.mux(held)
        target.mux(out.encode(None))
    return sink.getvalue()


def make_video(images, fps=12, crf=18):
    """Encode pictures as an MP4 without sound."""
    sink = io.BytesIO()
    with av.open(sink, "w", format="mp4") as target:
        out = target.add_stream("libx264", rate=fps, options={"crf": str(crf), "preset": "veryfast"})
        out.codec_context.pix_fmt, out.codec_context.thread_count = "yuv420p", 2
        for i, image in enumerate(images):
            image = np.ascontiguousarray(image[:image.shape[0] // 2 * 2, :image.shape[1] // 2 * 2])
            if i == 0:
                out.codec_context.height, out.codec_context.width = image.shape[:2]
            target.mux(out.encode(av.VideoFrame.from_ndarray(image, format="bgr24")))
        target.mux(out.encode(None))
    return sink.getvalue()


def strip_video(data):
    """Copy picture and sound untouched into a new file, leaving other metadata behind."""
    sink = io.BytesIO()
    with _open(data) as source, av.open(sink, "w", format="mp4") as target:
        streams = [*source.streams.video[:1], *source.streams.audio[:1]]
        copies = {s.index: target.add_stream_from_template(s) for s in streams}
        for packet in source.demux(streams):
            if packet.dts is not None:
                packet.stream = copies[packet.stream.index]
                target.mux(packet)
    return sink.getvalue()
