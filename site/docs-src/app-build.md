# Build

The build steps (pick, edit, sheet, scene) make up the place the rail calls *compose*. They work on one frame set at a time: a folder of frames plus a record of where each one came from.

## The set bar

A bar above every build step:

- Choose the open set. A set made from another can open its source.
- **+ import…** makes a set from a folder of images, a video (with a range and a frame limit) or your renders. Replacing a set that already has picks, cutouts or hand work in edit asks first and counts what goes with the old frames; its saved sheet and scenes stay, still made of the old frames, until you pack again.
- **this set ▾**: what the set can become first, in the words its tile in frame sets uses (edit with a pipeline, a mirrored copy, make moves from its first frame), then duplicate, manage sets, remove. Edit with a pipeline closes when its renders start; the jobs pill's **make the set…** opens it on the results. On edit it also offers character size and recolour (which shows the colours tab; see [Edit](app-edit.md)); on the sheet, add to catalog.
- A chip offers to add kept renders that aren't in the set yet.
- **replace without asking**: when off, a save that would overwrite something asks first.

With no set yet, the page offers the same three ways to start: a folder, a video or renders.

## Edit with a pipeline

Run frames of the set through a pipeline that takes a picture (an image-edit one, such as Qwen-Image edit) with an instruction, such as "seen from behind" or "recolour". Do one frame with a few seeds and pick the best (tick it; a click enlarges a result, **compare N…** lays them side by side), or every frame with one seed so they stay alike. **make <name>** builds a new set from the results; the original set is not changed.
