# Animate

A saved sheet holds named animations (idle, run, attack), each with its own frames and timing, like Godot's SpriteFrames or Aseprite's tags. They are stored in the sheet's atlas, and the engine files are rewritten to include them.

## What you can do

- Add, duplicate, rename and remove animations. Unsaved changes are marked with a •. A new animation starts on every frame of the sheet, or, when other sets share the sheet, on this set's own frames.
- Click frames in the sheet strip to put them in or take them out. **+** and **-** repeat a frame.
- Play a stretch of frames more than once: shift-click two frames, right-click, and choose **play 3 – 6 more than once**. Set ×2, ×3, ×4 in the row under the strip, or type runs in the **runs** field (`3-6x3, 8x2`).
- Loop a stretch **until the game says** (a jump's hang): the player loops it until you press **play the end**. Saved, it becomes three animations, `jump_start`, `jump_loop` and `jump_end`, which the list shows as one; the game plays the loop and then the end when it moves on. Type it as `4-6x0`.
- Timing: fps or per-frame durations, holds (`last=400, 5-8=200`), loop count, reverse, boomerang.
- Check the loop seam by playing the join between the last frame and the first.
- Write a gif, apng or webp preview file of an animation.
- **+ flip of "run"** makes `run_left`: the same frames mirrored, left to right or up to down. It always plays at run's timing and changes when run does. The mirrored frames are added to the sheet, so every engine plays it as a normal animation.

Nothing works here until the sheet has been saved once. Animations play the saved sheet: when the frames are edited after it was saved, a note says so until the sheet is saved again.
