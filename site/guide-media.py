"""Copy a recorded guide demo into site/assets/guide/: a smaller mp4 and one still per step.

    python site/guide-media.py <out folder of a demo-record run> <name>

Writes site/assets/guide/<name>.mp4 and <name>-<n>.jpg, one still per caption scene, taken
just before the scene ends so it shows what the step did, and prints each step's start time
for site/docs-src/guide.md. Stdlib only; needs ffmpeg on PATH.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

GUIDE = Path(__file__).resolve().parent / "assets" / "guide"


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    run, name = Path(sys.argv[1]), sys.argv[2]
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    GUIDE.mkdir(parents=True, exist_ok=True)
    video = GUIDE / f"{name}.mp4"
    # Small enough for a page: 1280 wide, no audio, the moov atom first so it starts at once.
    ffmpeg(
        *("-i", str(run / manifest["video"])),
        *("-vf", "scale=1280:-2", "-c:v", "libx264", "-crf", "28", "-preset", "slow"),
        *("-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(video)),
    )
    steps = [s for s in manifest["scenes"] if s.get("caption")]
    for n, scene in enumerate(steps, 1):
        at = max(scene["start"], scene["end"] - 0.4)
        still = GUIDE / f"{name}-{n}.jpg"
        ffmpeg("-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "4", str(still))
        minutes, seconds = divmod(int(scene["start"]), 60)
        print(f"{n}. `{minutes}:{seconds:02d}` {scene['caption']}")
    print(f"wrote {video.relative_to(GUIDE.parent.parent)} ({video.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
