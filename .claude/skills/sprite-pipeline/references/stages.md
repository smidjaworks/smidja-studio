# Stages: the judgment calls

Only the decisions each tool leaves to you. For every flag and its default, see the tool's
own README: [frame-extractor](../../../../tools/frame-extractor/README.md),
[frame-picker](../../../../tools/frame-picker/README.md),
[background-remover](../../../../tools/background-remover/README.md),
[sprite-packer](../../../../tools/sprite-packer/README.md),
[animation-builder](../../../../tools/animation-builder/README.md).

## extract-frames

Every decoded frame gets written, so a minute of 60 fps footage is 3600 PNGs.

- Always `--dry-run` first. Anything over about 600 frames is worth a sentence to the user
  before you write it.
- If the user mentions a moment ("the jump at 3s", "only the first two seconds"), pass
  `--start`/`--end` in seconds instead of extracting everything and throwing frames away later.
- Otherwise use no flags. The output is `frames/<video name>/`.

## pick-frames

The goal is one frame per distinct pose.

- Default for footage from extract-frames: `--unique --pick sharpest`. Sharpest is what makes
  grouping worthwhile, because it takes the crispest frame of each still stretch.
- Dry-run it and read `N of M frames`:
  - It collapsed to 1, or a `note:` says so: drop `-t` to `2`–`3`.
  - It kept nearly all of them, or a `note:` says almost nothing grouped: raise `-t` to
    `8`–`10`.
  - For a walk or run cycle, 6–16 frames is the useful range. For an idle, 4–8.
- If the user gives a count ("8 frames"), use `--count N` in place of the grouping: it picks the N
  frames that say the movement best. Add `--loop` for what repeats (a walk, a run, an idle). It
  replaces `--unique`, `--scenes`, `--pick`, `--skip-blur` and `--max`, which the tool refuses
  beside it, and may answer fewer than N when the movement holds fewer poses.
- If the footage cuts between shots, add `--scenes`. Use `--compare all` only when a pan
  goes away and comes back to a pose already kept.
- For a camera that drifts slowly, use `--compare first` so the drift eventually breaks a run.
- Output is `picked/<folder name>/`.

## remove-background

This is the stage most worth looking at. The numbers won't show a halo.

- Leave out the colour and let it sample the border. The summary names the colour it
  picked; if that's not the obvious background, pass the colour explicitly.
- **Probe one frame before the batch.** Key a single representative image into the
  scratchpad, Read the result, and zoom in on the outline mentally:
  - hard staircase edge, or a pale/tinted rim → `--soft 40 --despill` (the documented
    end-to-end setting; start there for anti-aliased art)
  - JPEG-ish noise left as specks in the background → raise `-t` to `20`–`30`
  - holes punched in the subject → `-t` too high; lower it
  - background trapped inside the subject (between arm and body, through a window) that
    should go → `--everywhere`, but only if the subject has no same-coloured parts such as
    eye whites or teeth. Check the probe for exactly that.
- **Pixel art takes a different method** (`-m`). The default `smooth` fades every edge,
  which smears pixel art; the others keep each pixel whole or clear it. Pick by the probe:
  - upscaled pixel art (an image model's "pixel art", blocks of 6–16 px with soft edges;
    a smooth run prints a `note:` naming the block size) → `-m pixel --grid auto -t 24`
  - a pale ring left round the sprite by a hard key → `-m halo -t 24` (add `--grid auto`
    for upscaled art); the ring is repainted in the outline's colour, not cleared
  - a painted grey-and-white "transparency" checkerboard → `-m checker -t 24 --grid auto`
  - a gradient or busy backdrop behind a sprite with a closed dark outline →
    `-m outline --grid auto`; it keeps background enclosed by the outline (between legs)
  - `--soft`, `--despill` and `--defringe` are `smooth`'s only; the CLI refuses them with
    another method, and `--grid` with `smooth`.
- A `note:` saying almost nothing matched usually means the wrong colour, or `-t` is too low.
  Almost everything matched means the subject went with the background, so lower `-t`.
- A folder of images is keyed per image unless you name a colour. Keep it that way when
  the lighting drifts over the clip.
- Output: `cutouts/<folder name>/` for a folder, `cutouts/<name>.png` for one picture.

## sequence-frames

Instead of `pick-frames`, when the frames are known: `--frames 8,10,13,10`, `7-51/2` (every second),
`46-6/4` (backwards). Numbers count from 0 in the folder, which is the number `extract-frames` wrote
as long as every frame was extracted. The copies are named by their place, so the later stages keep
the order. It decides nothing, so there is nothing to probe: `--dry-run` says the frames back.

