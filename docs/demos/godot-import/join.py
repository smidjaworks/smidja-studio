"""Join the godot-import video: the app half demo-record wrote, then the Godot half recorded by hand.

    python docs/demos/godot-import/join.py docs/demos/godot-import/out/godot-import.mp4 godot.mkv

The Godot recording is scaled into the app half's size (padded, never stretched), brought to its
frame rate and stripped of sound, then the two are joined into ``out/godot-import-full.mp4``.
The subtitles are joined too: the app half's ``.srt`` (beside its mp4) as it is, then one cue per
row of ``godot-shots.md``, offset by the app half's length, as ``godot-import-full.srt``. The Godot
half's own cues are written as ``godot.srt`` beside them.

Each shot's start in the Godot recording comes from ``--times`` (seconds, one per shot), else the
shots share the recording evenly. ``--burn`` draws the Godot captions into the picture as the app
half has its own drawn in. Needs ffmpeg and ffprobe on PATH; standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "godot-shots.md"
PAD = "0x1d1824"  # the dusk theme's ground, behind a recording narrower than the app half
CAPTION_STYLE = "FontName=Segoe UI,FontSize=20,PrimaryColour=&H00FFFFFF,BorderStyle=3,Outline=6,BackColour=&H99000000,MarginV=24"

Cue = tuple[float, float, str]


def probe(path: Path) -> tuple[int, int, str, float]:
    """A video's width, height, frame rate (as ffprobe says it, ``30/1``) and length in seconds."""
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate:format=duration",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    data = json.loads(out)
    stream = data["streams"][0]
    return (
        stream["width"],
        stream["height"],
        stream["r_frame_rate"],
        float(data["format"]["duration"]),
    )


def shot_captions(path: Path = SHOTS) -> list[str]:
    """The caption column of the shot table, in order: the rows whose first cell is a number."""
    captions = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0].isdigit():
            captions.append(cells[1])
    if not captions:
        raise SystemExit(f"error: no numbered shot rows in {path}")
    return captions


def stamp(seconds: float) -> str:
    """Seconds as an SRT time, ``00:01:02,345``."""
    ms = round(seconds * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def seconds_of(text: str) -> float:
    h, m, rest = text.strip().replace(".", ",").split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def read_srt(path: Path) -> list[Cue]:
    cues = []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").strip()):
        lines = block.splitlines()
        timing = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if timing is None:
            continue
        start, end = lines[timing].split("-->")
        cues.append((seconds_of(start), seconds_of(end), "\n".join(lines[timing + 1 :])))
    return cues


def write_srt(path: Path, cues: list[Cue]) -> None:
    blocks = [f"{i}\n{stamp(a)} --> {stamp(b)}\n{text}\n" for i, (a, b, text) in enumerate(cues, 1)]
    path.write_text("\n".join(blocks), encoding="utf-8", newline="\n")


def godot_cues(captions: list[str], length: float, times: list[float] | None) -> list[Cue]:
    """One cue per shot: from its start to the next one's (the last to the recording's end)."""
    if times is None:
        share = length / len(captions)
        times = [i * share for i in range(len(captions))]
    if len(times) != len(captions):
        raise SystemExit(f"error: --times gives {len(times)} starts for {len(captions)} shots")
    if times != sorted(times) or times[-1] >= length:
        raise SystemExit("error: --times must rise and stay inside the Godot recording")
    ends = [*times[1:], length]
    return [(a, b, text) for a, b, text in zip(times, ends, captions)]


def normalise(godot: Path, out: Path, size: tuple[int, int], rate: str, burn: Path | None) -> None:
    """The Godot recording at the app half's size and rate, silent, its captions drawn when asked."""
    w, h = size
    chain = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color={PAD},setsar=1,fps={rate}"
    )
    if burn is not None:
        # The subtitles filter's path escaping is hard on Windows: run beside the file instead.
        chain += f",subtitles={burn.name}:force_style='{CAPTION_STYLE}'"
    chain += ",format=yuv420p"
    command = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(godot.resolve()),
        "-vf",
        chain,
        "-an",
    ]
    command += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", str(out.resolve())]
    subprocess.run(command, check=True, cwd=burn.parent if burn else None)


def join(app: Path, middle: Path, out: Path) -> None:
    command = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(app), "-i", str(middle)]
    command += ["-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]"]
    command += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p"]
    command += ["-movflags", "+faststart", str(out)]
    subprocess.run(command, check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Join the app half and the Godot half of the godot-import demo."
    )
    parser.add_argument("app", type=Path, help="the app half: demo-record's out/godot-import.mp4")
    parser.add_argument(
        "godot", type=Path, help="the Godot half, as recorded (any size, rate or container)"
    )
    parser.add_argument("-o", "--output", type=Path, default=HERE / "out" / "godot-import-full.mp4")
    parser.add_argument(
        "--times", help="each shot's start in the Godot recording, seconds: 0,6.5,14,..."
    )
    parser.add_argument(
        "--burn", action="store_true", help="draw the Godot captions into its picture"
    )
    parser.add_argument("--force", action="store_true", help="write over an existing output")
    args = parser.parse_args(argv)

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise SystemExit(f"error: {tool} is not on PATH")
    app_srt = args.app.with_suffix(".srt")
    for path in (args.app, args.godot, app_srt):
        if not path.is_file():
            raise SystemExit(f"error: {path} is not there")
    if args.output.exists() and not args.force:
        raise SystemExit(f"error: {args.output} exists; --force writes over it")
    args.output.parent.mkdir(parents=True, exist_ok=True)

    w, h, rate, app_length = probe(args.app)
    *_, godot_length = probe(args.godot)
    times = [float(t) for t in args.times.split(",")] if args.times else None
    godot = godot_cues(shot_captions(), godot_length, times)
    godot_srt = args.output.with_name("godot.srt")
    write_srt(godot_srt, godot)
    shifted = [(a + app_length, b + app_length, text) for a, b, text in godot]
    full_srt = args.output.with_suffix(".srt")
    write_srt(full_srt, read_srt(app_srt) + shifted)

    middle = args.output.with_name("godot-half.mp4")
    normalise(args.godot, middle, (w, h), rate, godot_srt if args.burn else None)
    join(args.app, middle, args.output)

    print(f"app half {app_length:.1f}s + Godot half {godot_length:.1f}s at {w}x{h}, {rate} fps")
    for a, b, text in shifted:
        print(f"  {stamp(a)} --> {stamp(b)}  {text}")
    print(f"written to {args.output}, {full_srt.name} and {godot_srt.name} beside it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
