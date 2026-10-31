# Edit

Turn the picked frames into clean cutouts. You can paint, remove the background, resize, even out the character's height across the set, and place anchors. Edit writes one transparent PNG per frame to `cutouts/<set>/`, which the sheet and scene steps use.

## Tools

Hand **h**, restore brush **b**, eraser **e**, colour brush **c**, magic wand **w**, lasso **l**, pencil **p**, colour picker **i**, anchors **a**, transform **t**. Hold **space** to pan. **[** and **]** change the brush size. The options bar at the top changes with the tool.

- The **pencil** draws whole pixels, 1 to 4 wide. Right-drag erases.
- The **picker** also shows the nearby shades under the pointer as chips.
- The **transform** flips and turns. **Shift+H** flips across, **Shift+V** flips down, **Ctrl+[** and **Ctrl+]** turn by 90°; these keys work with any tool. Type an angle or drag round the frame to turn it freely, then press **Enter** to apply or **Esc** to cancel. A turn can grow the canvas or crop. Every frame of a set stays one size, so when one frame grows the others grow with it. A turn on several frames is one undo.
- The **wand** and **lasso** select pixels, as in Photoshop: **shift** adds and **alt** takes away. While a selection is held, every tool paints only inside it. **Del** erases the selection, **Esc** drops it.

## Layers

A strip beside the picture lists the set's layers: the source at the bottom, with paint layers and masks above it. You can add, rename, reorder, hide, merge and delete them, and set opacity. The tools paint on the highlighted layer.

## Panel

- **background**: remove it with one of five methods (smooth, pixel, checker, outline, halo), on this frame or the checked ones. **Compare methods** shows the frame keyed every way side by side.
- **selection**: select the edge band, the fringe a key leaves, or the outside ring, then erase, fill, recolour, darken or lighten it.
- **size**: resize to a preset or custom size, by pad, crop or stretch. This makes a new set.
- **anchors**: a pivot, a hurtbox, a hitbox and up to 16 named points (hand, head, …) per frame. Boxes can be rectangles, ellipses, capsules or polygons. **Ctrl+D** copies the previous frame's anchors.
- **frames** and **history**: which frames are checked, and the frame's strokes.

## Size strip

A bar per frame shows the character's height against the median. **Normalise…** makes a new set with every frame at one height. Untick a frame to keep it as it is, for example a crouch.

## Other

- Right-click the frame, an anchor or a filmstrip tile for quick actions. The frame's menu has a **transform** submenu, with **turn by…** for any angle and **on every frame…**.
- Zoom from 0.25× to 32×, with a pixel grid from 8×.
- The first press of **save** writes the cutouts; the second goes on to the next step.
