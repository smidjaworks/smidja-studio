# Game

The game place holds the open game's own setup: what it takes on disk, the ComfyUI pipelines it can use, the footage folders it reads, its tags, what the models behind its art allow, and how the game is seen. You find it at the foot of the rail, apart from the places where you make things. Come here when something about the game as a whole needs looking after. Settings that hold for every game, such as where ComfyUI runs, the language model, the look of the app and the keys, stay in the title bar's settings.

The place has six tabs: **disk**, **pipelines**, **footage sources**, **tags**, **licences** and **about**. A game opened on its Godot project has a seventh, **Godot**, before **about**: see [Working in a Godot project](app-godot.md).

## Disk

The **disk** tab shows how much room each frame set takes and what can be cleared. It has a page of its own: see [Disk](app-disk.md).

## Pipelines

A pipeline is a ComfyUI workflow the app can run: one that makes pictures, clips or sound, or one that describes a picture in words. The **pipelines** tab lists every one the game can use in a single table. [Generate](app-generate.md) only chooses among them, and its **manage pipelines…** opens this tab.

Each row says:

- its name and its **kind**;
- **whose** it is. **this game** means it lives in the game's own pipelines folder. **everywhere** means it is in the shared workflow folder set in settings › ComfyUI, so every game can use it. **starter** means it came with the app and cannot be changed (the starters are from Comfy Org's [workflow templates](https://github.com/Comfy-Org/workflow_templates));
- whether your ComfyUI can run it. The app checks that ComfyUI has every node the workflow uses and every model file it names. The cell says *all N nodes* when nothing is missing. Otherwise it names the one thing missing, or counts what is (*missing 2 nodes · 1 file*); point at it to see each by name. An *input* among them means the workflow itself is unfinished: a node that needs something, such as a model, is given nothing. When ComfyUI does not answer, the cell says *not checked*, and nothing is claimed missing;
- where it **runs on**, if you have saved more than one ComfyUI: pick the one this pipeline should use, or leave it at *in use* to follow the switch in settings. Each pipeline is then checked against its own ComfyUI ([Where a pipeline runs](app-generate.md#where-a-pipeline-runs));
- what it is **used for**: generate, when it is the one chosen there, or describe, for one that answers in text.

From a row you can copy a pipeline to the other place (**copy into this game**, **copy everywhere**; for a starter, **add to this game**, **add everywhere**), set its kind by hand with **treat as** when the app guessed wrong, or **remove…** it. Renders made with a removed pipeline stay. Above the table you can show one kind only and import a workflow, into this game or everywhere.

### Importing a workflow

When you import a pipeline, a message says whether your ComfyUI is missing anything it needs, or that it could not be checked because ComfyUI did not answer. The file is imported either way, so you can add the missing nodes or models later.

A pipeline that is already in the game is not imported a second time, even under another file name: the message names the file that already has it. The same goes for one that is already shared. The game and the shared folder can each hold their own copy, though. A different workflow whose file name is taken still comes in, with a number added to its name.

Save the workflow in ComfyUI either way, with the plain **Save** or with **Save (API Format)**; the app takes both. Two things can stand in the way of a plain save. One written by an older ComfyUI can be read only while your ComfyUI is running, so start it and import again. Most older files then come in as they are. Now and then one does not say for certain which value belongs where; the app does not guess, and names the node it stopped at. And a few helper nodes, such as Set and Get or Anything Everywhere, mean something only inside ComfyUI's own page. In both cases, save the workflow with **Save (API Format)** instead and import that.

When you copy a pipeline between this game and all games, it brings along what you chose for it: its kind, where the prompt and the lyrics go, and the ComfyUI it runs on.

## Footage sources

The **footage sources** tab lists the folders the game reads frames from, besides its own, with how many frame sets each brings. **+ add a folder…** adds one: choose the folder and press **add this folder**, and its frames open as frame sets. Removing one only stops listing it: nothing on disk is deleted. Before it goes, the question shows which frame sets will no longer be listed and, when the game's catalog links to any of them, how many of those links will then point at nothing.

A footage folder that was moved, renamed, or lives on a drive that is not plugged in shows **not found here**, with a yellow edge down its left side. So does one the game remembers from another computer, after you bring the game over from Windows to Linux or back. Click **choose…** on its row, pick the folder where it is now, and click **read it from here**. The row keeps its name, and everything the game remembered inside the old folder, such as the frame sets built from it, follows to the new one.

## Tags

Tags are short words you put on pictures, saved prompts and catalog entries so you can find them again. Each game has one list of tags, and the **tags** tab is where you keep it tidy.

Every tag the game uses is a row: the tag, the other ways it used to be written, and how many catalog items, assets, saved prompts and renders carry it. The most used tags come first. You can search the tags, show only the ones that look alike or the ones used once, and add a **new tag…** before anything carries it.

Tags that look alike are marked. Two tags look alike when they are the same once spaces, hyphens and underscores are taken out and a plural is made singular: `pixel-art`, `pixelart` and `pixel art`, or `robe` and `robes`. On the most used of them, **merge** folds the others into it. If they really are different things, choose **not the same** and they are not offered again.

- **rename…** changes a tag everywhere at once. To rename a tag to a name another tag already has, merge them instead.
- **merge into…** puts another tag in its place on everything that carried it. Something that had both keeps one.
- **remove…** takes the tag off everything. The pictures, prompts and catalog items stay. Its old spellings go with it, and so do the auto-tag rules that add it.
- **show in assets →** opens the [Assets](app-assets.md) on everything with that tag.

A rename or a merge remembers the old spelling. If you later type `pixelart` anywhere in the game, it is saved as `pixel-art`.

## Licences

The **licences** tab answers one question before you sell the game: may you ship what is in the game's folder? It reads the folder the game export from the [Catalog](app-catalog.md) last wrote to, and lists each sheet, sound and recorded line that export put there. For each sheet it follows the frame set's history back to the renders it came from, and names the pipelines those renders were made with. A sound or a line made in the [Sound](app-sound.md) place names the voice server and its model. It then shows what the licences of those pipelines' models allow, for a studio where settings › **appearance** says yours is.

The tab opens on **needs a look**: files made with a model that is not licensed for a game you sell where you are, or with a model the app does not know. A warning above the table says how many there are. Each row shows the file, the pipelines with a short verdict such as *not for games you sell* or *not in the EU*, how many renders it came from, and **show its set →**, which opens the frame set in the [Assets](app-assets.md). A sound has **show its track →** instead. Point at a verdict to see the pipeline's models and their licences. The files that are clear fold into one line under the table; **every file** shows them all.

**the models** turns the rows around: one per model the game's files came from, with the pipelines that ran it, how many files it is in, what its licence allows, and links to the model's page and its licence. Every model the app knows, whether this game uses it or not, is in settings › **models**.

Under the table, **credits** lists the names a model's licence asks you to show, and **Steam AI disclosure** is a sentence saying what was made with which models. **copy credits** and **copy disclosure** put them on the clipboard for your credits screen and the store's form.

The tab reads each pipeline as it is now, since a render keeps only the pipeline's name. A sheet whose history has no render, such as frames from your own footage or drawn by hand, was made by no model. The verdicts are a summary of each licence, read on the date the tab names, not legal advice: see [Models and licences](app-licences.md).

## About

The **about** tab shows the game's name and folder, and its **view**: how the game is seen. Choose **side view** for a platformer's camera, where characters face left and right, or **top-down** or **isometric** for a game seen from above, where a character faces four or eight ways. It is saved as soon as you choose.

The view matters in three places. In the [Catalog](app-catalog.md), the **sides** view lays each character out by it, and a new character is offered the numbers of directions that fit. And when you ask for a character from another side, with **change view** or by filling in a catalog character's missing directions, each side is asked for as that camera sees it. Left at **not set**, the catalog lays characters out as it does for top-down.

Below the view, a game in a Godot project says how many files changed since the last sync, with **sync to Godot…**. Any other game offers **move into a Godot project…**, which moves its work into a Godot project you choose. Both are told in [Working in a Godot project](app-godot.md).
