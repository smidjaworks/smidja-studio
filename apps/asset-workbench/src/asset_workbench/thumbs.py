"""Shrinking images into the JPEG thumbnails the page shows.

The generated grid and the library grid want the same thing -- a small flat
picture -- so the flattening and the shrinking live here once. A video clip's
thumbnail is its first frame and an audio track's is its waveform, so every grid,
strip and picker that shows renders shows clips and tracks without a case of its own.
PyAV (``av``) decodes both; it comes with frame-extractor, which the build half uses.
"""

from __future__ import annotations

import wave
from array import array
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, UnidentifiedImageError

from comfy_batch import media_of
from sprite_workbench.thumbs import flatten_over_white, jpeg_thumbnail

from . import media

# A waveform is drawn this size, then shrunk like any picture. It is a PNG of grey bars on
# nothing, so it sits on whatever the theme puts under it, as the page's own waveforms
# (shared/track_player.tsx) do; the page draws those wherever it knows a picture is a track.
WAVE_SIZE = (640, 360)
WAVE_BARS = 96
WAVE_COLOUR = (128, 128, 136, 200)
# Decoded at a low rate: only the loudness of each bar is wanted.
WAVE_RATE = 8000


def png_thumbnail(image: Image.Image, width: int) -> bytes:
    """A PNG of ``image`` shrunk to ``width``, keeping its aspect and its transparency."""
    height = max(1, round(image.height * width / image.width))
    shrunk = image.resize((width, height), Image.Resampling.BILINEAR)
    buffer = BytesIO()
    shrunk.save(buffer, "PNG", optimize=True)
    return buffer.getvalue()


def thumbnail_type(body: bytes) -> str:
    """The media type of a thumbnail: a track's is a PNG, everything else a JPEG."""
    return "image/png" if body.startswith(b"\x89PNG") else "image/jpeg"


def thumbnail_of_file(path: Path, width: int) -> bytes:
    """A thumbnail of a render: a JPEG of an image (animated formats use their first
    frame) or of a video clip's first frame, or a PNG of an audio track's waveform."""
    thumb = media.of(media_of(Path(path).name)).thumb
    if thumb == "frame":
        return jpeg_thumbnail(video_poster(path), width)
    if thumb == "waveform":
        return png_thumbnail(waveform(path), width)
    with Image.open(path) as opened:
        opened.seek(0)
        return jpeg_thumbnail(flatten_over_white(opened), width)


def clip_info(path: Path) -> dict:
    """``{"frames", "fps", "seconds", "width", "height"}`` of a clip, for the page's player to step
    it frame by frame and to say which frame it is on."""
    import av

    try:
        with av.open(str(path)) as container:
            stream = container.streams.video[0]
            fps = float(stream.average_rate or stream.guessed_rate or 0)
            width, height = stream.codec_context.width, stream.codec_context.height
            frames = stream.frames or sum(1 for _ in container.decode(video=0))
    except (av.error.FFmpegError, IndexError, OSError) as exc:
        raise UnidentifiedImageError(f"cannot read the video {Path(path).name}") from exc
    seconds = frames / fps if fps else 0.0
    return {
        "frames": frames,
        "fps": round(fps, 3),
        "seconds": round(seconds, 3),
        "width": width,
        "height": height,
    }


def clip_frame(path: Path, index: int) -> Image.Image:
    """Frame ``index`` of a clip (counted from 0), as an RGB picture; past the end, the last one."""
    import av

    last = None
    try:
        with av.open(str(path)) as container:
            stream = container.streams.video[0]
            fps = float(stream.average_rate or stream.guessed_rate or 0)
            if fps and stream.time_base and index > 0:
                # From the keyframe before it, then forward to the frame wanted.
                container.seek(
                    int(index / fps / stream.time_base),
                    stream=stream,
                    backward=True,
                    any_frame=False,
                )
            for frame in container.decode(stream):
                last = frame
                if frame.time is None or not fps or round(frame.time * fps) >= index:
                    break
    except (av.error.FFmpegError, IndexError, OSError) as exc:
        raise UnidentifiedImageError(f"cannot read the video {Path(path).name}") from exc
    if last is None:
        raise UnidentifiedImageError(f"the video {Path(path).name} has no frames")
    return last.to_image().convert("RGB")


