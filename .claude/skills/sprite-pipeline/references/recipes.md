# Recipes: goal → commands

Starting points only. Every flag shown here is still checked against the evidence as
`stages.md` describes. `<name>` is the video's file stem. Commands run from the folder
of the first tool used.

## "sprite sheet" from a video

The documented end-to-end run over `samples/fox-girl.mp4`, from `tools/frame-extractor/`:

```powershell
uv run extract-frames ../../samples/<name>.mp4
uv run --project ../frame-picker pick-frames frames/<name> --unique --pick sharpest
uv run --project ../background-remover remove-background picked/<name> --soft 40 --despill
uv run --project ../sprite-packer pack-sprites cutouts --trim
```

When the frames drift in size, survey the cutouts and normalise before the pack:

```powershell
uv run --project ../frame-sizer size-frames cutouts
uv run --project ../frame-sizer size-frames cutouts --normalise
uv run --project ../sprite-packer pack-sprites sized/cutouts --trim
```

## "gif" / "animation" from a video

The same first three stages, then:

```powershell
uv run --project ../animation-builder build-animation cutouts --fps 8 --hold last=400
```

## "both" / "everything"

The first three stages, then `pack-sprites` and `build-animation` over the same `cutouts`.

## Starting mid-chain

Drop the stages the input has already been through. From `frame-picker/`, for a folder
of frames:

```powershell
uv run pick-frames <folder> --unique --pick sharpest
uv run --project ../background-remover remove-background picked/<folder name> --soft 40 --despill
```

From `sprite-packer/` (or `animation-builder/`), for a folder of cutouts:

```powershell
uv run pack-sprites <folder> --trim
```

## "cut out" pixel-art renders

For a folder of image-model "pixel art" (soft-edged blocks on a flat background),
from `tools/background-remover/`:

```powershell
uv run remove-background <folder> -m pixel --grid auto -t 24
```

`-m halo` instead when the probe still shows a pale ring, `-m checker` for a painted
checkerboard, `-m outline` for a busy backdrop; `stages.md` says which.

## Single stage

For "just extract", "just pick", "just cut out", "just pack" or "just animate", run the one
command from that tool's own folder, with the flags `stages.md` settles on.

## Output name collisions

`remove-background` writes a folder input straight into `cutouts/`, and
`pack-sprites`/`build-animation` then name their output after that folder (`cutouts.png`,
`cutouts.gif`). When two clips go through in the same place, give the key step
`-o cutouts/<name>` so each clip keeps its own folder and the sheet is named `<name>.png`.
