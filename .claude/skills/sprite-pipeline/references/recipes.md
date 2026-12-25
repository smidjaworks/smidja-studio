# Recipes: goal → commands

Starting points only. Every flag shown here is still checked against the evidence as
`stages.md` describes. `<name>` is the video's file stem. `$smidja` is this repository's full
path, and `$app` the app's environment, which holds every tool's command from any folder:

```powershell
$app = "$smidja/apps/asset-workbench"
```

## "sprite sheet" from a video

The documented end-to-end run (the root README's):

```powershell
uv run --project $app extract-frames path/to/<name>.mp4
uv run --project $app pick-frames frames/<name> --unique --pick sharpest
uv run --project $app remove-background picked/<name> --soft 40 --despill
uv run --project $app pack-sprites cutouts --trim
```

For a set number of frames ("a walk of 8"), the pick is instead (without `--loop` for a movement
that happens once):

```powershell
uv run --project $app pick-frames frames/<name> --count 8 --loop
```

When the frames drift in size, survey the cutouts and normalise before the pack:

```powershell
uv run --project $app size-frames cutouts
uv run --project $app size-frames cutouts --normalise
uv run --project $app pack-sprites sized/cutouts --trim
```

## "gif" / "animation" from a video

The same first three stages, then:

```powershell
uv run --project $app build-animation cutouts --fps 8 --hold last=400
```

## "both" / "everything"

The first three stages, then `pack-sprites` and `build-animation` over the same `cutouts`.

## Starting mid-chain

Drop the stages the input has already been through. For a folder of frames:

```powershell
uv run --project $app pick-frames <folder> --unique --pick sharpest
uv run --project $app remove-background picked/<folder name> --soft 40 --despill
```

For a folder of cutouts:

```powershell
uv run --project $app pack-sprites <folder> --trim
```

## "cut out" pixel-art renders

For a folder of image-model "pixel art" (soft-edged blocks on a flat background):

```powershell
uv run --project $app remove-background <folder> -m pixel --grid auto -t 24
```

`-m halo` instead when the probe still shows a pale ring, `-m checker` for a painted
checkerboard, `-m outline` for a busy backdrop; `stages.md` says which.

## Single stage

For "just extract", "just pick", "just cut out", "just pack" or "just animate", run the one
command, with the flags `stages.md` settles on.

## Output name collisions

`remove-background` writes a folder input straight into `cutouts/`, and
`pack-sprites`/`build-animation` then name their output after that folder (`cutouts.png`,
`cutouts.gif`). When two clips go through in the same place, give the key step
`-o cutouts/<name>` so each clip keeps its own folder and the sheet is named `<name>.png`.
