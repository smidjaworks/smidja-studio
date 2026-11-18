# Levels

Each catalog area as a level of the game: its parallax layers, the sprites and props placed in it, tile layers and markers. It exports as a Godot scene, a Tiled map or plain JSON.

The place is experimental: settings › features turns it off. It stands on the catalog, so turning the catalog off turns it off too.

## The list

Each level has a card with its layers, size and what stands in it. **+ level** makes a new area from a name, kind, layer preset, size and tile size.

## The editor

- **Left**: the level's layers, things and markers in draw order. Drag rows to restack them. **+ add** adds a prop, character, background layer, marker or tile layer.
- **Middle**: the level with a camera strip under it. Turn on the grid, snap to tiles, animate sprites, and zoom.
- **Right**: the selected thing's settings: position, scale, flip, in front or behind, solid. A repeating layer shows whether its edges meet, and **mend the seam** blends them.

Right-click the level to add something at that point. Drag things to move them. Arrows nudge, **[** and **]** restack, **h** flips, **Ctrl+D** duplicates, **Del** removes.

## Tiles

Select a tile layer, pick a tileset, and paint with the brush, box, fill or erase tool (**B R F E**). Mark which tiles are solid; the tile layer's collision is solid, one way or none. **Edge check** outlines places where neighbouring tiles don't meet cleanly.

## Play

**▶ play** runs a character through the level from the spawn marker. **← →** or **A D** move, **↑**, **W** or **space** jumps, **X** attacks, **Esc** goes back. Solid tiles and props stop the character. The side panel says what's missing, such as an animation with no sprite. Nothing is saved.

## Split a picture into layers

Run a picture through a layered-image workflow and send each layer it returns to a background layer of the level. Not yet tried on a real ComfyUI.

## Budget

How much memory the level's pictures take in the game, by kind, against a budget you set (32 MB by default). It also lists sheets drawn much smaller than they were packed.

## Export

Pick the engine from the cards at the top of the dialog, each saying what it writes: **Godot** writes a scene into your Godot project, **Tiled** a `.tmx` map (most engines import one), **JSON** the level itself for a game that reads it; Tiled and JSON take any folder. Every file is listed first. Files you changed since they were written are kept unless you choose to replace them. The level remembers its engine, and with the live link on, every save writes the level again.

**Ctrl+Z** / **Ctrl+Shift+Z** undo and redo up to 100 steps.
