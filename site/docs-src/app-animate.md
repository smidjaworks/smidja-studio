# Animate

A saved sheet holds named animations (idle, run, attack), each with its own frames and timing, like Godot's SpriteFrames or Aseprite's tags. They are stored in the sheet's atlas, and the engine files are rewritten to include them.

## What you can do

- Add, duplicate, rename and remove animations. Unsaved changes are marked with a • and survive a reload of the page; they are gone when the app's tab is closed. A new animation starts on every frame of the sheet, or, when other sets share the sheet, on this set's own frames.
- Drag an animation by its grip to put the list in another order (or **alt+↑** / **alt+↓** on the focused one). The order is saved in the sheet.
- The switch over the sheet strip says what a click does. On **frames**, click frames to put them in or take them out; **+** and **-** repeat a frame. Drag a frame (or press **alt+←** / **alt+→** on it) to play the frames in another order than the sheet's; the line under the strip says the order.
- Play a stretch of frames more than once: on **runs**, click the first frame and then the last (or, on frames, shift-click them, right-click, and choose **play 3 – 6 more than once**). Set ×2, ×3, ×4 in the row under the strip, or type runs in the **runs** field (`3-6x3, 8x2`). On runs, click a run's outline to pick it again; **take the run off** in its row removes it, and **Esc** lets go.
- Loop a stretch **until the game says** (a jump's hang): the player loops it until you press **play the end**. Saved, it becomes three animations, `jump_start`, `jump_loop` and `jump_end`, which the list shows as one; the game plays the loop and then the end when it moves on. Type it as `4-6x0`.
- Timing: fps or per-frame durations, holds (`last=400, 5-8=200`), loop count, reverse, boomerang.
- Play it with the row under the picture: a frame back, play or pause (**space**), a frame on, and the frame it is on. The same row sets the **speed** (½×, 1×, 2×: only how fast it plays here), the **zoom**, the **onion skin** (the frame before, faint, under this one), the **pixel grid** and what is **behind** it: a checker, dark or light. The scene has the same row.
- See what plays under the player: a **timeline**, each frame as wide as it lasts, with runs tinted and labelled, or the **pictures** in the order they play, each pass of a run in its own group. Drag the playhead or click anywhere to go there; on runs, clicking a run's part picks that run. The numbers played and the total time are written under it.
- Hold the frame on show longer: type its milliseconds in **position 5 plays**, or press **×2** or **h** to double it, **shift+h** to let it go. It is written into the holds field (`5=160`).
- Check the loop seam by playing the join between the last frame and the first.
- Write a gif, apng or webp preview file of an animation.
- **+ flip of "run"** makes `run_left`: the same frames mirrored, left to right or up to down. It always plays at run's timing and changes when run does. The mirrored frames are added to the sheet, so every engine plays it as a normal animation.

Nothing works here until the sheet has been saved once. Animations play the saved sheet: when the frames are edited after it was saved, a note says so until the sheet is saved again.
