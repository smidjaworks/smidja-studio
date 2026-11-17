# Sheet

Pack the set's frames into a sprite sheet and atlas, using the same packer as the [`pack-sprites`](tool-sprite-packer.md) tool. The preview updates as you change settings. Saving writes the sheet picture and its atlas, named after the set.

After a save, the message says where the sheet went and, when catalog slots built from this set were waiting for a sheet, that they now show it. Its button leads on: **assign to catalog…** for a sheet no slot uses yet, otherwise **make an animation →**.

## Sets on this sheet

Other frame sets can join the sheet, so one character's idle, run and attack share one atlas and one Godot file. **+ add a set** picks one; each set brings an animation named in its row (its own name when left empty), and its frames are tinted on the preview. Drag a row by its grip (or **alt+↑** / **alt+↓**) to put the sets in another order, the open set's too; the sheet packs their frames in that order. Saving gives every set the sheet has no animation for one that plays its frames in order; an animation already made keeps its timing and moves with its set. The sets come back when the sheet is opened again. Frame data is written only for a sheet of one set.

A single picture can join too, a fireball or an icon: **+ add › a picture…** picks one from your renders, the assets or disk, or drop a picture file on the list. It is copied into the game, so the sheet finds it again later, and gets a row of its own with one frame and an animation named after the file.

## Frame order

On the **sheet** preview, drag a frame's cell onto another to put it before that one (or press **alt+←** / **alt+→** on a focused cell). A frame moves within its own set. The files keep their names; the order is kept with the sheet, and saving moves every animation along so it still plays the same pictures. **back to file order** undoes it. The **×** on a cell (or **delete** on a focused one) takes that frame off the sheet; it stays in its frame set, and **bring back** puts every frame taken off back on.

## Settings

- **Layout**: a grid (columns, rows, cell size) or packed (max width, power of two, square). Padding, margin, background, trim.
- **Cell**: pick a size the frames suggest (their own, square, a power of two, or with room to spare), or **a size of mine…** to type one. A cell must fit every frame; frames sit in its middle.
- **Pixel snap**: snap to the art's pixel grid, share a palette of up to N colours, optionally scale back up. A before/after preview shows the result.
- **Exports**: Godot `.tres`, Aseprite `.aseprite.json`, Unity `.png.meta`, written beside the sheet.
- **Frame data**: writes each frame's pivot, boxes and points (set in edit) into the atlas. It can't be combined with pixel snap.

## Preview

- **sheet**: the packed sheet and how much of it is used. A grid sheet shows its cells, numbered.
- **play**: the sheet played through the atlas, so a wrong order or a misplaced frame shows before saving. The controls under it step a frame back, play or pause, and step a frame on.
- **data**: where each frame sits, with its pivot and points.
- **animations**: the sheet's named animations. See [Animate](app-animate.md).
