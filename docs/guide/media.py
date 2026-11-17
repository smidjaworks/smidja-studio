"""Copy a recorded guide demo into docs/guide/media/: a smaller mp4 and one still per step.

    python docs/guide/media.py <out folder of a demo-record run> <name>[:first-last] ...

Writes docs/guide/media/<name>.mp4 and <name>-<n>.jpg, one still per caption scene, taken
just before the scene ends so it shows what the step did, and prints each step's start time
for docs/guide/src/guide.md. One recording can make several runs: `<name>:1-5` cuts caption
scenes 1 to 5 (counted from 1) into their own video, its times starting at 0:00.
Stdlib only; needs ffmpeg on PATH. Then `git add` them and run build.py, which copies them
into html/assets/guide/ (and the site's copy).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

GUIDE = Path(__file__).resolve().parent / "media"


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


def cut(source: Path, name: str, steps: list[dict]) -> None:
    """Write one run's video and stills from its caption scenes, rebased to start at 0."""
    begin, end = steps[0]["start"], steps[-1]["end"]
    video = GUIDE / f"{name}.mp4"
    # Small enough for a page: 1280 wide, no audio, the moov atom first so it starts at once.
    ffmpeg(
        *("-ss", f"{begin:.2f}", "-to", f"{end:.2f}", "-i", str(source)),
        *("-vf", "scale=1280:-2", "-c:v", "libx264", "-crf", "28", "-preset", "slow"),
        *("-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(video)),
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
        cut(run / manifest["video"], name, part)
    return 0


if __name__ == "__main__":
    sys.exit(main())
