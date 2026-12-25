# Guide

The workbench needs a running ComfyUI, which renders, and an LLM (a local server such as Ollama or LM Studio, or a hosted provider such as OpenAI or Anthropic), which writes. The first run sets both up. Install Smidja Studio and start it as the [overview](index.md#install) shows: the runs are filmed in its window. [Setting up ComfyUI](app-generate.md#setting-up-comfyui) says what ComfyUI needs for the bundled pipelines.

A game is a folder: open one from the games page, or from the menu under the game's name in the title bar. Each game opens in a window of its own. The Sora runs follow one character through a new game, each carrying on where the one before it stopped. *Before you start* and *a board for a cast* each open a new, empty game; *on the edit page* opens a copy of Sora's. A step plays its run's video from there.

## Set up

### Before you start

![Run 0, 52 seconds: settings for ComfyUI and the LLM, and the pipelines generate finds](../media/before-you-start.mp4)

1. `0:00` `→ settings` **Settings and ComfyUI.** Click the gear in the title bar to open settings. It is a dialog over the place you were in, with its sections in a list on the left. The first time, it opens on **connections**, which lists ComfyUI and the LLM (and the web search, while it is on under **features**) and says whether each one answers. Press **test all** to ask them all at once. Then open **ComfyUI**: your first host, *this PC*, is already there at `http://127.0.0.1:8188`, and says *connected* while ComfyUI answers. If ComfyUI runs elsewhere, use its **⋯ › edit…** to change the address, or **add a host…** to keep both, then **⋯ › test**. The **workflow folder** below it holds the pipelines you import for every game. See [Shell](app-shell.md).
2. `0:13` `→ settings` **The LLM.** Open **LLM** and press **add a connection…**, then pick a provider from the **provider** list. Its **base URL** and a **model** fill in. A local server needs no key. For a cloud provider, paste the key: when you add the connection it goes to the keyring of your system, one key per provider, and never into the settings file. Press **add the connection**, then **use this** on the new connection's row to write prompts with it. **Custom** takes any address that speaks the OpenAI API.
3. `0:29` `→ settings` **Test it, then close.** Press **test** beside the connection in use to send its model one short request. The mark beside it says how long the answer took, or why it failed. Each change is kept as you make it, so there is nothing to save. Press **close** or Escape to leave settings.
4. `0:35` **Is ComfyUI there?** **ComfyUI** in the status bar at the bottom has a green dot while ComfyUI answers and turns red, *not answering*, while it does not. Click it: the status panel's **ComfyUI** line says where it runs and how fast it answered, with **check again** and **change host…**.
5. `0:41` `→ generate` **Pipelines.** A pipeline is a ComfyUI workflow saved with **Save (API Format)**. Generate lists the ones it found: the game's own, those in the workflow folder (marked **everywhere**) and the bundled ones (marked **starter**). A pipeline that needs a model or a node your ComfyUI does not have says what is missing. Import your own under **manage pipelines…**, into this game or everywhere. See [Generate](app-generate.md).

### The window

![The window, 23 seconds: its title bar, its buttons, and where the page runs](../media/the-window.mp4)

1. `0:00` **The title bar is the window's.** Smidja Studio's window has no frame of its own: the title bar at the top of the page is its top edge. Drag it to move the window, and double-click it to fill the screen or bring the window back. Drag any edge or corner to resize it. See [Shell](app-shell.md#title-bar).
2. `0:06` **Its buttons.** The right end of the title bar has minimise, maximise and close. Close closes this game's window, and what runs goes on. When the last game's window closes while a render still runs, the app hides into the tray, by the clock, and the render keeps rendering. Click the tray icon to bring the window back; **Quit** in its menu ends the app, and asks first if a render still runs or a change is not saved. See [Starting and stopping](app-shell.md#starting-and-stopping).
3. `0:14` `→ settings` **Where it runs.** Settings › **about the app** says what this copy runs on, for a bug report: its **window** line names the Smidja Studio window. Its **copy details** puts the whole page on the clipboard.

## Sora, one character through a game

### Start on the board

![Run 1, 30 seconds; the model's answers are sped up](../media/start-on-the-board.mp4)

1. `0:00` `→ board` **An empty board.** A new game opens on the board, the place for its ideas before anything is made. Click **talk to the board…** to open the chat. See [Board](app-board.md).
2. `0:06` `→ board` **Say what the game is about.** Write a line or two about the character and press Enter. The board's model writes notes from it, reads a palette out of it, and puts them in one group.
3. `0:15` `→ board` **Look at what it made.** Close the chat and click **fit the board**. The notes and the swatch are things like any you add by hand, and the list beside the board names each one.
4. `0:22` `→ board` **Prompts from the group.** Right-click the group and choose **prompts…**. Say how many you want and click **write, open in generate**: the model writes them from what the group says, for an image pipeline, and they open in a tab of generate.

### Make the character

![Run 2, 36 seconds; the render is sped up](../media/make-the-character.mp4)

1. `0:00` `→ generate` **A tab that edits a picture.** The board's prompts wait in a tab of generate. They are a start, but a character you mean to keep is best made once and exactly. Here she exists already, in a white and silver stage outfit, so click **new tab** and choose the image-to-image pipeline: it changes a picture you give it. See [Generate](app-generate.md).
2. `0:08` `→ generate` **Say the change.** Click **write my own** and write the edit as the prompt: here, recolour her outfit to cream, tangerine and plum and keep everything else. Give it a label, her name, and click **add 1 prompt**. No model is needed for a prompt of your own. See [Prompts](app-prompts.md).
3. `0:12` `→ generate` **The picture, the size and the seed.** On **render**, click **choose from assets** under **picture to edit**, then **from disk…**, and choose her picture. Set the size, type a seed and set **seed strategy** to **fixed**: the same picture, prompt and seed give the same result again.
4. `0:19` `→ generate` **Render.** Click **render 1 image**. The edit renders through ComfyUI and shows up under **this run** when it finishes.
5. `0:22` `→ assets` **Keep her.** Click **review 1 in assets →**. The picture waits for review there, with the seed that made it. Select it and press **K** to keep it; **kept** then shows her. See [Assets](app-assets.md).

### More of the board

![Run 3, 52 seconds; the model's answers are sped up](../media/more-of-the-board.mp4)

1. `0:00` `→ board` **Put her on the board.** Click **add…** in the dock. A shelf opens beside the board with what you kept and, under it, the game's renders. Click her picture and it lands in free space, or drag it straight to where it belongs.
2. `0:14` `→ board` **Ask about what is selected.** Select the picture and open the chat. The model reads what is selected as "this": here it reads the picture's colours and adds them as a swatch beside it.
3. `0:24` `→ board` **Ask first.** Turn **ask first** on and the model only proposes: here a page, a note and what relates them, each with a tick. Nothing changes until you click **apply**, which counts them (here **apply 7 changes**), and only what you left ticked lands.
4. `0:37` `→ board` **Find things.** Everything on the board is in the list beside it, and **find on the board** narrows the list as you type. A click on a row selects the thing and brings it into view when it is off screen. A double-click fills the view with it, or renames it when it is a picture or a group.

### Make her walk

![Run 4, 75 seconds; the clip render is sped up](../media/make-her-walk.mp4)

1. `0:00` `→ generate` **A tab for the clip.** Click **new tab** and choose the picture-to-video pipeline. It opens beside the other tabs, in the same game.
2. `0:08` `→ generate` **Start from a render.** Click **choose pictures…** and choose her picture as the clip's first frame. Under **what moves**, say what happens: here, a side-on walk as in a platformer. The LLM writes the clip prompt from the prompt that made the picture.
3. `0:16` `→ generate` **Render the clip.** On **render**, type a seed and click **render 1 clip**. It is one clip, a few seconds long, and it takes a few minutes.
4. `0:39` `→ assets` **Take its frames.** Open the clip in the assets and click **decode frames…**. Name the frame set and click **decode · go on to pick →**: the clip's frames go into it, and it opens for picking.
5. `0:51` `→ edit` **Let pick choose.** Pick opens on a set number of frames. Choose **what differs** over the grid instead, and it groups the frames into runs and keeps one frame of each. A smooth clip makes long runs, so click the line that starts with **runs**, set **compare** to **first** and set **t**, here 7: runs measured against their first frame keep a frame every few steps of the walk. See [Pick](app-pick.md).
6. `1:01` `→ edit` **Drop what is not the walk.** Click a picked frame to unpick it: here her front pose, before she turns. The tray plays the picks as a loop. Click **save 15 picks →**: the picks become the set's next version, and edit opens on them.

### Sheet and animation

![Run 5, 44 seconds; the background removal is sped up](../media/sheet-and-animation.mp4)

1. `0:00` `→ edit` **Cut them out.** On edit, the **background** tab removes the background. Choose **all 15** to work on every frame. For pixel art, choose **halo** and, under **more**, set **pixel grid** to **auto**: it keys hard on the art's own grid and leaves no pale rim. Click **remove background**. The cut frames are the set's next version, and the version before stays as it was. See [Edit](app-edit.md).
2. `0:17` `→ sheet` **Save the sheet.** Open **sheet**: the frames are packed into a sprite sheet. Click **save sheet** to write the picture and its atlas. See [Sheet](app-pack.md).
3. `0:25` `→ sheet` **Name the animation.** Click **make one →**, call the animation walk, set **fps** to 8 and click **save to sheet**. See [Animate](app-animate.md).
4. `0:35` `→ sheet` **Write a gif.** Open **preview file** and click **write gif file**. It writes a preview of the animation into the game's folder.

### Into the catalog

![Run 6, 46 seconds](../media/into-the-catalog.mp4)

1. `0:00` `→ assets` **Make her a character.** In the assets, show what you **kept**, select her picture and choose **more**, then **add to the catalog…**. Type her name, choose the role **player** and click **make character**. The picture becomes her portrait. See [Catalog](app-catalog.md).
2. `0:17` `→ sheet` **Give her the walk.** On the sheet, open **this set** and choose **assign to catalog…**. Choose Sora, choose **walk** under **anim type** and click **assign walk**.
3. `0:31` `→ catalog` **See her walk.** Open her in the catalog and choose **reel**. It plays every animation she has.

## A closer look

### A board for a cast

![Run 7, 79 seconds; the model's answers are sped up](../media/a-board-for-a-cast.mp4)

1. `0:00` `→ board` **One character first.** In a new game, press **talk to the board…** and ask for one character: a note on who they are, a note on what they wear, a palette of their colours, and a group named after them. See [Board](app-board.md).
2. `0:06` `→ board` **Then the next, one message each.** Send one message for each character, so that each one's things stay in their own group. Say where the new things go, near the group before, and the cast reads as a row.
3. `0:17` `→ board` **How they stand to each other.** Ask for the ties between the groups. Each one becomes an arrow with its name on it, here *mentor* and *rival*.
4. `0:20` `→ board` **Look at what landed.** Close the chat and click **fit the board**, or press **F**. You see three groups, a palette in each, and the arrows between them.
5. `0:28` `→ board` **Say why.** Click an arrow's name to select the relation, then press **note** in the bar above the board and write why the two are tied. The note shows while the relation is selected.
6. `0:37` `→ board` **Places by hand.** Press **N** to add a note in free space, and write it. Click one note, shift-click the other, and press **Ctrl+G** to group them. Then type the group's name.
7. `0:53` `→ board` **Relate by key.** Select a character, shift-click a place and press **L**. Type what the first is to the second, here *lives in* and *works at*, and press Enter.
8. `1:04` `→ board` **The list reads the board.** Everything on the board is in the list beside it. Click the mark in front of a group's row to fold it. Type in **find on the board** to keep only what matches, with its group.
9. `1:12` `→ board` **A character's ties.** Select a group. The foot of the list shows its relations in both directions, and a click on a row there selects that relation.

### On the edit page

![Run 8, 97 seconds; the background removal and the size preview are sped up](../media/on-the-edit-page.mp4)

1. `0:00` `→ edit` **Open edit on a set.** On edit, choose the frame set in the bar above the picture, and beside it the version: each step you save is the set's next version, and the versions before it stay. Here it goes back to v2, her picks before the sheet run cut them out. You see the frames one at a time, with the tools on the left, the layers beside them and the tabs on the right. See [Edit](app-edit.md).
2. `0:08` `→ edit` **Compare methods.** On the **background** tab, click **compare methods…** to see the frame with every method applied, side by side. **use this** takes the one you like. A method that cannot work on the frame says why. Here that is checker, because the frames were never on a checkerboard.
3. `0:13` `→ edit` **Remove the background from all of them.** Choose **all 15** under **work on** at the top of the panel, then click **remove background · save v4**. The cut frames are the set's next version, and the version before stays as it was.
4. `0:22` `→ edit` **Select and erase.** Choose **this frame** again, so what you do by hand stays on the frame you see. Press **W** for the magic wand and click an area of one colour, here a puff of dust behind her, and shift-click to add another. **Del** erases what is selected and **Esc** clears the selection.
5. `0:35` `→ edit` **Paint by hand.** Press **E** for the eraser and paint over stray pixels to remove them. Hold **alt** to paint them back, and press **[** or **]** to change the brush size.
6. `0:42` `→ edit` **Flip, then step back.** **Shift+H** flips the frame across, whatever tool you hold. The **history** tab lists the steps you took on the frame. Click one to go back to it.
7. `0:50` `→ edit` **Anchors.** Open the **anchors** tab and choose **all 15** under **work on** again. Then **+ add** places a pivot on the feet and a hurtbox around her on every frame. For a named point, choose **point…** under **+ add**, type its name (*hand*), click **+ point**, and click the frame with the anchors tool (**A**).
8. `1:05` `→ edit` **Size.** On the **size** tab, choose a preset, here **side** at 64 pixels. After a moment the tab shows the frame before and after. **resize · save** saves the frames at that size as the set's next version.
9. `1:13` `→ edit` **Even out her height.** Click **normalise…** at the right end of the filmstrip's head. The dialog measures her in every frame against the set's median, and frames close to the median keep their pixels. Lower **flag past** to catch smaller differences, and choose **onion skin** to see before and after laid over each other. The evened frames are saved as the set's next version.
10. `1:24` `→ edit` **Save.** Click **save** at the foot of the panel to write the cutouts. Here the sheet run saved them once already, so a bar asks first: **replace** writes over them, **keep the old one** leaves them. The button then reads **open the sheet →**, and a second click takes you to the sheet. See [Sheet](app-pack.md).
