# Guide

The workbench needs a running ComfyUI, which renders, and an LLM that speaks the OpenAI API (a local server such as ollama or LM Studio, or a cloud provider), which writes. The first run sets both up. Start the workbench with the Windows setup, or from its source as the [overview](index.md#install) shows.

A game is a folder: open one from **+ open**, under the title bar with the game tabs, or from the landing page. The Sii runs follow one character through a new game, each carrying on where the one before it stopped. *Before you start* and *a board for a cast* each open a new, empty game; *on the edit page* opens a copy of Sii's. A step plays its run's video from there.

## Set up

### Before you start

![Run 0, 42 seconds: settings for ComfyUI and the LLM, and the pipelines generate finds](../media/before-you-start.mp4)

1. `0:00` `→ settings` **Settings and ComfyUI.** The gear in the title bar opens settings, a page over the whole window with its sections in a side list. The first time it opens on **connections**: ComfyUI and the LLM, each with how it stands, and **test all** to try them at once. Under **ComfyUI**, give the address ComfyUI serves on (`http://127.0.0.1:8188` when it runs on this machine) and press **test**. The **workflow folder** holds the pipelines imported for every game (**everywhere**). See [Shell](app-shell.md).
2. `0:12` `→ settings` **The LLM.** Under **LLM**, pick a provider: its address and a model fill in. Local needs no key; for a cloud provider press **store key**, and the key goes to the OS keyring, one per provider, never into the settings file. **Custom** takes any address that speaks the OpenAI API.
3. `0:22` `→ settings` **Test it, then go back.** **test** sends the model one short request with what the form holds, and says how long it took, or why it failed. Each change is kept as you make it; **← back** (it names the place under settings), the gear again or Escape leaves settings.
4. `0:29` **Is ComfyUI there?** The **ComfyUI** mark in the title bar is green while ComfyUI answers and red while it does not. Click it to check again or to change the host.
5. `0:35` `→ generate` **Pipelines.** A pipeline is a ComfyUI workflow saved with **Save (API Format)**. Generate lists the ones it found: a game's own, the workflow folder's (**everywhere**) and the bundled ones marked **starter**, each marked when it needs a model or a node your ComfyUI does not have. Import your own under **manage pipelines…**, into this game or everywhere. See [Generate](app-generate.md).

## Sii, one character through a game

### Start on the board

![Run 1, 29 seconds; the model's answers are sped up](../media/start-on-the-board.mp4)

1. `0:00` `→ board` **An empty board.** A new game opens on the board, the place for its ideas before anything is made. **Talk to the board…** opens the chat. See [Board](app-board.md).
2. `0:05` `→ board` **Say what the game is about.** One line about the character; the board's model writes notes and reads a palette out of it, and puts them in a group.
3. `0:13` `→ board` **Look at what it made.** Close the chat and fit the board: the notes and the swatch are things like any you add by hand.
4. `0:20` `→ board` **Prompts from the group.** Right-click the group, **prompts…**: the model writes prompts from what the group says, for an image pipeline, and opens them in generate.

### Make the character

![Run 2, 53 seconds; the writer and the render are sped up](../media/make-the-character.mp4)

1. `0:00` `→ generate` **A first sketch.** The board's prompts wait in a generate tab. They are a start; a character you mean to keep wants one exact description. See [Generate](app-generate.md).
2. `0:08` `→ generate` **Describe her once.** Write the character as the anchor, say what the variations may change (here only her eyes), and how many. **Replace all** swaps the board's prompts for the two the LLM writes. See [Prompts](app-prompts.md).
3. `0:15` `→ generate` **One size and seed.** On render, set the size and a fixed seed, so the two differ only where the prompts do. **Optional parameters** holds the workflow's own settings, the negative prompt among them.
4. `0:23` `→ generate` **Render.** Each prompt renders through ComfyUI, and each picture shows up as it finishes.
5. `0:42` `→ assets` **Keep one.** Both wait for review in the assets, with the seed that made them. Select the one she will be and press **K**. See [Assets](app-assets.md).

### More of the board

![Run 3, 55 seconds; the model's answers are sped up](../media/more-of-the-board.mp4)

1. `0:00` `→ board` **Put her on the board.** **Pictures…** in the dock offers the game's renders and its assets. The picture lands in free space; drag it where it belongs.
2. `0:15` `→ board` **Ask about what is selected.** With the picture selected, the chat reads it as "this": here it reads the picture's colours into a swatch beside it.
3. `0:26` `→ board` **Ask first.** With **ask first** on, the model only proposes: a page, a note and a relation here. Nothing changes until you apply what you ticked.
4. `0:39` `→ board` **Find things.** Everything on the board is in the list beside it. **find on the board** narrows the list. A click on a row selects the thing and brings it into view; a double-click on a picture or a group renames it.

### Make her walk

![Run 4, 71 seconds; the clip render is sped up](../media/make-her-walk.mp4)

1. `0:00` `→ generate` **A tab for the clip.** **+ new tab** opens a picture-to-video pipeline beside the others, in the same game.
2. `0:07` `→ generate` **Start from a render.** Choose her picture as the clip's first frame and say what moves: here, a side-on walk as in a platformer. The LLM writes the clip prompt from the prompt that made the picture.
3. `0:15` `→ generate` **Render the clip.** One clip, a few seconds long.
4. `0:33` `→ assets` **Build sprites from it.** Open the clip in the assets and choose **pick frames…**: its frames become a frame set to pick from.
5. `0:41` `→ edit` **Let pick choose.** Pick groups the frames into runs and keeps one of each. A smooth clip makes long runs; finer runs (a lower **t**, measured against each run's first frame) keep a frame every few steps of the walk. See [Pick](app-pick.md).
6. `0:59` `→ edit` **Drop what is not the walk.** Click a picked frame to unpick it: here her front pose and the turn. The tray plays the picks as a loop.

### Sheet and animation

![Run 5, 44 seconds](../media/sheet-and-animation.mp4)

1. `0:00` `→ edit` **Cut them out.** Save the picks; on edit, the background tab removes the background from all of them. For pixel art, **halo** with the **pixel grid** (under **more**) keys hard on the art's own grid and leaves no pale rim. The cut frames are a new set; the old one stays. See [Edit](app-edit.md).
2. `0:18` `→ sheet` **Save the sheet.** The frames are packed into a sprite sheet and its atlas. See [Sheet](app-pack.md).
3. `0:28` `→ sheet` **Name the animation.** Call it walk, set its speed, and save it to the sheet. See [Animate](app-animate.md).
4. `0:38` `→ sheet` **Write a gif.** A preview file of the animation, next to the sheet.

### Into the catalog

![Run 6, 47 seconds](../media/into-the-catalog.mp4)

1. `0:00` `→ assets` **Make her a character.** Select her kept render in the assets and add it to the catalog under her name and role; it becomes her portrait. See [Catalog](app-catalog.md).
2. `0:17` `→ sheet` **Give her the walk.** From the sheet, add it to the catalog as Sii's walk.
3. `0:33` `→ catalog` **See her walk.** The catalog's reel plays every animation she has.

## A closer look

### A board for a cast

![Run 7, 77 seconds; the model's answers are sped up](../media/a-board-for-a-cast.mp4)

1. `0:00` `→ board` **One character first.** In a new game, ask the board's chat for one character: a note on who they are, one on what they wear, a palette, and a group named after them. See [Board](app-board.md).
2. `0:06` `→ board` **Then the next, one message each.** A message per character keeps each one's things in their own group. Ask for each group beside the last one, so the cast reads as a row.
3. `0:15` `→ board` **How they stand to each other.** Ask for the ties between the groups: each becomes an arrow with its name on it, here *mentor of* and *rival of*.
4. `0:18` `→ board` **Look at what landed.** Close the chat and fit the board (F): three groups, a palette in each, the arrows between them.
5. `0:25` `→ board` **Say why.** Click an arrow's name to select the relation; **note** writes why the two are tied. The note shows while the relation is selected.
6. `0:34` `→ board` **Places by hand.** **N** adds a note in free space. Select two (shift-click the second) and **Ctrl+G** groups them; type the group's name.
7. `0:49` `→ board` **Relate by key.** Select a character, shift-click a place, press **L** and say what the first is to the second: *lives in*, *works at*.
8. `1:01` `→ board` **The list reads the board.** A group's row folds; **find on the board** keeps what matches, with its group.
9. `1:10` `→ board` **A character's ties.** Select a group: the foot of the list shows its relations, both ways, and a row there selects that relation.

### On the edit page

![Run 8, 85 seconds; the background removal is sped up](../media/on-the-edit-page.mp4)

1. `0:00` `→ edit` **Open edit on a set.** On edit, choose the frame set in the set bar: its picks, one frame at a time, with the tools on the left, the layers beside them and the tabs on the right. See [Edit](app-edit.md).
2. `0:12` `→ edit` **Compare methods.** On the background tab, **compare methods…** keys the frame with every method at once, side by side; **use this** takes one. A method that cannot key the frame says why (here checker, since the frames were never on a checkerboard).
3. `0:19` `→ edit` **Remove the background from all of them.** Choose **all 20** under *on*, then **remove background · new set**. The cut frames become a new set beside the old one, which stays as it was.
4. `0:24` `→ edit` **Select and erase.** The wand (**W**) selects a colour region, here the shadow under her feet; **Del** erases it and **Esc** drops the selection.
5. `0:32` `→ edit` **Paint by hand.** The eraser (**E**) takes off stray pixels; **alt** brings them back. **[** and **]** change the brush size.
6. `0:38` `→ edit` **Flip, then step back.** **Shift+H** flips the frame across, with any tool. The history tab lists the frame's steps; click one to go back to it.
7. `0:46` `→ edit` **Anchors.** On the anchors tab, with **all 20** chosen, **+ add** places a pivot on the feet and a hurtbox round her on every frame. A named point (*hand*) is placed by clicking the frame with the anchors tool (**A**).
8. `1:00` `→ edit` **Size.** A preset (*side*, 64 px) shows the frame before and after; **resize · new set** writes a new set.
9. `1:09` `→ edit` **Even out her height.** **normalise…** on the size strip over the filmstrip measures her in each frame against the median and shows them before and after, side by side or as an onion skin. Frames close to the median keep their pixels; the evened frames are a new set.
10. `1:18` `→ edit` **Save.** **save & continue to sheet →** writes the cutouts; once saved it reads **continue to sheet →**. See [Sheet](app-pack.md).
