# Pick

Choose which frames of a set to keep. The page opens with suggested picks that group near-duplicate frames and keep one of each run. It uses the same method as the [`pick-frames`](tool-frame-picker.md) tool.

## What you can do

- Change the grouping settings (threshold, what to compare against, scene cuts, which frame of a run to keep). The suggestions follow until you change a pick by hand, and the settings are remembered for the next visit.
- Click or press **space** to pick a frame, **shift**-click for a range, **l** or double-click to enlarge, **Ctrl+Z** to undo.
- Right-click a frame for **make from this picture**: a variant, edit with a pipeline, change view, make moves and recolour, as on any picture in the [Assets](app-assets.md). The frame is kept in the assets when a make starts from it.
- The tray at the bottom plays your picks as a loop and holds the save button. Click a pick there to find it in the grid; **x** unpicks it.
- **Size check**: flags picks where the character is taller or shorter than the rest, and can resize them on save.
- **Likeness check**: the LLM looks at 3 to 32 frames and flags any that don't show the same character. For each one, keep it or unpick it.

Saving writes the picks as a smaller set that edit and the sheet step use next.

If the set already has cutouts and you save other picks, the cutouts are behind them. Edit and the sheet step say so in a band under the set bar: until you press **cut out again** the sheet packs the picks as they are. Your hand work in edit is kept: work on a frame you still pick goes into the new cutouts, and work on a frame you dropped comes back if you pick it again.
