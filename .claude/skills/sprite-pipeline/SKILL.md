---
name: sprite-pipeline
description: >
  Run this repo's sprite tools (extract-frames, pick-frames, sequence-frames, remove-background, clean-sprites,
  place-frames, size-frames, warp-frames, pack-sprites, build-animation) from nothing more than a path and a goal. Works out which stage
  the input is at, chooses the flags from what the footage actually looks like, and runs one
  stage or the whole chain. Use when the user hands over a video, a folder of frames, or a folder
  of cutouts and says extract, pick, thin out, cut out, remove background, stray pixels, clean up, resize, same height,
  perspective, isometric, on the floor, on the wall, sprite sheet, pack, gif, animate, or "run the pipeline", or just pastes a path from frames/,
  picked/, cutouts/, cleaned/, sized/.
---

# Sprite pipeline driver

The user gives a path and, at most, a goal word. You pick the tool, the arguments and the
output folder, run it, and report. They should never have to know a flag.

Paths in this file are relative to the repository root. `AGENTS.md` covers how the tools are
built. Each tool's `README.md` is the authority on its flags; `references/stages.md` says
which of those flags to reach for and when, and `references/recipes.md` maps goal words to
command sequences.

## Output contract

Non-negotiable.

- For each stage: the command exactly as run, in a fenced block, then the summary lines it
  actually printed (trim per-image lines to the first two and the totals).
- Under any flag that is not a default, one short line saying why: `--soft 40 --despill:
  anti-aliased outline left a white rim`.
- End with the final output path or paths. Nothing else: no intro, no recap of the pipeline,
  no list of other things they could try.
- **Ask at most one question**, and only in two cases: the goal is unclear once the cutouts
  exist ("sheet or animation?"), or the run would overwrite existing output. Everything else
  you decide.

## 1. Work out where the input is in the chain

Look before choosing. Don't ask.

| input                                                       | starts at           |
| ----------------------------------------------------------- | ------------------- |
| a video file (`.mp4`, `.mov`, `.webm`, …)                   | `extract-frames`    |
| folder of many consecutive opaque frames, often `frames/…`  | `pick-frames`       |
| a handful of opaque images on a flat background, `picked/…` | `remove-background` |
| images with real transparency, often `cutouts/…`            | the goal decides    |

The folder name is a hint, not proof. When it doesn't settle the question, check the pixels:
open one image with Read, and test alpha with

```powershell
uv run --project tools/background-remover python -c "from PIL import Image; im=Image.open(r'<file>'); print(im.mode, im.getextrema()[-1] if im.mode in ('RGBA','LA') else 'no alpha')"
```

A `manifest.json` in the folder, or a `.json` sidecar beside a file, also tells you which tool
produced it: `frames_decoded` means frame-extractor wrote it, `source.frames_found` means
frame-picker did.

## 2. Work out where it should end

The goal word sets the last stage (`references/recipes.md`):

- "frames", "extract" → stop after `extract-frames`
- "pick", "thin", "dedupe", "keyframes" → stop after `pick-frames`
- frame numbers given ("frames 8, 10, 13, 10", "every second from 7 to 51"), "backwards", "hold the
  last frame" → `sequence-frames` instead of `pick-frames` (`stages.md`)
- "cut out", "remove background", "transparent" → stop after `remove-background`
- "stray pixels", "white dots", "specks", "clean up" → `clean-sprites` on the cutouts (`stages.md`)
- "same height", "normalise", "resize", "32x32", "smaller" → `size-frames` (`stages.md`); before
  a pack or an animation, survey with it and normalise only when frames are flagged
- a jump or a fall that has to stay in its cell, or a place given per frame → `place-frames`, before
  `size-frames` (`stages.md`)
- "perspective", "isometric", "lay it on the floor", "hang it on the wall" → `warp-frames` on the
  full-size cutout, instead of `size-frames` (`stages.md`)
- many single pictures, each to be cut out and brought to a size of its own ("all the furniture",
  "the inn's props") → one JSON list and `cut-list` from `libs/sprite-workbench`
  (`uv run cut-list --help` says what the list holds), not a chain per picture
- "who is taller", "line them up", "at one scale" → `contact-sheet --layout one-scale` on the cutouts
- "sheet", "atlas", "spritesheet", "pack", "godot", "unity" → `pack-sprites`
- "gif", "webp", "apng", "animation", "preview", "loop" → `build-animation`
- "everything", "both" → both endings from the same cutouts

With no goal at all, run up to the cutouts, then ask your one question.

## 3. Choose the flags from evidence

Defaults are a starting point. Before a stage writes anything, check it:

1. **Dry run first** when the choice matters (picking, keying): add `--dry-run` and read the
   summary. Every tool supports it and prints what a real run would do.
2. **Look at pixels** where a number can't tell you: background keying and gif quality. Key a
   single image into the scratchpad (`-o <scratchpad>/probe.png`), Read it, and judge the
   edge before running the whole folder.
3. **Obey `note:` lines.** Each one names the exact fix. Apply it and rerun that stage,
   and say you did.
4. **Retry at most twice** per stage. If it still looks wrong, report what you saw and the
   best result rather than looping.

The per-tool judgment calls are in `references/stages.md`. Read the section for every
stage you are about to run.

## 4. Run it

- The app's environment holds every tool's command. Set `$smidja` to this repository's full path
  and run each as `uv run --project $smidja/apps/asset-workbench <command>`, from any folder.
- Stand in the folder that holds the user's file, or the one they name for the results: every
  output lands there side by side (`frames/`, `picked/`, `cutouts/`, `sized/`, `sheets/`,
  `anims/`). When that is inside this repository, stand in the tool's own folder instead
  (`tools/frame-extractor`), where git ignores all of these.
- Give the user's path relative to where you stand, or whole.
- Feed each stage the exact folder the previous one printed after `written to`. Don't
  reconstruct it.
- **Never pass `--force` silently.** If the target output already exists, say so and ask
  whether to overwrite it or write beside it (`-o picked/<name>-2`). That is your one question.
- If the user names an output location, pass it with `-o` on the last stage only.
- A stage that exits `2` means a usage or path problem: read the stderr, fix the command,
  and run it again. A stage that exits `1` means the library failed: stop and report it.
