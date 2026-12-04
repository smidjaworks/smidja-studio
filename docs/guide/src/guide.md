# Guide

The workbench needs a running ComfyUI, which renders, and an LLM that speaks the OpenAI API (a local server such as ollama or LM Studio, or a cloud provider), which writes. The first run sets both up. Get the workbench from its repository and start it as the [overview](index.md#install) shows; [setting up ComfyUI](app-generate.md#setting-up-comfyui) says what ComfyUI needs for the bundled pipelines.

A game is a folder: open one from **+ open**, under the title bar with the game tabs, or from the landing page. The Sii runs follow one character through a new game, each carrying on where the one before it stopped. *Before you start* and *a board for a cast* each open a new, empty game; *on the edit page* opens a copy of Sii's. A step plays its run's video from there.

## Set up

### Before you start

![Run 0, 58 seconds: settings for ComfyUI and the LLM, and the pipelines generate finds](../media/before-you-start.mp4)

1. `0:00` `→ settings` **Settings and ComfyUI.** Click the gear in the title bar to open settings. It is a dialog over the place you were in, with its sections in a list on the left. The first time, it opens on **connections**, which lists ComfyUI, the LLM and the web search and says whether each one answers. Press **test all** to ask them all at once. Then open **ComfyUI**: your first host, *this PC*, is already there at `http://127.0.0.1:8188`. If ComfyUI runs elsewhere, use its **⋯ › edit…** to change the address, or **add a host…** to keep both, then **⋯ › test**. The **workflow folder** below it holds the pipelines you import for every game. See [Shell](app-shell.md).
2. `0:27` `→ settings` **The LLM.** Open **LLM** and press **add a connection…**, then pick a provider. Its **base URL** and a **model** fill in. A local server needs no key. For a cloud provider, paste the key: when you add the connection it goes to the keyring of your system, one key per provider, and never into the settings file. Press **use this** on the new connection to write prompts with it. **Custom** takes any address that speaks the OpenAI API.
3. `0:38` `→ settings` **Test it, then close.** Press **test** to send the model one short request with what the form holds. The mark beside it says how long the answer took, or why it failed. Each change is kept as you make it, so there is nothing to save. Press **close** or Escape to leave settings.
4. `0:45` **Is ComfyUI there?** **ComfyUI** in the status bar at the bottom has a green dot while ComfyUI answers and turns red, *not answering*, while it does not. Click it: the **ComfyUI** line says where it runs, with **check again** and **change host…**.
5. `0:51` `→ generate` **Pipelines.** A pipeline is a ComfyUI workflow saved with **Save (API Format)**. Generate lists the ones it found: the game's own, those in the workflow folder (marked **everywhere**) and the bundled ones (marked **starter**). A pipeline that needs a model or a node your ComfyUI does not have says what is missing. Import your own under **manage pipelines…**, into this game or everywhere. See [Generate](app-generate.md).

## Sii, one character through a game

### Start on the board

![Run 1, 33 seconds; the model's answers are sped up](../media/start-on-the-board.mp4)

1. `0:00` `→ board` **An empty board.** A new game opens on the board, the place for its ideas before anything is made. Click **talk to the board…** to open the chat. See [Board](app-board.md).
2. `0:06` `→ board` **Say what the game is about.** Write a line or two about the character and press Enter. The board's model writes notes from it, reads a palette out of it, and puts them in one group.
3. `0:17` `→ board` **Look at what it made.** Close the chat and click **fit the board**. The notes and the swatch are things like any you add by hand, and the list beside the board names each one.
4. `0:24` `→ board` **Prompts from the group.** Right-click the group and choose **prompts…**. Say how many you want and click **write, open in generate**: the model writes them from what the group says, for an image pipeline, and they open in a tab of generate.

### Make the character

![Run 2, 66 seconds; the writer and the render are sped up](../media/make-the-character.mp4)

1. `0:00` `→ generate` **A first sketch.** The board's prompts wait in a tab of generate. They are a start, but a character you mean to keep wants one exact description. See [Generate](app-generate.md).
2. `0:09` `→ generate` **Describe her once.** Write the character in the **write about** box, say what the variations may change (here only her eyes), and set how many you want. Open the menu beside the button and choose **replace all**: the two prompts the LLM writes take the place of the board's. See [Prompts](app-prompts.md).
3. `0:17` `→ generate` **One size and seed.** On **render**, set the size, type a seed and set **seed strategy** to **fixed**, so the two pictures differ only where the prompts do. **optional parameters** holds the workflow's own settings, the negative prompt among them.
4. `0:25` `→ generate` **Render.** Click **render 2 images**. Each prompt renders through ComfyUI, and each picture shows up as it finishes.
5. `0:56` `→ assets` **Keep one.** Click **review 2 in assets →**. Both pictures wait for review there, with the seed that made them. Select the one she will be and press **K** to keep it. See [Assets](app-assets.md).

### More of the board

![Run 3, 59 seconds; the model's answers are sped up](../media/more-of-the-board.mp4)

1. `0:00` `→ board` **Put her on the board.** Click **pictures…** in the dock. It offers the game's renders and, under **assets**, what you kept. Choose her picture and click **put it on the board**. The picture lands in free space, so drag it where it belongs.
2. `0:16` `→ board` **Ask about what is selected.** Select the picture and open the chat. The model reads what is selected as "this": here it reads the picture's colours and adds them as a swatch beside it.
3. `0:28` `→ board` **Ask first.** Turn **ask first** on and the model only proposes: here a page, a note and a relation. Nothing changes until you click **apply 3 changes**, and only what you left ticked lands.
4. `0:43` `→ board` **Find things.** Everything on the board is in the list beside it, and **find on the board** narrows the list as you type. A click on a row selects the thing and brings it into view when it is off screen. A double-click fills the view with it, or renames it when it is a picture or a group.

### Make her walk

![Run 4, 77 seconds; the clip render is sped up](../media/make-her-walk.mp4)

1. `0:00` `→ generate` **A tab for the clip.** Click **new tab** and choose the picture-to-video pipeline. It opens beside the other tabs, in the same game.
2. `0:08` `→ generate` **Start from a render.** Click **choose pictures…** and choose her picture as the clip's first frame. Under **what moves**, say what happens: here, a side-on walk as in a platformer. The LLM writes the clip prompt from the prompt that made the picture.
3. `0:18` `→ generate` **Render the clip.** On **render**, type a seed and click **render 1 clip**. It is one clip, a few seconds long, and it takes a few minutes.
4. `0:36` `→ assets` **Take its frames.** Open the clip in the assets and click **every frame as a set…**. Name the frame set and click **import**: every frame of the clip goes into it, and it opens for picking.
5. `0:50` `→ edit` **Let pick choose.** Pick groups the frames into runs and keeps one frame of each. A smooth clip makes long runs, so click the line that starts with **runs**, set **compare** to **first** and lower **t**: finer runs keep a frame every few steps of the walk. See [Pick](app-pick.md).
6. `1:00` `→ edit` **Drop what is not the walk.** Click a picked frame to unpick it: here her front pose and the turn. The tray plays the picks as a loop. Click **save 29 picks →**: the picks become the set's next version, and edit opens on them.

### Sheet and animation

![Run 5, 56 seconds; the background removal is sped up](../media/sheet-and-animation.mp4)

1. `0:00` `→ edit` **Cut them out.** On edit, the **background** tab removes the background. Choose **all 29** to work on every frame. For pixel art, choose **halo** and, under **more**, set **pixel grid** to **auto**: it keys hard on the art's own grid and leaves no pale rim. Click **remove background**. The cut frames are a new set, and the old one stays as it was. See [Edit](app-edit.md).
2. `0:25` `→ sheet` **Save the sheet.** Open **sheet**: the frames are packed into a sprite sheet. Click **save sheet** to write the picture and its atlas. See [Sheet](app-pack.md).
3. `0:34` `→ sheet` **Name the animation.** Click **make one →**, call the animation walk, set **fps** to 8 and click **save to sheet**. See [Animate](app-animate.md).
4. `0:44` `→ sheet` **Write a gif.** Open **preview file** and click **write gif file**. It writes a preview of the animation into the game's folder.

### Into the catalog

![Run 6, 47 seconds](../media/into-the-catalog.mp4)

1. `0:00` `→ assets` **Make her a character.** In the assets, show what you **kept**, select her picture and choose **more**, then **add to the catalog…**. Type her name, choose the role **player** and click **make character**. The picture becomes her portrait. See [Catalog](app-catalog.md).
2. `0:17` `→ sheet` **Give her the walk.** On the sheet, open **this set** and choose **assign to catalog…**. Choose Sii, choose **walk** under **anim type** and click **assign walk**.
3. `0:32` `→ catalog` **See her walk.** Open her in the catalog and choose **reel**. It plays every animation she has.

## A closer look

### A board for a cast

![Run 7, 79 seconds; the model's answers are sped up](../media/a-board-for-a-cast.mp4)

1. `0:00` `→ board` **One character first.** In a new game, press **talk to the board…** and ask for one character: a note on who they are, a note on what they wear, a palette of their colours, and a group named after them. See [Board](app-board.md).
2. `0:06` `→ board` **Then the next, one message each.** Send one message for each character, so that each one's things stay in their own group. Say where the new things go, near the group before, and the cast reads as a row.
3. `0:16` `→ board` **How they stand to each other.** Ask for the ties between the groups. Each one becomes an arrow with its name on it, here *mentor* and *rival*.
4. `0:19` `→ board` **Look at what landed.** Close the chat and click **fit the board**, or press **F**. You see three groups, a palette in each, and the arrows between them.
5. `0:27` `→ board` **Say why.** Click an arrow's name to select the relation, then press **note** in the bar above the board and write why the two are tied. The note shows while the relation is selected.
6. `0:36` `→ board` **Places by hand.** Press **N** to add a note in free space, and write it. Click one note, shift-click the other, and press **Ctrl+G** to group them. Then type the group's name.
7. `0:53` `→ board` **Relate by key.** Select a character, shift-click a place and press **L**. Type what the first is to the second, here *lives in* and *works at*, and press Enter.
8. `1:03` `→ board` **The list reads the board.** Everything on the board is in the list beside it. Click the mark in front of a group's row to fold it. Type in **find on the board** to keep only what matches, with its group.
9. `1:11` `→ board` **A character's ties.** Select a group. The foot of the list shows its relations in both directions, and a click on a row there selects that relation.

### On the edit page

![Run 8, 102 seconds; the background removal and the size preview are sped up](../media/on-the-edit-page.mp4)

1. `0:00` `→ edit` **Open edit on a set.** On edit, choose the frame set in the bar above the picture. You see its picked frames one at a time, with the tools on the left, the layers beside them and the tabs on the right. See [Edit](app-edit.md).
2. `0:09` `→ edit` **Compare methods.** On the **background** tab, click **compare methods…** to see the frame with every method applied, side by side. **use this** takes the one you like. A method that cannot work on the frame says why. Here that is checker, because the frames were never on a checkerboard.
3. `0:15` `→ edit` **Remove the background from all of them.** Choose **all 30** in the row at the top of the tab, then click **remove background · new set**. The cut frames become a new set, and the old one stays as it was.
4. `0:29` `→ edit` **Select and erase.** Press **W** for the magic wand and click an area of one colour, here the shadow under her feet. **Del** erases what is selected and **Esc** drops the selection.
5. `0:37` `→ edit` **Paint by hand.** Press **E** for the eraser and paint over stray pixels to remove them. Hold **alt** to paint them back, and press **[** or **]** to change the brush size.
6. `0:44` `→ edit` **Flip, then step back.** **Shift+H** flips the frame across, whatever tool you hold. The **history** tab lists the steps you took on the frame. Click one to go back to it.
7. `0:52` `→ edit` **Anchors.** On the **anchors** tab, choose **all 30**. Then **+ add** places a pivot on the feet and a hurtbox around her on every frame. For a named point, choose **point…** under **+ add**, type its name (*hand*), click **+ point**, and click the frame with the anchors tool (**A**).
8. `1:09` `→ edit` **Size.** On the **size** tab, choose a preset, here **side** at 64 pixels. After a moment the tab shows the frame before and after. **resize · new set** makes a new set at that size.
9. `1:21` `→ edit` **Even out her height.** Click **normalise…** on the size strip over the filmstrip. The dialog measures her in every frame against the set's median, and frames close to the median keep their pixels. Lower **flag past** to catch smaller differences, and choose **onion skin** to see before and after laid over each other. The evened frames become a new set.
10. `1:32` `→ edit` **Save.** Click **save & continue to sheet →** to write the cutouts. The button then reads **continue to sheet →**, and a second click takes you to the sheet. See [Sheet](app-pack.md).
