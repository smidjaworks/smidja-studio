# Animate

A saved sheet holds named animations (idle, run, attack), each with its own frames and timing, like Godot's SpriteFrames or Aseprite's tags. They are stored in the sheet's atlas, and the engine files are rewritten to include them.

## What you can do

- Add, duplicate, rename and remove animations. Unsaved changes are marked with a •.
- Click frames in the sheet strip to put them in or take them out. **+** and **-** repeat a frame.
- Timing: fps or per-frame durations, holds (`last=400, 5-8=200`), loop count, reverse, boomerang.
- Check the loop seam by playing the join between the last frame and the first.
- Write a gif, apng or webp preview file of an animation.
- **+ flip of "run"** makes `run_left`: the same frames mirrored, left to right or up to down. It always plays at run's timing and changes when run does. The mirrored frames are added to the sheet, so every engine plays it as a normal animation.

Nothing works here until the sheet has been saved once.
