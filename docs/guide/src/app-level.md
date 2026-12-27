# Levels

The levels place is where you put a level of the game together: the background layers that scroll behind and in front of the action, the characters and props that stand in it, tiles to walk on, and markers the game looks up by name. Come here once you have some backgrounds and sprite sheets and want to see them together, try them out, and write the level into your game. A level exports as a Godot scene, a Tiled map or plain JSON.

Every level is an area of the [Catalog](app-catalog.md): a level, a biome or a screen of the game. Its background layers are that area's backgrounds, and a character placed in it is one of the catalog's animations, never a copy, so a sheet you improve later shows in the level too.

The place is experimental, and settings › features turns it off. It stands on the catalog, so turning the catalog off turns levels off too.

## The list

The place opens on a card for each level: its drawn layers stacked as a picture, its size and how many screens wide it is, how many layers it has and how many still lack a picture, and who stands in it. A card's **⋯** menu has **open** and **remove…**. Removing a level removes its area from the catalog, so the question first counts what goes with it (its backgrounds, placed sprites, props, markers and tile layers) and what is left without a place (the story steps that happen there). The pictures stay in your assets, and so does a scene already exported to Godot.

**+ level** asks for a name, a kind, a layer preset, the width and height, and the tile size. It makes the area in the catalog with one background to draw for each layer of the preset, and opens the editor on it.

## The editor

The editor has a head and three columns. The head shows the level's name and numbers, says *saved*, *saving…* or *not saved*, and switches between **edit**, **▶ play** and **budget**. The level saves itself a moment after each change, and at once when you leave it or close the window.

