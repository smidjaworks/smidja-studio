# sprite-workbench — what it does

What sprite-workbench does for the person using it, in their words: an
artist or game developer with some footage, or a folder of frames, who
wants a sprite sheet and an animation out of it. Nothing here is about how
it is built; `spec.md` is the technical contract and the README is the
tour. This document says what you see, what you can change, and what you
end up with on disk.

## What it is

sprite-workbench turns footage into a sprite sheet and an animation, one
step at a time, in your browser, with the result drawn on screen as you
change your mind. The same command-line tools that could do each step
blind do the work here too; the workbench adds the looking. A frame you
would have picked by guessing at a threshold you now pick by seeing the
runs. A background you would have keyed by trial and error you key while
watching the cutout, then fix by hand where the key was wrong. A sheet is
recomposed for every setting. An animation plays at the timings the file
will really have before anything is encoded.

Every Save writes the same files the command line would have written, in
the same place, under the same names, with the same manifests. The
workbench never invents its own output; it only lets you see before you
commit.

## The workflow at a glance

Five steps, in order. Each one hands its result to the next.

1. **extract** — get frames from a video, or open a folder that already
   holds them.
2. **pick** — thin the frames down to the ones worth keeping.
3. **edit** — remove the background and touch up the cutouts by hand.
4. **pack** — lay the cutouts out on one sprite sheet with an atlas.
5. **animate** — play the frames back with timing, loops and repeats, and
   write a gif, apng or webp.

You can stop after any step. The picks, the cutouts, the sheet and the
animation are each a finished, usable output on their own.

## Projects and the library

**One project per folder of frames.** The title bar shows the app mark,
the name, the folder that is open and a dark/light switch; the theme is
remembered between sessions. Under it, a strip of project tabs: one per
project you have opened, a `+` to start a new one, and a `library` button
at the far right. A project remembers which step it is on, so switching
tabs takes you back to where you left it. The first time a project is
opened every frame is measured, and a thin bar under the title bar counts
them up (`measuring frames · 120 / 340`) until the step appears; opening it
again is instant. Closing a tab with its `×` only
forgets the tab; nothing on disk is touched. A folder opened straight from
the command line shows as a tab named after the folder.

**The stepper** walks the five steps across the top of a project as
numbered circles joined by lines. The step you are on is filled. A step
that has left something on disk — frames extracted, picks saved, cutouts
saved — shows a tick instead of its number. The tick means evidence, not
position: a step earlier than the one you are on is only ticked if it was
actually done.

**The library** is a gallery of everything you have finished across all
projects: sprite sheets and animations, each a card with a thumbnail, a
kind badge, its name, the project it came from and a line of facts (size
and frame count for a sheet, rate and length for an animation). It can be
sorted by date saved, name, dimensions or file size, filtered by format,
and searched by project or file name. Clicking a card opens its details.
A card whose file has since been moved or deleted is marked `missing`.
Entries can be removed from the gallery; that, too, leaves the file alone.
Until you have saved a sheet or an animation the library says so and
points you at pack and animate.

**The settings**, behind the gear beside the library's search field, hold
what no single project owns: the **library folder**, the **default output
root**, and whether a browser tab opens when the command starts. The
library folder is where finished work is collected: once one is set,
every sheet and animation you save is copied into it — `sheets/` and
`anims/`, under `<project>-<name>` so two projects' saves cannot crowd
each other — and the library's own index lives there with them, as
`library.json`. Point the setting at an empty folder to start collecting;
point it at a library folder that travelled in from another machine and
what it already knows is kept, merged with yours. Clear the field and the
index moves back out; nothing is ever deleted either way. The folder and
`library.json` move together, and entries inside it are recorded relative
to it, so the whole library can be picked up and moved, or backed up, as
one thing. When a save's name is already taken in the library the save is
not refused — the project's own copy is written as usual and a note says
the library already has one.

**Empty states.** With no project open the page says `no folder open yet`
and offers to open one. With a project open but no frames in the folder,
it says that instead.

## Step 1 — extract

A new project starts here, in one of two modes.

**From video.** A folder browser: go up, step into subfolders, or paste a
path and press Enter. Directories and video files are listed. Pick a video
and three optional fields appear — a start time and an end time in
seconds, and a cap on how many frames to take — then `extract & open`
decodes the frames and opens the resulting folder as the project, under the
same bar: it slides while the video is decoded, counting the frames kept,
then fills while the new folder is measured. The
frames land in a `frames/<video name>/` folder beside the video unless you
asked for somewhere else, named so that they already sit in the right
order, with a manifest recording what was extracted.

**Open folder.** The same browser listing directories only. The folder you
stop in becomes the project; its images become the frames, in natural
order.

For a project that is already open, this step only shows where its frames
came from, how many are on disk, where its saves will land, and a way to
start another project.

Extracting into a folder that already holds files is refused, the same
way every write in the workbench is refused (see the rules at the end).

## Step 2 — pick

