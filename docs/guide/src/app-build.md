# Build

Edit, sheet and layers are places of their own on the rail. They work on one frame set at a time: a folder of frames plus a record of where each one came from. Picking the frames is **pick frames…** on a clip in the assets (its ⋯ menu, or its player, for the range you set): the clip's frames open in a dialog, you pick, name the set and **make** it, and edit opens on it. **Cancel** leaves nothing behind. A clip you made a set from before offers **a new version of** that set instead. **Every frame as a set…** takes the clip as it is. On edit, **this set ▾ › pick again…** picks again from the set's frames.

Every pick and every edit save is a new **version** of the set (v1 is the set as it came, then v2, v3, …), kept. The **version** select beside the set's own, at the top of edit and layers, lists them newest first, each with its first frame and what made it; choosing an older one makes it the current again (a new version on top, nothing lost). The frame set viewer and the set opened in the assets have the same select, and there it only plays the version until you **make v<n> the current**. The sheet place opens a **sheet** by name: the set's own, or one of its own started with **+ new sheet from <set>…**.

## The set bar

A bar above every frame place (edit, sheet and layers):

- Choose the open set. A set made from another can open its source.
- **+ import…** makes a set from a folder of images, a video (with a range and a frame limit) or your renders. When the name you give is taken, **if the name is taken** offers **add to it**, **replace it** or **new name**, as everywhere a set is made (build sprites, a clip's pick frames, a mirrored copy, an edit's results). Choosing replace on a set that already has versions, cutouts or hand work in edit counts, under the choice, what goes with the old frames; its saved sheet and layers stay, still made of the old frames, until you pack again.
- **this set ▾**: what the set can become first, in the words its tile in frame sets uses (edit with a pipeline, a mirrored copy, make moves from its first frame), then duplicate, manage sets, remove. Edit with a pipeline closes when its renders start; the jobs pill's **make the set…** opens it on the results. On edit it also offers character size and recolour (which shows the colours tab; see [Edit](app-edit.md)); on the sheet, add to catalog.
- A chip offers to add kept renders that aren't in the set yet.
- **replace without asking**: when off, a save that would overwrite something asks first.

With no set yet, the page offers the same three ways to start: a folder, a video or renders.

## Edit with a pipeline

Run frames of the set through a pipeline that takes a picture (an image-edit one, such as Qwen-Image edit) with an instruction, such as "seen from behind" or "recolour". Do one frame with a few seeds and pick the best (tick it; a click enlarges a result, **compare N…** lays them side by side), or every frame with one seed so they stay alike. **make <name>** builds a new set from the results; the original set is not changed.