![a level open in the editor: its layers listed on the left from in front to behind, the level in the middle with a dusk backdrop, a character on the floor at the spawn marker and the camera strip under it, and the selected character's settings on the right](../figures/place-level.png)

### Adding things

A new level is empty, and says so. Right-click the level where you want something and choose from **add here**:

- **prop…**: any picture, placed as it is, from your renders, the assets or disk. A very tall picture starts smaller, so a large render does not fill the level.
- **character or NPC…**: every animation in the catalog that has a sheet. What you place stays tied to that animation.
- **background layer…**: a picture that becomes a new background of the area. It repeats across the level when it is narrower than the level.
- **marker**: a named point the game looks up, such as *spawn*.
- **tile layer**: a grid you paint with tiles (see [Tiles](#tiles)).

The first three open a shelf at the right of the level, where the numbers of the selected thing usually are. Click a thing on it and it goes where you right-clicked; each one after that goes to the middle of the camera. Or drag a thing straight to its place. The shelf stays open while you add more; close it with **×** to get back to the numbers.

**+ add** at the foot of the list on the left adds the same things in the middle of the view, and **Ctrl+K** offers them too.

### The list on the left

The left column lists what is in the level, in the order it is drawn, front first. It has three views, **layers**, **things** and **markers**, and a **find** box.

In **layers** you see the layers drawn in front of the characters, a row for the play plane (where the characters, props and markers are), the tile layers, the layers behind, and the tilesets, which are listed but not drawn. Each row has an eye that hides it while you work; hiding changes nothing in the game. A layer with no picture yet says *no picture*. In **things**, the same character placed several times folds into one row, such as *slime ×3*.

Drag a layer, a tile layer or a prop by its handle to restack it. Characters are restacked with **[** and **]**.

### The level in the middle

Drag a character, a prop or a marker to move it. The arrow keys nudge it, and with **Shift** they move it a whole tile. Right-click a thing for **duplicate**, **bring forward**, **send back**, **flip** and **remove from the level**. A prop can also go **in front of the characters**, be made **solid: stood on**, or have its picture replaced. Right-click a layer's row to show or hide it, move it in front of or behind the play plane, or replace its picture.

Above the level are undo and redo, and switches for the **grid**, **snap to tiles**, **animate** (every character plays its animation) and **edge check**, then the zoom. Under the level is a camera strip: a small picture of the whole level with the camera's frame on it. Drag the frame along it to move through the level.

A character whose animation has no sheet yet, or whose picture is gone, is drawn as a dashed box so you can see what is missing.

### The settings on the right

The right column shows the settings of whatever is selected:

- A **character**: which animation it is, its name in the game, position, scale and flip. A warning says when its animation is not approved or has no sheet.
- A **prop**: its picture, name, position, scale and flip, whether it is drawn behind the characters or in front, and whether it is solid.
- A **marker**: its name and position.
- A **layer**: its picture, whether it is in front of the characters, its **scroll** and whether it repeats across. Scroll is how fast the layer moves with the camera: 1 moves with the ground and 0 stays put, so far layers lag behind. Left blank, it takes a speed from the layer's place in the stack.
- With nothing selected: the level's own numbers, such as its size, the camera's size, the tile size and how tall a character stands.

A layer that repeats across shows **wraps?**: the picture's right edge beside its left, and whether they meet. When they do not, **mend the seam** blends a strip at each edge so they do. It makes a new picture for the layer, and the old one stays in your assets.

Characters are drawn at the size the game wants: a character's standing height from the catalog decides how tall it stands in the level, whatever size its sheet was drawn at.

### Undo

**Ctrl+Z** undoes and **Ctrl+Shift+Z** (or **Ctrl+Y**) redoes, up to 100 steps. A layer's scroll, repeat, stacking and picture belong to its background in the catalog. They are saved at once and are not undone here.

## Tiles

Tiles need a tileset: a picture cut into tiles. Add one in the catalog's **backgrounds** tab as a background of type tileset in the level's area, and link its picture.

Add a tile layer, select it, and choose its tileset on the right. The tileset shows as a palette: click a tile to paint with it, or drag across several to paint them as a block. Then paint on the level with one of four tools:

- **brush** (**B**) paints where you drag.
- **box** (**R**) fills the rectangle you drag.
- **fill** (**F**) fills the joined area that held the same tile.
- **erase** (**E**) clears a cell.

**Alt**-click a tile on the level to pick it up and paint with it. A stroke is saved when you let go.

Tiles can stop a character. Turn on **mark solid tiles** and click tiles in the palette to make them solid or not. The layer's **collision** then says how its solid tiles behave: **solid** stops a character from every side, **one way** is stood on from above and jumped through from below, and **none** stops nothing.

**edge check** outlines the places where two neighbouring tiles do not meet cleanly, and the settings count them.

## Play

**▶ play** runs a character through the level as it is, so you can see how it feels before it reaches the game. It starts on the *spawn* marker, or the first marker when there is no spawn, or at the left. The view follows the character, and the layers scroll as they will in the game.

- **←** **→** or **A** **D** run.
- **↑**, **W** or **Space** jumps.
- **X** attacks.
- **Esc** goes back to editing.

Solid tiles and solid props stop the character, one-way tiles only from above, and the level's floor and sides hold it in. Each thing the character does plays its animation of that name: idle, run or walk, jump, attack. When one is missing, idle plays instead.

In the side panel, **as** chooses who plays, and you can set the run speed and the jump height, show the **boxes** that collide, and slow time down. **what playing found** lists what is missing or off: an animation with no sprite, one that is not approved, a walk to the left that is played mirrored, a character with no standing height. Nothing in play is saved.

## Split a picture into layers

**split a picture into layers…**, in the **⋯** at the foot of the layers list, runs one picture through a ComfyUI workflow that answers its layers as separate pictures, such as Qwen-Image-Layered. You choose the picture, then the workflow, and press **split**. Each picture that comes back is kept in your assets. You then say where each goes, back to front: onto a layer the level already has, onto **a new layer**, or **leave out**. **place N layers** puts them in the level.

You can close the dialog while the split runs. It goes on on the jobs page, a message says when the layers are ready, and **place the layers…** opens the dialog again. How cleanly a picture splits depends on the workflow and the model your ComfyUI runs, so look at each layer before you place it.

## Budget

**budget** shows how much memory the level's pictures take in the game, against a budget you set. It is 32 MB until you change it. A bar splits the total by kind (sprite sheets, backgrounds, tilesets and props) and says whether the level fits or by how much it is over. **biggest costs** lists each picture with its size, so you can see what to shrink first. A picture counts once however many times it is placed.

**to save room** lists the sheets that are drawn at under half the size they were packed at, with what each would take if it were packed smaller.

## Export

**export…** in the head writes the level into your game. Pick the engine at the top of the dialog; the line under it says what the one chosen writes:

- **Godot** writes a scene into your Godot project (Godot 4.3 or newer). The game folder must be the one holding `project.godot`.
- **Tiled** writes a `.tmx` map, which most engines import. Any folder takes it.
- **JSON** writes the level itself, for a game that reads it. Any folder takes it.

Before anything is written, **what will be written** counts the files, and opened lists each with what will happen to it: new, update or unchanged. A file you changed in the game since the app wrote it is kept, unless you choose **replace**. **not going** lists what stays behind and why. Only approved animations go to the game, for example, and a prop whose picture is gone is held back.

The level goes in a folder of its own, named after it in plain letters: *Liščí nora* goes to `levels/lisci_nora/`. If two levels would get the same folder, such as *Cave 1* and *Cave-1*, neither is written and the message names both. Rename one of them in the catalog and export again. A level you rename is written to a new folder; the old one stays in your game until you delete it.

The level remembers its engine and folder. With the **live link** on, every save of the level is written into the game again, never over a file changed there. The export button then reads **live** with the engine's name.

## Keys

In the editor: the arrows nudge (with **Shift**, a tile), **[** and **]** send back and bring forward, **H** flips, **Ctrl+D** duplicates, **Del** removes, **Esc** deselects, and **B**, **R**, **F**, **E** choose the paint tool. The editor's keys and play's can be changed in settings › keys.
