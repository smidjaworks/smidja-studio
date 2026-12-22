# Layers

The layers place attaches other sprites to an animation and shows how they move together: a sword in a hand, a hat on a head, a glow around a fist, a shadow under the feet. You come here when a character should carry or wear something that you have as a separate picture, and you want to see it follow the movement frame by frame before it goes into the game.

What you build here is a preview until you press **make a set of it…**. That draws every frame with its layers on into a new frame set, which then goes on a sheet like any other set.

## Before you start

The sets you have open are tabs at the top, the same ones edit shows; layers works on the open one. See [Build](app-build.md#tabs).

The layers place needs a saved sheet. Until the open set's sheet is saved, the page says that a scene is made on a sheet and offers **back to the sheet**. See [Sheet](app-pack.md). Where the app says *scene* around this place, it means what you build here.

Place a named point in [Edit](app-edit.md) first. A layer follows a **point** of the character, such as `hand`, that you placed with edit's anchors tool on the frames. Where the base has no such point, the page says so.

## The base

Everything is attached to the **base**: one of the sheet's animations, with its own frames and timing. Choose it in the header, under **on <sheet> ›**, which lists the sheet's animations. A flip is not in that list, and is not offered as a layer either: attach to the animation it mirrors.

The timing belongs to the base animation and cannot be changed here. **change it on the sheet →** takes you to where it is set (see [Animate](app-animate.md)). Only when the sheet has no animation yet is the base simply every frame of the sheet, and then you set its speed here. **make an animation on the sheet →** is the better way on from there.

The [Catalog](app-catalog.md) can bring you here directly: **open in the scene →** on a character's animation opens the right set with that animation as the base.

## Adding a layer

**+ layer** opens a drawer where you choose the layer's pictures. It has four tabs:

- **sheets**: an animation from any saved sheet. A layer made from one plays at its own timing.
- **assets**: renders and kept pictures from your assets. If you pick several, they become the frames of one layer, in the order you picked them.
- **frame sets**: another frame set. A strip of its frames lets you use only a stretch of them: click the first frame and **shift**-click the last.
- **file**: picture files from your disk.

**ride** in the drawer chooses the point of the base the layer follows. You can also drop picture files straight on the preview to add them as a layer. A base can carry up to 8 layers, and the animation with its layers on can be at most 96 positions long.

## The layers list

The list beside the preview shows every layer, and the base is a row in it too. The order of the rows is the order of drawing: a layer above the base stands in front of the character, a layer below it stands behind. Drag a row to move it, the base included.

- Double-click a name, or press **F2**, to rename a layer.
- The eye hides a layer. **alt**-click an eye to see that layer alone. The base's eye hides the base in the preview only, which helps when you want to look at a layer by itself.
- The lock keeps a layer from being moved when you drag on the preview or press the arrow keys.
- The slider at the foot sets the selected layer's opacity.
- Right-click a layer for its menu: rename, duplicate, **replace the picture…** (the layer keeps its point and its placements), **bring to the front**, **send behind the base**, show only this, and remove.

A layer whose frame set has been removed stays in the list, marked *its set is gone*, until you give it another picture or remove it.

Every change you make in this place can be undone: **Ctrl+Z** takes the last one back and **Ctrl+Shift+Z** does it again.

![the layers place with a shadow under a dance: the layers list on the left with the base and the shadow, the preview in the middle with the row that plays it, and on the right the selected shadow's settings, its size, softness, look and place](../figures/place-layers.png)

## Where a layer sits

Select a layer, and the panel beside the preview shows how it is attached. Two points decide where it sits. **to point** is the point on the base that the layer rides, such as the hand. **its grip** is the point of the layer that is put there: the pivot of the layer's own frames, or a named point of its own, such as the hilt of a sword. On every frame, the grip is placed on the point, so the layer follows the movement without any work from you.

**no point** says what the layer does on a frame where the base has no such point. With **stay** it stays where it was on the frame before. With **work out** its place is worked out from the frames around that do have the point. With **hide** it is not drawn on that frame.

Where the point alone is not enough, adjust by hand. The switch at the end of the row under the preview says what a drag on the preview does: **move** shifts the selected layer on the frame shown, **turn** rotates it about its grip. The arrow keys nudge it by a pixel, or by 5 with **shift**. **show the point** in the same row draws the point the layer rides.

An adjustment applies as far as **apply to** says: **this frame**, **from here** on, or **all frames**. So you can turn a sword a little for the whole animation and then correct just the two frames of the swing. **Del** removes the adjustment on the frame shown, and the layer follows the point again. **Ctrl+D** copies the previous frame's placement.

A layer can also change sides for a single frame. The panel has a choice of in front or behind for the frame shown, for a sword that passes behind the body in the middle of a swing.

Two more settings sit with these. **flip** mirrors the layer, for a sword drawn facing the other way. **between keys** says how the layer gets from one frame you placed by hand to the next: **hold** keeps each placement until the next one, **linear** moves it there in even steps, and **ease** starts and ends the move gently.

## How a layer's frames play

A layer with more than one frame is a small animation of its own, and **mode** says how its frames line up with the base:

- **own timing**: it plays at its own speed against the base's. This is for a layer taken from a sheet animation.
- **runs**: it cycles on its own beside the base, and the whole animation is as long as the two take to line up again.
- **fit**: its frames are spread over the length of the base.
- **once**: it plays once, starting from a position you choose, and then rests. You choose what shows before and after: its first frame, its last frame, or nothing.
- **pin**: you name the frame it shows at each position.

Own timing and runs add two fields. **speed** makes the layer's frames go by faster or slower against the base, and **starts at** is the frame of its own it begins on.

A layer with a single picture needs none of this.

## How a layer looks

Under **look**, **blend** says how the layer is laid over what is under it. **normal** covers it. **add** adds the layer's light to what is under it, for a glow, a spark or fire. **multiply** darkens what is under it, for a shade or a stain. **opacity %** is how much of the layer shows, and like a placement it can be set for this frame, from here on, or for all frames, so a glow can fade in.

## A shadow

**+ shadow** draws a soft shadow under the character's feet. It needs no picture. You set its **size %** against the character and its **softness px**, which is how far its edge is blurred. The shadow stays on the ground: with **shrink as the pivot rises** on, it gets smaller when the character jumps, as a real shadow would. A base has one shadow.

## Playing it

The row under the preview plays the animation with its layers: a frame back, play or pause (**space** does the same), a frame on, and a counter. It is greyed until there are two frames to play. The rest of the row is the same as on the sheet's animations: **speed** (only how fast it plays here), **zoom**, **onion skin** (the frame before, faint, under the current one), **pixel grid** and what is **behind** the picture, a checker, dark or light.

Under the preview, **what plays** draws the animation as it runs, as on the sheet: each frame as wide as it lasts, or the pictures in the order they play. Drag or click to go to a moment. A frame that is held longer has a coloured foot.

The timeline under it has a column for every frame, with rows for the base's frame, how long it plays, the layer's frame, whether you moved the layer there, and whether the layer is in front or behind.

### Holding a frame

To make a frame last longer, go to it and type its milliseconds in **position 3 plays**, or press **×2** or **h** to double it. **shift+h** lets it go. A hold made here counts only in the layers place. The sheet's animation keeps its own timing.

### The loop seam

When the animation with its layers jumps visibly where the loop starts again, a card shows the two frames. **show the seam** goes there, and **it is fine** puts the card away.

## Making a set of it

**make a set of it…** asks for a name and then draws every frame, the base with its layers on, into a new frame set. The new set opens in edit, and from there it goes on a sheet like any other. The original set and its sheet are not changed.

The new set is plain frames. It carries no timing, so you make its animations on its own sheet.

## Keys

| Key                  | What it does                                       |
| -------------------- | -------------------------------------------------- |
| **space**            | play or pause                                      |
| arrows               | nudge the selected layer by a pixel                |
| **shift** + arrows   | nudge it by 5 pixels                               |
| **Del**              | let the layer follow its point again on this frame |
| **Ctrl+D**           | copy the previous frame's placement                |
| **F2**               | rename the layer                                   |
| **Ctrl+J**           | duplicate the layer                                |
| **alt+↑**, **alt+↓** | move the focused row in the layers list            |
| **alt**-click an eye | show that layer alone                              |
| **h**, **shift+h**   | hold the frame twice as long, let the hold go      |
| **}**                | bring the layer to the front                       |
| **Ctrl+Z**           | undo the last change                               |
| **Ctrl+Shift+Z**     | redo it                                            |

Most of these keys can be changed in settings › **keys** (see [Shell](app-shell.md#keys)).
