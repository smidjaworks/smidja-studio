"""Copy a recorded guide demo into docs/guide/media/: a smaller mp4 and one still per step.

    python docs/guide/media.py <out folder of a demo-record run> <name>[:first-last] ...

Writes docs/guide/media/<name>.mp4 and <name>-<n>.jpg, one still per caption scene, taken
just before the scene ends so it shows what the step did, and prints each step's start time
for docs/guide/src/guide.md. A recording is silent; the sounds its page played (the manifest's
"sounds") are laid into the mp4 where they were heard, and a run without any has no sound
track. One recording can make several runs: `<name>:1-5` cuts caption
scenes 1 to 5 (counted from 1) into their own video, its times starting at 0:00.
Stdlib only; needs ffmpeg on PATH. Then `git add` them and run build.py, which copies them
into html/assets/guide/ (and the site's copy).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

GUIDE = Path(__file__).resolve().parent / "media"


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


# How loud the sounds of a run are together (LUFS, as speech on the web), and their loudest peak.
LOUDNESS, PEAK = -16.0, -1.5


def heard(sounds: list[dict], begin: float, end: float) -> list[dict]:
    """The sounds heard from `begin` to `end` of the recording, rebased to start at 0. One that
    goes on past the end is cut there, and one from before the beginning is left out.

    >>> [(s["at"], s["seconds"]) for s in heard([{"at": 1, "seconds": 2}, {"at": 6, "seconds": 9}], 5, 10)]
    [(1, 4)]
    """
    return [
        {**s, "at": s["at"] - begin, "seconds": min(s["seconds"], end - s["at"])}
        for s in sounds
        if begin <= s["at"] < end
    ]


def mix_of(sounds: list[dict], length: float) -> str:
    """The ffmpeg graph that puts each sound (input 1, 2, ...) at its second over `length` seconds of
    silence, so the sound track is as long as the picture. A few milliseconds of fade keep one that
    was stopped halfway from clicking."""
    parts = [f"anullsrc=channel_layout=stereo:sample_rate=48000,atrim=end={length:.3f}[s0]"]
    parts += [
        f"[{n}:a]atrim={s['offset']:.3f}:{s['offset'] + s['seconds']:.3f},asetpts=PTS-STARTPTS,"
        f"aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.005,"
        f"areverse,afade=t=in:d=0.01,areverse,adelay={round(s['at'] * 1000)}:all=1[s{n}]"
        for n, s in enumerate(sounds, 1)
    ]
    every = "".join(f"[s{n}]" for n in range(len(parts)))
    return ";".join([*parts, f"{every}amix=inputs={len(parts)}:duration=first:normalize=0"])


def gain_for(files: list[str], mix: str) -> float:
    """The one gain (dB) that brings the whole mix to LOUDNESS without its peak passing PEAK. One
    for all, so a whisper stays quieter than a cheer."""
    graph = f"{mix},ebur128=peak=true:framelog=quiet[out]"
    ran = subprocess.run(
        [
            *("ffmpeg", "-hide_banner", "-f", "lavfi", "-i", "color=s=16x16:d=0.1", *files),
            *("-filter_complex", graph, "-map", "[out]", "-f", "null", "-"),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    loud = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", ran.stderr)[-1])
    peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", ran.stderr)[-1])
    return min(LOUDNESS - loud, PEAK - peak)


def sound_args(run: Path, sounds: list[dict], length: float) -> tuple[list[str], list[str]]:
    """What ffmpeg is told for a run's sounds: their files, and how they go into the mp4."""
    if not sounds:
        return [], ["-an"]
    files = [arg for s in sounds for arg in ("-i", str(run / s["file"]))]
    mix = mix_of(sounds, length)
    graph = f"{mix},volume={gain_for(files, mix):.2f}dB[a]"
    track = ["-filter_complex", graph, "-map", "0:v", "-map", "[a]"]
    return files, [*track, "-c:a", "aac", "-b:a", "128k"]


def cut(run: Path, manifest: dict, name: str, steps: list[dict]) -> None:
    """Write one run's video and stills from its caption scenes, rebased to start at 0."""
    begin, end = steps[0]["start"], steps[-1]["end"]
    video = GUIDE / f"{name}.mp4"
    sounds = heard(manifest.get("sounds") or [], begin, end)
    # The film ends a little before its last scene's time does; the sound goes no further.
    length = min(end, manifest.get("duration") or end) - begin
    files, track = sound_args(run, sounds, length)
    # Small enough for a page: 1280 wide, the moov atom first so it starts at once.
    ffmpeg(
        *("-ss", f"{begin:.2f}", "-to", f"{end:.2f}", "-i", str(run / manifest["video"]), *files),
        *("-vf", "scale=1280:-2", "-c:v", "libx264", "-crf", "28", "-preset", "slow"),
        *("-pix_fmt", "yuv420p", *track, "-movflags", "+faststart", str(video)),
    )
    print(f"## {name}")
    for n, scene in enumerate(steps, 1):
        start = scene["start"] - begin
        # A second before the scene ends: the recording shows the next caption a little before
        # its scene's start, so 0.4 s caught it on some stills. A short scene takes its middle.
        end = scene["end"] - begin
        at = max(start + (end - start) / 2, end - 1.0)
        still = GUIDE / f"{name}-{n}.jpg"
        ffmpeg("-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "4", str(still))
        minutes, seconds = divmod(int(start), 60)
        print(f"{n}. `{minutes}:{seconds:02d}` {scene['caption']}")
    print(
        f"wrote {video.relative_to(GUIDE.parents[2]).as_posix()} ({video.stat().st_size // 1024} KB)"
    )
    if sounds:
        print(f"with sound: {len(sounds)} played; say so in the video's alt line")


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    run = Path(sys.argv[1])
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    steps = [s for s in manifest["scenes"] if s.get("caption")]
    GUIDE.mkdir(parents=True, exist_ok=True)
    for arg in sys.argv[2:]:
        name, _, span = arg.partition(":")
        first, _, last = span.partition("-")
        part = steps[int(first) - 1 : int(last)] if span else steps
        if not part:
            print(f"{arg}: no caption scenes there ({len(steps)} in the run)", file=sys.stderr)
            return 2
        cut(run, manifest, name, part)
    return 0


if __name__ == "__main__":
    sys.exit(main())
