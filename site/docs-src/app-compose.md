# Scene

The last step of the rail's compose place. Attach sprites to one of the sheet's animations (a sword on a hand) and see how they move together. The base is a sheet animation with its own frames and timing. Each layer rides a point placed in edit's anchors tool.

## What you can do

- Pick the base animation from the sheet.
- Play it with the row under the preview (**space** plays and pauses); it is greyed until there are two frames to play. The row is the sheet's own: **speed**, **zoom**, **onion skin** (the frame before, faint, under this one), **pixel grid** and what is **behind**, then **move** or **turn** for a drag on the preview.
- Add up to 8 layers from another sheet's animations, renders and kept pictures from the assets, a frame set, or a file. You can also drop a picture on the preview.
- The layers list works like edit's: the base is a row too. Drag a layer above the base to put it in front, below to put it behind. Double-click a name (or press **F2**) to rename it.
- The eye hides a layer; **alt+click** it to see that layer alone. The base's eye hides it in the preview only. The lock keeps a layer from moving when you drag on the preview.
- Right-click a layer to rename, duplicate, replace its picture, bring it to the front, send it behind the base or remove it.
- For each layer, choose the point it rides and its own grip point, and how its frames play against the base: **own timing**, **runs**, **fit**, **once** or **pin**.
- **move** and **turn** a layer on the frame shown. Arrow keys nudge it (**shift** for 5 px); **Del** lets it follow the point again and **Ctrl+D** copies the previous frame's placement. Apply the change to this frame, from here on, or all frames.
- Lay a layer on by **add** (a glow or a spark adds its light) or **multiply** (a shade darkens), at an opacity you can change frame by frame.
- **+ shadow** draws a soft shadow under the feet: no picture needed. Set its size and softness; it shrinks when the character jumps.
- **What plays**, as on the sheet: each frame as wide as it lasts, or the pictures in the order they play; drag or click to go there. A frame held longer has a coloured foot.
- The timeline under it shows every frame: base frame, duration, layer frame, keys, and whether the layer is in front or behind.
- Hold a frame longer: type its milliseconds in **position 3 plays**, or **×2** or **h** doubles it, **shift+h** releases it. Only the scene plays it longer; the sheet's animation keeps its timing.
- When the loop jumps where it starts again, a card shows the two frames, with **show the seam** and **it is fine**.
- The preview file's settings, as on the sheet: format, scale, size, resampling, background, a gif's colours and dither, a webp's quality.

The catalog's **open in scene** opens the right set here with its animation as the base. The scene step needs a saved sheet.

**save composed animation** writes the animation beside the sheet and keeps a copy in the assets. The message after it offers **add to catalog as a scene…**: pick a character or asset and a new or existing scene, and the catalog plays it there. Opened from a scene's **open in scene**, it offers to update that scene.
