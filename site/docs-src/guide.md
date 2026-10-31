# Guide

A game is a folder: open one from **+ open** in the title bar, or from the landing page. These four runs follow one character, Sii, through a new game: from a prompt, to a walk, to a sheet, to the catalog. Each run carries on where the one before it stopped. Each is a short video; a step plays it from there.

## Make the character

![Run 1, 67 seconds; the render is sped up](../assets/guide/make-the-character.mp4)

1. `0:00` **Choose a pipeline.** A new game opens on generate with the pipeline chooser. Pick an image workflow; it says whether your ComfyUI has what it needs. See [Generate](app-generate.md).
2. `0:06` **Describe her once.** Write the character as the anchor, say what the variations may change (here only her eyes), and how many. The LLM writes them. See [Prompts](app-prompts.md).
3. `0:13` **One size and seed.** On render, set the size and a fixed seed, so the two differ only where the prompts do. **Edit optional parameters** opens the workflow's own settings, the negative prompt among them.
4. `0:30` **Render.** Each prompt renders through ComfyUI, and each picture shows up as it finishes.
5. `0:59` **See them.** Both wait for review in the assets, with the seed that made them.

## Make her walk

![Run 2, 66 seconds; the clip render is sped up](../assets/guide/make-her-walk.mp4)

1. `0:00` **A tab for the clip.** **+ new tab** opens a picture-to-video pipeline beside the first, in the same game.
2. `0:07` **Start from a render.** Choose her picture as the clip's first frame and say what moves: here, a side-on walk as in a platformer. The LLM writes the clip prompt from the prompt that made the picture.
3. `0:15` **Render the clip.** One clip, a few seconds long.
4. `0:31` **Build sprites from it.** Open the clip in the assets and import its frames as a frame set. See [Assets](app-assets.md).
5. `0:39` **Let pick choose.** Pick groups the frames into runs and keeps one of each. A smooth clip makes long runs; finer runs (a lower **t**, measured against each run's first frame) keep a frame every few steps of the walk. See [Pick](app-pick.md).
6. `0:54` **Drop what is not the walk.** Click a picked frame to unpick it: here her front pose and the turn. The tray plays the picks as a loop.

## Sheet and animation

![Run 3, 52 seconds](../assets/guide/sheet-and-animation.mp4)

1. `0:00` **Pick more of it.** The same runs, finer still, keep 37 frames of the walk.
2. `0:08` **Cut them out.** Save the picks, select every frame on edit and remove the background. For pixel art, **halo** with the **pixel grid** (under **more**) keys hard on the art's own grid and leaves no pale rim. The cut frames are a new set; the old one stays. See [Edit](app-edit.md).
3. `0:22` **Save the sheet.** The frames are packed into a sprite sheet and its atlas. See [Sheet](app-pack.md).
4. `0:30` **Name the animation.** Call it walk, set its speed, and save it to the sheet. See [Animate](app-animate.md).
5. `0:40` **Write a gif.** A preview file of the animation, next to the sheet.

## Into the catalog

![Run 4, 46 seconds](../assets/guide/into-the-catalog.mp4)

1. `0:00` **Make her a character.** Select her renders in the assets and add them to the catalog under her name and role; one is the portrait, the rest references. See [Catalog](app-catalog.md).
2. `0:16` **Give her the walk.** From the sheet, add it to the catalog as Sii's walk.
3. `0:32` **See her walk.** The catalog's reel plays every animation she has.
