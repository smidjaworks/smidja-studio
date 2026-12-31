# Guide

The workbench needs a running ComfyUI, which renders, and an LLM (a local server such as Ollama or LM Studio, or a hosted provider such as OpenAI or Anthropic), which writes. The first run sets both up. Install Smidja Studio and start it as the [overview](index.md#install) shows: the runs are filmed in its window. [Setting up ComfyUI](app-generate.md#setting-up-comfyui) says what ComfyUI needs for the bundled pipelines.

A game is a folder: open one from the games page, or from the menu under the game's name in the title bar. Each game opens in a window of its own. The Sora runs follow one character through a new game, each carrying on where the one before it stopped. *Before you start* and *a board for a cast* each open a new, empty game; *on the edit page* opens a copy of Sora's. A step plays its run's video from there.

## Set up

### Before you start

![Run 0, 47 seconds: settings for ComfyUI and the LLM, and the pipelines generate finds](../media/before-you-start.mp4)

1. `0:00` `→ settings` **Settings and ComfyUI.** Click the gear in the title bar to open settings. It is a dialog over the place you were in, with its sections in a list on the left. The first time, it opens on **connections**, which lists ComfyUI and the LLM (and the web search, while it is on under **features**) and says whether each one answers. Press **test all** to ask them all at once. Then open **ComfyUI**: your first host, *this PC*, is already there at `http://127.0.0.1:8188`, and says *connected* while ComfyUI answers. If ComfyUI runs elsewhere, use its **⋯ › edit…** to change the address, or **add a host…** to keep both, then **⋯ › test**. The **workflow folder** below it holds the pipelines you import for every game. See [Shell](app-shell.md).
2. `0:13` `→ settings` **The LLM.** Open **LLM** and press **add a connection…**, then pick a provider from the **provider** list. Its **base URL** and a **model** fill in. A local server needs no key. For a cloud provider, paste the key: when you add the connection it goes to the keyring of your system, one key per provider, and never into the settings file. Press **add the connection**, then **use this** on the new connection's row to write prompts with it. **Custom** takes any address that speaks the OpenAI API.
3. `0:28` `→ settings` **Test it, then close.** Press **test** beside the connection in use to send its model one short request. The mark beside it says how long the answer took, or why it failed. Each change is kept as you make it, so there is nothing to save. Press **close** or Escape to leave settings.
4. `0:34` **Is ComfyUI there?** **ComfyUI** in the status bar at the bottom has a green dot while ComfyUI answers and turns red, *not answering*, while it does not. Click it: the status panel's **ComfyUI** line says where it runs and how fast it answered, with **check again** and **change host…**.
5. `0:40` `→ generate` **Pipelines.** A pipeline is a workflow saved from ComfyUI. Generate lists the ones it found: the game's own, those in the workflow folder (marked **everywhere**) and the bundled ones (marked **starter**). A pipeline that needs a model or a node your ComfyUI does not have says what is missing. Import your own under **manage pipelines…**, into this game or everywhere. See [Generate](app-generate.md).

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

![Run 2, 46 seconds; the render is sped up](../media/make-the-character.mp4)

1. `0:00` `→ assets` **Bring in a picture you have.** The board's prompts wait in a tab of generate, and rendering them is one way to meet a character. Here she exists already, in a white and silver stage outfit. Open the assets, click **import…** and choose her picture. It is kept at once, since you chose it yourself. See [Assets](app-assets.md).
2. `0:08` `→ assets` **Say the change.** Select the picture and press **edit** in the bar at the foot. Write what should change and what should stay: here, her outfit becomes cream, tangerine and plum, the shadow on the floor goes, and her face, hair, tail and pose stay as they are.
3. `0:14` `→ assets` **Choose how it renders.** The button beside **render** says which pipeline makes the edit and how many pictures of it. Click it, choose **1** under **pictures** and set **background** to **green**. She wears no green, so she will be easy to cut out later.
4. `0:24` `→ assets` **Render, then review.** Click **render 1**. The edit renders through ComfyUI in a tile beside the picture it came from. When it is done, click **review 1 →** to see it large.
5. `0:31` `→ assets` **Keep her.** Click **keep**, then **back to the assets**, and **kept** shows both pictures. Open the new one and press **C**: before and after lie over each other, with a line you can drag. The picture you started from is never changed.

### More of the board

![Run 3, 52 seconds; the model's answers are sped up](../media/more-of-the-board.mp4)

1. `0:00` `→ board` **Put her on the board.** Click **add…** in the dock. A shelf opens beside the board with what you kept and, under it, the game's renders. Click her recoloured picture, the one on green, and it lands in free space, or drag it straight to where it belongs.
2. `0:14` `→ board` **Ask about what is selected.** Select the picture and open the chat. The model reads what is selected as "this": here it reads the picture's colours and adds six of them as a swatch beside it, leaving out the green behind her.
3. `0:25` `→ board` **Ask first.** Turn **ask first** on and the model only proposes: here a page, a note and the relation between her and her rival, each with a tick. Nothing changes until you click **apply**, which counts them (here **apply 3 changes**), and only what you left ticked lands.
4. `0:36` `→ board` **Find things.** Everything on the board is in the list beside it, and **find on the board** narrows the list as you type. A click on a row selects the thing and brings it into view when it is off screen. A double-click fills the view with it, or renames it when it is a picture or a group.

### Make her dance

![Run 4, 60 seconds; the clip render is sped up](../media/make-her-dance.mp4)

1. `0:00` `→ generate` **A tab for the clip.** Click **new tab** and choose the picture-to-video pipeline. It opens beside the tab with the board's prompts, in the same game. See [Generate](app-generate.md).
2. `0:07` `→ generate` **Say the dance.** Click **write my own** and write the clip's prompt: what she looks like, one short phrase of moves that repeats on a steady beat, boots that stay on the spot, and a flat green background all the way through. A movement that repeats evenly is one you can loop later. If you would rather not write it yourself, click **choose pictures…**, say in a few words **what moves**, and the LLM writes the prompt. See [Prompts](app-prompts.md).
3. `0:14` `→ generate` **Her picture, the length and where it renders.** On **render**, click **choose from assets** and choose her picture: it becomes the clip's first frame. Set **duration** to 5 seconds, type a seed and set **seed strategy** to **fixed**. If you have saved a second ComfyUI, **runs on** beside the render button says which one makes the clip, here Comfy Cloud.
4. `0:22` `→ generate` **Render the clip.** Click **render 1 clip**. It takes a minute or two in the cloud, and longer on your own computer.
5. `0:32` `→ assets` **Take its frames.** Click **review 1 in assets →**, open the clip and click **decode frames…**. Name the frame set and click **decode · go on to pick →**: the clip's 124 frames go into it, and it opens for picking.
6. `0:43` `→ edit` **Keep one round.** Pick has already found one round of the dance, 24 frames that end where they began, and suggests a few of them. This dance should stay smooth, so click **select all** to keep every frame of the round. The tray plays your picks as a loop. See [Pick](app-pick.md).
7. `0:52` `→ edit` **Save the picks.** Click **save 24 picks →**. They become the set's next version, and edit opens on them.

### Sheet and animation

![Run 5, 86 seconds; the work on the frames is sped up](../media/sheet-and-animation.mp4)

1. `0:00` `→ edit` **Cut them out.** On edit, the **background** tab removes the background. Choose **all 24** to work on every frame, and **halo** as the method: it keys hard, as pixel art wants, and leaves no pale rim. Click **use settings for this background**, which clears the gaps between her arm and her hair as well, and raise **tolerance** to 96 for the thin gaps between the strands. Click **remove background**. The cut frames are the set's next version, and the version before stays as it was. See [Edit](app-edit.md).
2. `0:26` `→ edit` **Take out the strays.** The **strays** tab marks what a cut leaves behind: loose specks, bits of background on the edge, and tiny holes, which it fills. Look over the marks, then click **take out**.
3. `0:37` `→ edit` **Lose the green tint.** Green light from the background still colours her dark outline. On the **colours** tab, click **find the colours**, choose the group called **green**, turn its **saturation** down to 0 and click **on this set**. The outline turns a neutral dark grey in all 24 frames, and the other colours stay as they are.
4. `0:50` `→ edit` **Make it the art's size.** Click **back to two docks**, open the **size** tab and choose **art**: each painted block becomes one pixel, so the frames get smaller and lose nothing. Click **resize · save**.
5. `1:01` `→ sheet` **Save the sheet.** Open **sheet**: the frames are packed into a sprite sheet. Click **save sheet** to write the picture and its atlas. See [Sheet](app-pack.md).
6. `1:09` `→ sheet` **Name the animation.** Click **make one →**, call the animation dance, set **fps** to 24 and click **save to sheet**. See [Animate](app-animate.md).
7. `1:19` `→ sheet` **Write a gif.** Open **preview file** and click **write gif file**. It writes a preview of the animation into the game's folder.

### Into the catalog

![Run 6, 58 seconds](../media/into-the-catalog.mp4)

1. `0:00` `→ assets` **Make her a character.** In the assets, show what you **kept**, select her picture and choose **more**, then **add to the catalog…**. Type her name, choose the role **player** and click **make character**. The picture becomes her portrait. See [Catalog](app-catalog.md).
2. `0:18` `→ catalog` **Add the dance to the list.** The catalog starts with seven animation types, from idle to death, and a dance is not one of them. Open **setup**, click **+ animation type**, name it dance, say 24 frames at 24 fps and click **add**.
3. `0:30` `→ sheet` **Give her the dance.** On the sheet, open **this set** and choose **assign to catalog…**. Choose Sora, choose **dance** under **anim type** and click **assign to 1 slot**.
4. `0:43` `→ catalog` **See her dance.** Open her in the catalog and choose **reel**. It plays every animation she has.

## Sora gets a voice

### Give her a voice

![Give her a voice, 58 seconds, with sound: three voices made from a description, heard, and one picked; the making is sped up](../media/give-her-a-voice.mp4)

1. `0:00` `→ settings` **Turn sound on.** Voices are experimental, so the sound place is off until you want it. Open settings, go to **features** and turn on **sound**: the page reloads and **sound** stands on the rail, under **plan**. The voices are made by a second program on your own computer, smidja-voice, which needs a graphics card. Tell the app where it is under **voice server** in settings, once, and start it there. See [Shell](app-shell.md#settings).
2. `0:11` `→ sound` **Say how she sounds.** Nobody speaks yet, so press **cast a character** and choose Sora. Under **what the voice is like**, describe what you would hear: age, pitch, pace and character, in English. Describe a voice of your own, never a real person's. Under **what it says**, give a sentence of hers to hear it by. See [Sound](app-sound.md#giving-a-character-a-voice).
3. `0:23` `→ sound` **Make a few.** Press **make 3 voices**. The same words give a different person each time, which is why you make several. It takes a minute or two on the graphics card.
4. `0:30` `→ sound` **Hear them.** Press play on each. All three say *Hi, I'm Sora! Don't blink now, or you'll miss the best part.* If none is right, change the words and make more; those you have stay on the list.
5. `0:47` `→ sound` **Pick one.** Press **pick this** on the voice that is her, then **use** at the foot. From now on every line of hers is spoken in it. Her row in the list says the voice in words and plays it.

### Make her speak

![Make her speak, 75 seconds, with sound: three lines written, recorded, picked and played one after another; the recording is sped up](../media/make-her-speak.mp4)

1. `0:00` `→ sound` **Write her lines.** Press **+ line** on her row and type a line as the story writes one: the name your game calls it by, how she says it in brackets, a colon and the words. The first word or two in the brackets is the emotion; after the comma comes what she wants from whoever listens. **Enter** keeps the line and waits for the next. See [Sound](app-sound.md#writing-the-lines).
2. `0:14` `→ sound` **Record them.** **record 3 lines** at the top records every line that needs it, two takes of each. It waits its turn with your renders, since both need the graphics card, and a card counts the takes as they come in.
3. `0:23` `→ sound` **A greeting.** Click the line to open it at the right, play both takes and press **use this** on the better one. She says *Hey, you came! Front row, where I can see you.* **checked** under a take means the app listened too and heard the words you wrote. **sounds like somebody else** means that take strayed from her voice, as the first one here did.
4. `0:35` `→ sound` **A cheer.** Shouted over a crowd: *That's it! One more time, and louder!* The voice stays hers, and only the way she says it changes.
5. `0:46` `→ sound` **A sad one.** Low and tender, hiding how sad she is: *Everyone's gone home. I'll sing this one softly.* If no take is right, change the words in the brackets and press **record again**. See [Picking the takes](app-sound.md#picking-the-takes).
6. `1:00` `→ sound` **Hear them all.** Choose **by dialog** at the top and press **play** beside **outside a dialog**: her lines play one after another, and the bar at the foot shows which one you hear. The takes in use are now tracks among your assets, and **export…** puts them into your game's folder.

## A closer look

### A board for a cast

![Run 7, 83 seconds; the model's answers are sped up](../media/a-board-for-a-cast.mp4)

1. `0:00` `→ board` **One character first.** In a new game, press **talk to the board…** and ask for one character: a note on who they are, a note on what they wear, a palette of their colours, and a group named after them. See [Board](app-board.md).
2. `0:07` `→ board` **Then the next, one message each.** Send one message for each character, so that each one's things stay in their own group. Say where the new things go, near the group before, and the cast reads as a row.
3. `0:17` `→ board` **How they stand to each other.** Ask for the ties between the groups. Each one becomes an arrow with its name on it, here *mentor of* and *rival of*.
4. `0:20` `→ board` **Look at what landed.** Close the chat and click **fit the board**, or press **F**. You see three groups, a palette in each, and the arrows between them.
5. `0:28` `→ board` **Say why.** Click an arrow's name to select the relation, then press **note** in the bar above the board and write why the two are tied. The note shows while the relation is selected.
6. `0:38` `→ board` **Places by hand.** Press **N** to add a note in free space, and write it. Click one note, shift-click the other, and press **Ctrl+G** to group them. Then type the group's name.
7. `0:56` `→ board` **Relate by key.** Select a character, shift-click a place and press **L**. Type what the first is to the second, here *lives in* and *works at*, and press Enter.
8. `1:07` `→ board` **The list reads the board.** Everything on the board is in the list beside it. Click the mark in front of a group's row to fold it. Type in **find on the board** to keep only what matches, with its group.
9. `1:16` `→ board` **A character's ties.** Select a group. The foot of the list shows its relations in both directions, and a click on a row there selects that relation.

### On the edit page

![Run 8, 104 seconds; the background removal and the size preview are sped up](../media/on-the-edit-page.mp4)

1. `0:00` `→ edit` **Open edit on a set.** On edit, choose the frame set in the bar above the picture, and beside it the version: each step you save is the set's next version, and the versions before it stay. Here it goes back to v2, the 24 frames of her dance as they were picked, still on their green background. You see the frames one at a time, with the tools on the left, the layers beside them and the tabs on the right. See [Edit](app-edit.md).
2. `0:08` `→ edit` **Compare methods.** On the **background** tab, click **compare methods…** to see the frame with every method applied, side by side. **use this** takes the one you like. A method that cannot work on the frame says why. Here that is checker, because the frames were never on a checkerboard.
3. `0:13` `→ edit` **Remove the background from all of them.** Choose **all 24** under **work on** at the top of the panel, then click **remove background · save v6**. The cut frames are the set's next version, and the version before stays as it was.
4. `0:27` `→ edit` **Select and erase.** Choose **this frame** again, so what you do by hand stays on the frame you see. Press **W** for the magic wand and click an area of one colour, here a slip of green the cut left between her hair and her tail. Scroll over the picture to zoom in, and shift-click to add another area. **Del** erases what is selected and **Esc** clears the selection.
5. `0:42` `→ edit` **Paint by hand.** Press **E** for the eraser and paint over stray pixels to remove them. Hold **alt** to paint them back, and press **[** or **]** to change the brush size.
6. `0:49` `→ edit` **Flip, then step back.** **Shift+H** flips the frame across, whatever tool you hold. The **history** tab lists the steps you took on the frame. Click one to go back to it.
7. `0:58` `→ edit` **Anchors.** Open the **anchors** tab and choose **all 24** under **work on** again. Then **+ add** places a pivot on the feet and a hurtbox around her on every frame. For a named point, choose **point…** under **+ add**, type its name (*hand*), click **+ point**, and click the frame with the anchors tool (**A**).
8. `1:13` `→ edit` **Size.** On the **size** tab, choose a preset, here **side** at 64 pixels. After a moment the tab shows the frame before and after. **resize · save** saves the frames at that size as the set's next version.
9. `1:21` `→ edit` **Even out her height.** Click **normalise…** at the right end of the filmstrip's head. The dialog measures her in every frame against the set's median, and frames close to the median keep their pixels. Lower **flag past** to catch smaller differences, and choose **onion skin** to see before and after laid over each other. The evened frames are saved as the set's next version.
10. `1:32` `→ edit` **Save.** Click **save** at the foot of the panel. The cutouts are saved as the set's next version, and the ones from earlier saves stay as theirs. The button then reads **open the sheet →**, and a second click takes you to the sheet. See [Sheet](app-pack.md).
