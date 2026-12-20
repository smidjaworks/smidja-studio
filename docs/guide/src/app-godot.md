# Working in a Godot project

If your game is made in Godot, you can open its Godot project as the game. The app then keeps its work inside the project, where Godot ignores it, and writes the finished art straight into the project with one button. You no longer pick a folder each time you export, and the art in Godot stays in step with what you approved.

## Open the project as the game

Click the game's name in the title bar, choose **open a folder…**, and pick the folder that holds your `project.godot`. The first time, a card says it is **a Godot project**, with its name and the Godot version it was **made with**. Press **open game**.

The game's work goes in a folder called `smidja/` inside the project. That means your renders, frames, sheets, pipelines and the app's own notes. The folder holds a small file that tells Godot to skip it, so Godot never imports the hundreds of pictures you try along the way. In Godot the folder shows as `res://smidja/`.

Renders and frames are large and can always be made again, so they rarely belong in git. The card has a tick, **keep renders and frames out of git (.gitignore)**, on by default. It adds `smidja/renders/`, `smidja/frames/` and `smidja/out/` to the end of the project's `.gitignore` (or makes one). Nothing else in the file changes. When those lines are there already, nothing is asked and the project opens straight away.

## The Godot tab

A game opened this way has a **Godot** tab in the game place, before **about**. It shows the project's name, the Godot it was made with and its folder.

### Art folder

The **art folder** is where the art goes in your project. It is `art` unless you type another, such as `assets/sprites`. Press Enter or leave the field to keep it. It must be a folder inside the project, and it cannot be under `smidja/`.

The **work folder** below it is `res://smidja/`, where the game's work lives. It cannot be changed.

### Sync to Godot

Under the folders, a table lists every file a sync writes, by its `res://` path, with what it is and what a sync does with it:

- **new**: the file is not in the project yet;
- **update**: the app has a newer version than the one it wrote last time;
- **unchanged**: the file in the project is already the same;
- **changed in Godot · kept**: someone changed the file in Godot, or it was there before the app wrote it. A sync leaves it alone.

**what changes** shows only the files a sync would touch, and **every file** shows them all. Press **sync N files to Godot** to write them. A message says how many went, for example *synced 5 files to Knight Quest*, and the tab says when you last synced.

A sync writes the same files as the catalog's game export with the options you last chose there: every approved sheet with its atlas and its SpriteFrames, and the game's `assets.json`. Each SpriteFrames finds its picture by its path in the project, so it opens in Godot as it is. Every saved level goes too, under `levels/` in the art folder.

## Sync from about

The **about** tab of a Godot game shows the project again and says how many files changed since the last sync. **sync to Godot…** opens the same table in a dialog, with **cancel** and **sync**. The art folder is changed only in the Godot tab.

## See when it is behind

The status bar at the bottom of the window keeps count. While files wait for a sync, an amber item says how many more need a look, and the list it opens has a **Godot** row under *this game*, for example *5 files to sync · last synced 2 hours ago*. **sync…** on that row opens the Godot tab. Once you sync, the row says *in sync*.

## Move a game into a Godot project

A game you started before it had a Godot project can be moved into one. In its **about** tab, press **move into a Godot project…** and choose the folder that holds `project.godot`. The dialog lists what moves (renders, frames, out, pipelines and the app's notes) and how much room each takes. Press **move** to move it all into `smidja/` in the project. The game opens again from there, and its catalog, frame sets and history follow it.

The move waits while a render or another job runs in the game: stop it or let it finish first. It is refused when the project's `smidja/` already holds a game.

## The exports still work

The catalog's **export game assets** and a level's **export** still let you choose any folder. In a Godot game they start on the art folder and on the project. A level exported into the project goes under `levels/` in the art folder, as a sync writes it, so both ways write the same files.
