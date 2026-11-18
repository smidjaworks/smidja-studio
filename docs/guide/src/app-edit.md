# Edit

Turn a frame set's frames into clean cutouts. You can paint, remove the background, resize, even out the character's height across the set, and place anchors. Edit writes a transparent picture per frame, and every save is a new version of the set (see [Build](app-build.md)), which the sheet and layers read.

Edit also opens on a single picture: **edit…** in an asset's viewer. There it has no filmstrip; a row over the picture turns, flips and crops it, **match size to…** brings its character to another picture's height, and **save as a new asset** or **replace this one…** keep it in your assets (see [Assets](app-assets.md)).

## Tools

Hand **h**, restore brush **b**, eraser **e**, colour brush **c**, magic wand **w**, lasso **l**, pencil **p**, colour picker **i**, anchors **a**, transform **t**. Hold **space** to pan. **[** and **]** change the brush size. **+** and **−** zoom, **0** fits the frame and **1** shows it at its real size. The options bar at the top changes with the tool.

- The **pencil** draws whole pixels, 1 to 4 wide. Right-drag erases.
- The **picker** also shows the nearby shades under the pointer as chips.
- A colour swatch (the pencil's, the colour brush's, recolour's) opens a picker with the frame's own colours, the last ones you picked and your **saved palettes**, kept for every game.
- The **transform** flips and turns. **Shift+H** flips across, **Shift+V** flips down, **Ctrl+[** and **Ctrl+]** turn by 90°; these keys work with any tool. Type an angle or drag round the frame to turn it freely, then press **Enter** to apply or **Esc** to cancel. A turn can grow the canvas or crop. Every frame of a set stays one size, so when one frame grows the others grow with it. A turn on several frames is one undo.
- The **wand** and **lasso** select pixels, as in Photoshop: **shift** adds and **alt** takes away. While a selection is held, every tool paints only inside it. **Del** erases the selection, **Esc** drops it.

## Layers

A strip beside the picture lists the set's layers: the source at the bottom, with paint layers and masks above it. You can add, duplicate (**Ctrl+J**), rename, reorder, hide, merge and delete them, and set opacity. **alt+click** an eye to show only that layer. The tools paint on the highlighted layer.

## Panel

The panel on the right is made of tabs in docks, as in Photoshop. Each dock shows one tab, so background and size can be open at the same time. Drag a tab to another dock, or between two docks to give it a dock of its own; right-click a tab (or press **shift+F10** on it) to move it without dragging. A dock folds to its tabs, the bar between two docks shares their height, and the whole panel folds to a column of icons. Tabs that do not fit wait behind **»**. Your layout is remembered.

A blue dot on **selection** means pixels are selected; an amber dot on **anchors** means this frame has none. Tabs that work on frames start with a row saying which: this frame, the checked ones or all of them.

- **background**: remove it with one of five methods (smooth, pixel, checker, outline, halo), shown as small pictures of the frame keyed each way. **Compare methods** shows them side by side, large.
- **selection**: select the edge band, the fringe a key leaves, or the outside ring, then erase, fill, recolour, darken or lighten it.
- **size**: resize to a preset or custom size, by pad, crop or stretch, from the centre or the feet, with a before and after. This makes a new set.
- **anchors**: a pivot, a hurtbox, a hitbox and up to 16 named points (hand, head, …) per frame. Boxes can be rectangles, ellipses, capsules, polygons or freehand: draw a loop, then simplify it or make it convex. **Ctrl+D** copies the previous frame's anchors.
- **frames**: every frame, cleaned or raw; check all, none or the uncleaned ones.
- **history**: the frame's steps with their times, or every step in the set; undo and redo.

## Colours

The **colours** tab recolours a set. It takes the whole panel while it is shown; **back to two docks** brings the other tabs back as they were. **Find the colours** reads every frame and gathers its colours into groups by hue: a robe, a skin, an outline. Click a group (its shades or its name) and choose the colour it becomes, or turn its hue, saturation and lightness; the shading is kept unless you switch it off. A render with thousands of colours works the same: its colours are gathered into shades first. The canvas shows the result as you go, and holding **O** shows the frame as it is. Rename, lock, join or split groups from their rows' ⋯ menu; a locked group never changes.

The tab's foot stays in sight and waits until a group is changed. **On this set** recolours every frame in place as one undo step. **Recolour · new set…** makes a new set named after the look and leaves the original alone. It can do the same to the other sets made from the same source, pack their sheets the way the originals were packed, and add the recoloured character to the catalog as a variant. A look you name is kept with the game and offered on those sets again.

## Size strip

A bar per frame shows the character's height against the median. **Normalise…** makes a new set with every frame at one height. Untick a frame to keep it as it is, for example a crouch. The target **a frame** takes one frame's own height: click a frame's number in the table to make it the reference, and the frames where the camera zoomed in go back to its size.

## Other

- Right-click the frame, an anchor or a filmstrip tile for quick actions. The frame's menu has a **transform** submenu, with **turn by…** for any angle and **on every frame…**.
- Zoom from 0.25× to 32×, with a pixel grid from 8×.
- The first press of **save** writes the cutouts as the set's next version; the second goes on to the sheet.
- After you pick again, edit works on the new picks. Your hand work is kept: work on a frame you still pick is laid on it again, and work on a frame you dropped comes back if you pick it again.