Footage gives you far more frames than an animation needs: long runs of
near-identical frames, the odd blurred one, a scene cut. Pick shows every
frame as a thumbnail and groups them into runs of frames that look the
same, so you can keep one per run instead of scrolling through hundreds.

**Each tile** carries a badge with its group number, the size of that
group and its sharpness, a tick when it is picked, and an `auto` mark on
the frame the workbench would keep from that run if you let it.

**The grouping knobs** rebuild the runs as you move them, without
re-reading the frames:

| knob              | what it decides                                                                           |
| ----------------- | ----------------------------------------------------------------------------------------- |
| `near-duplicates` | whether to group at all: end a run when the picture stops looking the same                |
| `t`               | how different two neighbours must be before a new run starts                              |
| `compare`         | what each frame is measured against: the last frame, the first of the run, or all of them |
| `keep`            | which frame of a run to suggest: the first, the middle or the sharpest                    |
| `scenes` / `cut`  | also end a run on a hard scene change, and how hard it must be                            |
| `size`            | thumbnail size                                                                            |

**Choosing.** Click a frame to pick it, shift-click to take a range from
the last click, arrows to move, space to pick, `l` or double-click to
enlarge a frame in a lightbox (arrows step through, space picks, escape
closes). `use suggestions` picks every `auto` frame in one go; `clear`
drops everything. Your selection is remembered for that folder, so
reloading the page does not lose it.

**Save** writes the picked frames into `picked/<name>/`, unchanged, with a
manifest that says the picks were made by hand and records the grouping
settings as the suggestions they were. The next steps switch to reading
these picks the moment the save lands.

## Step 3 — edit

The cutouts step. Two things happen here, in one workspace: the background
is removed with a colour key, and the result is touched up by hand at its
true pixels where the key missed or overreached.

**The workspace.** A rail of tools down the left; an options bar across
the top that changes with the tool; the frame in the middle on a
checkerboard, drawn at its own pixels; a properties panel on the right;
and a filmstrip of every frame along the bottom. Chips over the canvas
show which frame you are on, its size, and `batch · N frames` when a batch
is checked. A zoom box in the corner steps in and out or fits the frame to
the window.

**The tools**

| tool          | key | what it does                                                           |
| ------------- | --- | ---------------------------------------------------------------------- |
| hand          | `h` | drag to pan; the scroll wheel zooms; holding space pans under any tool |
| restore brush | `b` | paints the original pixels back where a key or a stroke took too much  |
| eraser        | `e` | paints transparency; holding alt restores instead                      |
| colour brush  | `c` | paints a colour of your choosing                                       |
| magic eraser  | `w` | click a region of one colour to erase it, within a tolerance           |

The three brushes share size (1 to 200, also `[` and `]`), hardness,
opacity and an option to let pen pressure drive them. The cursor shows the
brush at its real size on the frame.
The magic eraser's tolerance sets how alike a colour must be to go, and
`contiguous` limits it to the connected region or lets it reach the same
colour anywhere in the frame.

**Background removal** is an action, not a live setting. In the panel,
choose a mode: `auto` samples the background colour off the frame's own
border, as deep in as you say, or `colour key` takes a colour you name.
Set the tolerance, an edge feather in pixels, whether to despill the key
colour out of faded edge pixels, and whether to take every matching pixel
or only those reachable from the edge (so a white eye inside a red shape
survives by default). Then press `remove background`. The keyed frame
becomes the base you paint on, so brushwork sits on top of the key and the
key can be re-run without losing the strokes. `preview mask` shows what is
transparent as a flat tint, and `show frame` switches back.

**Batches.** Every tile in the filmstrip has a checkbox. With frames
checked, every stroke and every `remove background` applies to all of
them at once; frames of a different size are skipped. `select all` and
`clear` in the panel manage the batch, and the panel counts how many
frames are keyed so far. Uncheck to go back to editing one frame at a
time.

**History.** The panel lists what has been done to the frame — open frame,
remove background, eraser stroke, restore brush, colour brush, magic
eraser, reset frame — with the current step marked. Undo and redo are in
the options bar and on `ctrl+z` / `ctrl+shift+z`; clicking an earlier
entry jumps back to it. The list keeps the last forty steps. `reset
frame` throws all of it away and starts the frame over from the original.

**Moving between frames.** Click a filmstrip tile or use the left and
right arrows. A keyed frame's tile carries a tick, and a touched frame's
tile shows your edits, not the original.

**Save** writes every frame into `cutouts/<name>/`, one PNG per frame with
transparency. A frame you keyed and did nothing else to is exactly what
the command-line remover would have written under the same settings. A
frame you also painted on is that cutout with your strokes baked in. A
frame you never touched is carried over as it was, so the folder is
complete for pack and animate. There is no manifest, because the
command-line remover writes none. The save button reads `save & continue
to pack →`; once the save has landed it becomes `continue to pack →`,
since saving the same cutouts twice would only be refused.

## Step 4 — pack

The cutouts on one sheet, with an atlas that says where each one sits.
The sheet is recomposed for every setting you change, and an occupancy
bar under it shows how much of the sheet is actually sprite.

