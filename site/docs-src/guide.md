# Guide

A game is a folder: open one from **+ open** in the title bar, or from the landing page. Then pick a way in. Each run is a short video; a step plays it from there.

## From a prompt to a sprite sheet

![The whole run, 65 seconds; the render is sped up](../assets/guide/prompt-to-sheet.mp4)

1. `0:00` **Choose a pipeline.** A new game opens on generate with the pipeline chooser. Pick a ComfyUI workflow; it says whether your ComfyUI has what it needs. See [Generate](app-generate.md).
2. `0:06` **Write the prompts.** Describe the character in a line, set how many, and the LLM writes the variations. Edit or cull them, then save. See [Prompts](app-prompts.md).
3. `0:11` **Render.** Every prompt renders through ComfyUI, and each picture shows up as it finishes.
4. `0:46` **Keep the good ones.** In the gallery, select the renders worth keeping and build sprites from them: they become a frame set on pick. See [Gallery](app-gallery.md).
5. `0:58` **Save the sheet.** The frames are packed into a sprite sheet and its atlas. See [Sheet](app-pack.md).

## From a clip to an animation

![The whole run, 35 seconds](../assets/guide/clip-to-animation.mp4)

1. `0:00` **Import the clip.** On pick, **from a video** decodes it into a frame set. Set how many frames to take. See [Pick](app-pick.md).
2. `0:04` **Pick frames.** Suggestions come ready; click a frame to change them, then save the picks.
3. `0:11` **Cut them out.** On edit, select all frames and remove the background. The pixel method keeps hard edges. See [Edit](app-edit.md).
4. `0:17` **Save the sheet.** The frames are packed into a sprite sheet and its atlas. See [Sheet](app-pack.md).
5. `0:24` **Animate.** Name an animation, save it to the sheet, and write a gif of it. See [Animate](app-animate.md).
