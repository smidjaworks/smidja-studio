# Catalog

What the game needs and how far along each part is: characters and their animations, backgrounds per area, props and other assets. Each game keeps its own catalog.

## Tabs

- **Coverage**: characters down the side and animations across the top. Each cell shows its status per direction and how far it has got through the build steps (frames, picked, cutout, sheet, anim). Click a cell to edit it.
- **Characters**: name, description, role, directions (1, 2, 4 or 8), standing height, portrait, references and tags. Fields you change wait for **save**: until then the form says *not saved*, the character's row carries a dot, and what you typed is kept while you look at another character, tab or place; **revert** puts the form back, and the browser asks before a reload would lose it. **remove…** first counts what goes with the character (its animation slots, scenes and sounds) and what is left without it (story steps, dialog lines, sprites placed in levels, cards on boards); removing an area counts its level and what was placed in it the same way, here and in levels. A character made on the idea board links back to it. Its views:
  - **sheets**: each animation type and direction, with the sheet or file it plays.
  - **scenes**: composed scenes with their layers. A card plays its composed animation while you point at it; open it for a player with frame stepping, **view…** for the full player, and **open in scene** to go back to compose. Saving in compose offers to add the animation here as a scene.
  - **story**: where the story names the character. Each quest it is in with all of the quest's steps, the ones it is not in dimmed, and what it says, by dialog or by expression. **open the quest**, **open the dialog** and a click on a line go to that place in the [Story](app-story.md).
  - **reel**: every animation side by side on one floor at one scale, playing together. Animations whose height is off are marked.
  - **sides**: one animation from every direction the character faces, each placed where it faces: one floor for a side view, a square from above for top-down, a diamond for isometric (set under game › about). A missing side shows the opposite one mirrored, or offers **assign animation…**; **make the missing sides…** opens the slot that makes them.
  - **sounds**: one row per action, each animation and each voice line (*greet*, *win*), with its sounds. **add…** takes files from disk, tracks from the assets, or **generate…**, which opens a generate tab with a prompt made from the character's description and the action; pick an audio pipeline there. **missing** shows the actions with no sound yet.
- **Line-up**: every character side by side, to check heights and pace. Show one animation with a height ruler and a table, or every animation in a grid. **set from file** saves the measured height as the character's standing height.
- **Backgrounds**: areas down the side, layers across the top. Variants (night, rain) get their own rows.
- **Assets**: everything else, in an editable tree of types (Sprite > Prop > Furniture).
- **Gaps**: everything not approved yet, blockers first. Copy it as Markdown or CSV to hand to an artist.
- **Setup**: animation types, requirement templates, layer presets, auto-tag rules, and backup and restore.

## Working on a character

- **Add references** from the board, renders, the assets, frame sets or a file. A star makes one the portrait.
- **Make ▾** beside the portrait has what any picture's menu has (see [Assets](app-assets.md), make from this picture): **edit with a pipeline…**; **missing directions…**, with the moves that lack sides under it, which opens the first of them; **change view…** renders the portrait from other sides and adds the views you pick as references (not yet tried on a real ComfyUI); **make moves…** makes the moves the character still owes, a clip each, onto one sheet assigned to it (see [Assets](app-assets.md), make moves).
- **Sounds on an animation**: open its cell and add sounds under the frames. Type the frame a sound starts on and a tick marks it on the strip; several sounds on one frame are takes the game picks between.
- **Make the missing directions**: mirror an existing direction, or render a new view and a clip from it. Tick the view to use; a click enlarges it.
- **Assign to the catalog**: put a kept sheet's animation on a character's animation type for the chosen directions. A new character, asset or background can also be made from pictures in the [Assets](app-assets.md) (**add to the catalog**), or from the idea board.
- Click a sprite in the reel or line-up for a player with frame stepping, onion skin and the pixel grid. **open in scene** opens it in compose.

## Game export

Writes the approved animations (or, if you choose, those to review too with **+ to review**, or **all**) into your game's folder for Godot, Unity or plain files, with an optional `assets.json` manifest. The right side shows exactly what will be written. Sheets whose height drifts are held back. A file you changed in the game is kept unless you choose to replace it.

## Auto-tag rules

Rules like "prompt contains fox → tag fox" run when a render is kept. They only add tags.