## clean-sprites

Optional, straight after the cutouts and before `size-frames` (a resize blends strays in).
Reach for it when the probe shows white dots on the outline, crumbs beside the sprite or tiny
holes in it.

- Name the background that was removed: `--background <colour>`, the one the
  `remove-background` summary printed. Without it only loose specks and pinholes are found.
- `--dry-run` first. A `note:` that more than 5% of a frame went, or pale effects (sweat, sparks,
  dust) in the frames, → a lower `--tolerance` (24) or `--speck-size`.
- Upscaled pixel art → `--grid auto`, as for the key.
- `--enclosed` only when the subject has no eye whites, teeth or other part of that colour.
- `--odd` can take a glint in an eye. Only when asked for, and check the result by eye.
- Output: `cleaned/<folder>/`, which the later stages read like cutouts.

## place-frames

Optional, on the cutouts and before `size-frames`, for a character that crosses the picture (a jump):
`--size WxH --at X,Y X,Y …`, a corner per frame or one for all. Read a few cutouts to find the row
the feet stand on; the box's bottom goes there. Nothing is scaled. When one box suits every frame,
`size-frames --crop` does it.

## size-frames

Optional, between the cutouts and the pack. Always survey first: `size-frames <cutouts>` with
no mode writes nothing and prints each frame's height and drift from the median.

- **Nothing flagged** at the default 10%: skip the stage and pack the cutouts as they are.
- **Frames flagged** (a zooming camera, a model drawing one frame taller): `--normalise`. Look
  at which frames are off first. A crouch or landing is short on purpose: `--keep <n,…>`
  (frames count from 1). A clip that zoomed out from the start: `--reference 1`.
- The user asks for a size ("32x32", "64 tall", "game size"): `--to WxH --anchor feet` for a
  character, `--to WxH` (centre) for a prop or icon. Pixel-art renders: `--to art` gives the
  painted size; a render that is not pixel art needs `--resample smooth`.
- A `note:` that frames are not cut means they have no transparency: run `remove-background`
  first.
- Output: `sized/<folder>/`, which `pack-sprites` and `build-animation` read like cutouts.

## warp-frames

For a flat drawing (a rug, a floor pattern, a sign, a wall hanging) that has to lie in an isometric
room. Last before the pack, on the cutout at full size: it shrinks and tilts in one go, so no
`size-frames --to` before it. Cut it to itself first (`size-frames --crop character --room 0`).

- Floor: `--floor WxD --tile WxH`, tiles along the right wall and along the left one.
- Wall: `--wall left|right --wide TILES --tile WxH`. The height follows from the drawing.
- `--tile` is the game's own (`120x60`, `64x32`): read it in the game or ask, never guess.
- Anywhere else: `--corners X,Y X,Y X,Y X,Y`, clockwise from the top left.
- Painted art needs `--resample smooth`; pixel art keeps the default.
- It cannot show a side that was not drawn. A table or a character from another angle is a new
  render, not a warp.
- Output: `warped/<folder>/`, which `pack-sprites` reads like cutouts.

## pack-sprites

- For cutouts, always `--trim`. The atlas keeps the offsets, so animation stays registered.
- **Frames of one animation** keep the default `grid`. The engine can slice it by columns,
  rows and cell size.
- **Assorted sprites of different sizes** (icons, props, a mixed folder) get
  `--layout packed --trim`.
- If the user mentions Godot, Unity, a GPU or texture limits, add `--pot`.
- "Strip", "one row" or "horizontal" means `-c <frame count>`. Frames that bleed into each
  other when filtered need `-p 2`.
- If a `note:` says most of the sheet is empty, a grid is the wrong layout. Switch to
  `--layout packed` unless the user needs a grid.
- Output: `sheets/<folder>.png` plus `.json`.

## build-animation

- Frame rate: fps 8 for a handful of poses (under 10 frames), 12 for denser motion.
- The shape of the motion decides the flags:
  - one-shot action (attack, jump, hit): `--hold last=400` so the final pose reads
  - idle, breathing or hover: `--boomerang`
  - cycle (walk, run): nothing extra, it loops forever by default
- Format: "gif" means gif. If they didn't name one and the cutouts have soft edges (`--soft`
  was used), prefer `--format webp`, because gif cuts alpha hard at 50%. If a `note:` says
  gif timing was rounded and the user cares about timing, switch to webp or apng.
- For large frames, a preview request ("small", "to paste") gets `--scale 0.5 --resample
  lanczos`. Nearest-neighbour downscaling drops whole rows of pixels; the tool warns about it.
- Output: `anims/<folder>.<ext>` plus `.json`.
