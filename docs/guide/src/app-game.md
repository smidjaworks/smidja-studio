# Game

The game place holds the open game's own setup: what it takes on disk, the ComfyUI pipelines it can use, the footage folders it reads, its tags, and how the game is seen. You find it at the foot of the rail, apart from the places where you make things. Come here when something about the game as a whole needs looking after. Settings that hold for every game, such as where ComfyUI runs, the language model, the look of the app and the keys, stay in the title bar's settings.

The place has five tabs: **disk**, **pipelines**, **footage sources**, **tags** and **about**.

## Disk

The **disk** tab shows how much room each frame set takes and what can be cleared. It has a page of its own: see [Disk](app-disk.md).

## Pipelines

A pipeline is a ComfyUI workflow the app can run: one that makes pictures, clips or sound, or one that describes a picture in words. The **pipelines** tab lists every one the game can use in a single table. [Generate](app-generate.md) only chooses among them, and its **manage pipelines…** opens this tab.

Each row says:

- its name and its **kind**;
- **whose** it is. **this game** means it lives in the game's own pipelines folder. **everywhere** means it is in the shared workflow folder set in settings › ComfyUI, so every game can use it. **starter** means it came with the app and cannot be changed;
- whether your ComfyUI can run it. The app checks that ComfyUI has every node the workflow uses and every model file it names. The cell says *all N nodes* when nothing is missing. Otherwise it names the one thing missing, or counts what is (*missing 2 nodes · 1 file*); point at it to see each by name. When ComfyUI does not answer, the cell says *not checked*, and nothing is claimed missing;
- what it is **used for**: generate, when it is the one chosen there, or describe, for one that answers in text.

From a row you can copy a pipeline to the other place (**copy into this game**, **copy everywhere**; for a starter, **add to this game**, **add everywhere**), set its kind by hand with **treat as** when the app guessed wrong, or **remove…** it. Renders made with a removed pipeline stay. Above the table you can show one kind only and import a workflow, into this game or everywhere.

### Importing a workflow

When you import a pipeline, a message says whether your ComfyUI is missing anything it needs, or that it could not be checked because ComfyUI did not answer. The file is imported either way, so you can add the missing nodes or models later.

A pipeline that is already in the game is not imported a second time, even under another file name: the message names the file that already has it. The same goes for one that is already shared. The game and the shared folder can each hold their own copy, though. A different workflow whose file name is taken still comes in, with a number added to its name.

A workflow saved with ComfyUI's plain **Save** is refused, because the app cannot run that format. Save it in ComfyUI with **Save (API Format)** and import that file.

## Footage sources

The **footage sources** tab lists the folders the game reads frames from, besides its own. Removing one only stops listing it: nothing on disk is deleted. Before it goes, the question shows which frame sets will no longer be listed and, when the game's catalog links to any of them, how many of those links will then point at nothing.

## Tags

Tags are short words you put on pictures, saved prompts and catalog entries so you can find them again. Each game has one list of tags, and the **tags** tab is where you keep it tidy.

Every tag the game uses is a row: the tag, the other ways it used to be written, and how many catalog items, assets, saved prompts and renders carry it. The most used tags come first. You can search the tags, show only the ones that look alike or the ones used once, and add a **new tag…** before anything carries it.

Tags that look alike are marked. Two tags look alike when they are the same once spaces, hyphens and underscores are taken out and a plural is made singular: `pixel-art`, `pixelart` and `pixel art`, or `robe` and `robes`. On the most used of them, **merge** folds the others into it. If they really are different things, choose **not the same** and they are not offered again.

- **rename…** changes a tag everywhere at once. To rename a tag to a name another tag already has, merge them instead.
- **merge into…** puts another tag in its place on everything that carried it. Something that had both keeps one.
- **remove…** takes the tag off everything. The pictures, prompts and catalog items stay. Its old spellings go with it, and so do the auto-tag rules that add it.
- **show in assets →** opens the [Assets](app-assets.md) on everything with that tag.

A rename or a merge remembers the old spelling. If you later type `pixelart` anywhere in the game, it is saved as `pixel-art`.

## About

The **about** tab shows the game's name and folder, and its **view**: how the game is seen. Choose **side view** for a platformer's camera, where characters face left and right, or **top-down** or **isometric** for a game seen from above, where a character faces four or eight ways. It is saved as soon as you choose.

The view matters in three places. In the [Catalog](app-catalog.md), the **sides** view lays each character out by it, and a new character is offered the numbers of directions that fit. And when you ask for a character from another side with **change view**, each side is asked for as that camera sees it. Left at **not set**, the catalog lays characters out as it does for top-down.