def video_poster(path: Path) -> Image.Image:
    """A clip's first frame, as an RGB picture."""
    import av

    try:
        with av.open(str(path)) as container:
            for frame in container.decode(video=0):
                return frame.to_image().convert("RGB")
    except (av.error.FFmpegError, IndexError, OSError) as exc:
        raise UnidentifiedImageError(f"cannot read the video {Path(path).name}") from exc
    raise UnidentifiedImageError(f"the video {Path(path).name} has no frames")


def _samples(path: Path) -> array:
    """A track's samples, mono 16-bit at WAVE_RATE."""
    import av

    samples = array("h")
    try:
        with av.open(str(path)) as container:
            resampler = av.AudioResampler(format="s16", layout="mono", rate=WAVE_RATE)
            for frame in container.decode(audio=0):
                for out in resampler.resample(frame):
                    samples.frombytes(bytes(out.planes[0])[: out.samples * 2])
    except (av.error.FFmpegError, IndexError, OSError) as exc:
        raise UnidentifiedImageError(f"cannot read the audio {Path(path).name}") from exc
    return samples


def as_wav(path: Path) -> bytes:
    """A track as a 16-bit wav at its own rate, for a game that reads no track of its kind."""
    import av
    from av.error import FFmpegError

    held = BytesIO()
    try:
        with av.open(str(path)) as container:
            stream = container.streams.audio[0]
            channels = min(stream.channels, 2)
            layout = "stereo" if channels == 2 else "mono"
            resampler = av.AudioResampler(format="s16", layout=layout, rate=stream.rate)
            with wave.open(held, "wb") as made:
                made.setnchannels(channels)
                made.setsampwidth(2)
                made.setframerate(stream.rate)
                for frame in container.decode(stream):
                    for out in resampler.resample(frame):
                        made.writeframes(bytes(out.planes[0])[: out.samples * 2 * channels])
    except (FFmpegError, IndexError, OSError) as exc:
        raise UnidentifiedImageError(f"cannot read the audio {Path(path).name}") from exc
    return held.getvalue()


def reads_as_sound(data: bytes) -> bool:
    """Whether ``data`` is a sound ``_samples`` can read: the reader opens it and finds an
    audio stream whose first frame decodes. A sound with no frames yet is one (its waveform is
    a flat line), so what this takes is what a track's tile can draw."""
    import av
    from av.error import FFmpegError

    try:
        with av.open(BytesIO(data), "r") as container:
            if not container.streams.audio:
                return False
            for _ in container.decode(audio=0):
                break
    except (FFmpegError, IndexError, OSError):
        return False
    return True


def peaks(path: Path, bars: int) -> dict:
    """``{"seconds", "peaks"}``: a track's length and its loudness in ``bars`` steps, each 0 to 1
    against the loudest, for the page to draw a waveform in the theme's own colours."""
    samples = _samples(path)
    seconds = len(samples) / WAVE_RATE
    if not samples:
        return {"seconds": 0.0, "peaks": [0.0] * bars}
    step = len(samples) / bars
    found = [
        max(
            (abs(v) for v in samples[int(i * step) : max(int(i * step) + 1, int((i + 1) * step))]),
            default=0,
        )
        for i in range(bars)
    ]
    loudest = max(found) or 1
    return {"seconds": round(seconds, 2), "peaks": [round(v / loudest, 3) for v in found]}


def waveform(path: Path) -> Image.Image:
    """A track's loudness over time, drawn as bars mirrored about the middle."""
    samples = _samples(path)
    width, height = WAVE_SIZE
    picture = Image.new("RGBA", WAVE_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    middle = height // 2
    if not samples:
        draw.line([(0, middle), (width, middle)], fill=WAVE_COLOUR, width=2)
        return picture
    step = max(1, len(samples) // WAVE_BARS)
    peaks = [
        max((abs(v) for v in samples[i : i + step]), default=0)
        for i in range(0, len(samples), step)
    ][:WAVE_BARS]
    loudest = max(peaks) or 1
    pitch = width / len(peaks)
    for k, peak in enumerate(peaks):
        half = max(1, round(peak / loudest * (height * 0.42)))
        left = round(k * pitch + pitch * 0.2)
        draw.rectangle(
            [
                left,
                middle - half,
                max(left + 1, round((k + 1) * pitch - pitch * 0.2)),
                middle + half,
            ],
            fill=WAVE_COLOUR,
        )
    return picture