**The knobs**

| knob           | what it decides                                                            |
| -------------- | -------------------------------------------------------------------------- |
| `layout`       | a uniform grid, or shelf-packed by size                                    |
| `columns`      | grid columns; left empty, the sheet aims for near-square                   |
| `rows`         | grid rows; left empty, derived from the columns                            |
| `cell`         | force a cell size as WxH; left empty, the largest image sets it            |
| `max width`    | where a packed layout wraps                                                |
| `padding`      | pixels of gap between sprites                                              |
| `margin`       | pixels of border around the sheet                                          |
| `background`   | fill colour: none, a hex code, a colour name, or r,g,b with optional alpha |
| `power-of-two` | round the sheet up to a power of two                                       |
| `square`       | make the sheet square                                                      |
| `trim`         | crop each sprite's transparent border before packing                       |

Under the preview a line describes the result in words — `grid, 2×2 of
128×128 cells` or `packed` — with the occupancy as a percentage. When a
grid of several sprites leaves most of the sheet empty, the workbench
suggests the packed layout with trim on.

**Save** writes `sheets/<name>.png` and `sheets/<name>.json`, the sheet
and its atlas, exactly as the command-line packer writes them.

## Step 5 — animate

The frames played back as the animation they will become. Set the timing,
watch it run, then save the file.

**Timing.** Choose one of: frames per second, one duration in
milliseconds for every frame, or a list of per-frame durations spelled
out. Holds keep chosen frames on screen longer (the last frame, or a
range). `loop` is how many times to play, with zero meaning forever.
`reverse` plays backwards; `boomerang` appends the return leg for a
ping-pong loop.

**Size and look.** Scale by a factor or resize to an exact WxH, and pick
the resampling: nearest keeps pixel art crisp; bilinear, bicubic and
lanczos are there for smooth art. A background colour can be filled in
behind transparent frames. The format is gif, apng or webp, each with its
own extras: a palette size and dithering for gif, lossless or a quality
setting for webp.

**The player** runs at the timings the file will really store. A gif can
only hold hundredths of a second, so frames whose duration had to move are
counted and the total is shown as it will come out; the note points at
webp when exact timing matters. The header line says how many frames will
play, the total length and the output size.

**The sequence strip** under the player has one tile per played position,
so repeats, the reversed order and the boomerang's return leg are all
visible as the tiles they are. Click a tile to seek to it. Each tile has a
`−` and `+` that set how many times its source frame plays, and every copy
of a repeated frame shows the same `×N` badge and answers to the same
count.

**Save** is the only step that encodes. It writes `anims/<name>.gif`,
`anims/<name>.png` (for apng) or `anims/<name>.webp`, with a manifest
beside it, and the result appears in the library.

## What ends up on disk

Everything lands under one output root, `out/` unless you chose another,
named after the folder the project was opened from:

```
out/
  picked/<name>/      the kept frames, unchanged, plus manifest.json
  cutouts/<name>/     the same names, keyed to transparency; no manifest
  sheets/<name>.png   the sprite sheet
  sheets/<name>.json  its atlas
  anims/<name>.gif    the animation (.png for apng, .webp for webp)
  anims/<name>.json   its manifest
```

When the settings give the library a folder, each finished sheet and
animation is also copied into it — `sheets/<project>-<name>.png`,
`anims/<project>-<name>.<ext>`, atlas or manifest beside — together with
`library.json`, the index of what the library holds.

Each of these is written by the same tool that would have written it from
the command line, and is byte for byte what that tool writes. The only
exceptions are cutouts you painted on, which are the tool's output with
your strokes applied, and frames you never keyed, which are copied through
with transparency added so the folder stays whole. A tool that writes no
manifest gets none invented for it.

What the workbench itself remembers — your projects, your settings, the
library index while no library folder is set — lives in
`~/.sprite-workbench/`.

## Rules you will run into

- **Nothing is overwritten.** A save that would land on earlier output is
  refused, with a banner saying so, until the workbench is restarted with
  `--force`. Extracting into a non-empty folder is refused the same way.
  Every tool in the chain makes this refusal; the workbench inherits it.
- **The latest save wins.** Saving picks points edit, pack and animate at
  the picks. Saving cutouts points pack and animate at the cutouts. Picks
  or cutouts left by an earlier run are found when a project opens, so the
  later steps start from work already done rather than from the raw
  frames.
- **Frames are in natural order** everywhere: frame 2 before frame 10,
  the way a person sorts them, not a computer.
- **Previews never write.** Regrouping, keying a frame, recomposing a
  sheet and planning an animation all happen in memory. Only Save touches
  disk, and only through the tool's own writer.
- **The animation preview is honest.** It plays at the durations the file
  will hold, rounding included, never at the ones you asked for.
- **Nothing leaves the machine.** The workbench serves itself to your own
  browser on this computer only, loads nothing from the internet, and
  cannot be made to hand out a file it was not opened on.
- **Errors show.** A refused save, a bad setting or a failed write appears
  as a banner on the page, never as silence.
