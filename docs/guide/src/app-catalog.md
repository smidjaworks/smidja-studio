# Catalog

What the game needs and how far along each part is: characters and their animations, backgrounds per area, props and other assets. Each game keeps its own catalog.

## Tabs

- **Coverage**: characters down the side and animations across the top. Each cell shows its status per direction and how far it has got through the frame places (frames, picked, cutout, sheet, anim). Click a cell to edit it.
- **Characters**: name, description, role, directions (1, 2, 4 or 8), standing height, portrait, references and tags. Fields you change wait for **save**: until then the form says *not saved*, the character's row carries a dot, and what you typed is kept while you look at another character, tab or place; **revert** puts the form back, and the browser asks before a reload would lose it. **remove…** first counts what goes with the character (its animation slots, scenes, the items it holds and sounds) and what is left without it (story steps, dialog lines, sprites placed in levels, cards on boards); removing an area counts its level and what was placed in it the same way, here and in levels. A character made on the idea board links back to it. Its views:
  - **gallery**: every picture the character keeps: its references, promotional art and concept art, with filter chips to show one kind. Drop pictures on it, or **add pictures…**; they are added as the kind the filter shows. Click a picture to see it large beside the grid, give it a caption, and say what it is: **reference**, **promotional** or **concept**. Only references are used to make new pictures of the character (generate with a character, its card on a board); promotional and concept art is never sent to a render. **use as portrait** makes it the portrait, **open in assets** shows it there, **take out of the gallery…** removes it from the character (the picture stays in the assets). A click shows one alone; shift-click (a range), ctrl-click or a picture's tick picks several, as the hints under the grid say; a double-click opens the picture big in the same viewer as the assets, where the arrows step through the gallery. The bar that comes up when several are picked sets what they are all at once. **S · M · L** sets how big the pictures are, as in the assets. The references in the details view are the gallery's references only, folded at first like the items; **gallery →** opens the gallery.
  - **sheets**: each animation type and direction, with the sheet or file it plays.
  - **scenes**: composed scenes with their layers. A card plays its composed animation while you point at it; open it for a player with frame stepping, **view…** for the full player, and **open in scene** to open its set in layers. Scenes are no longer made from layers; the ones made before keep their animation.
  - **story**: where the story names the character. Each quest it is in with all of the quest's steps, the ones it is not in dimmed, and what it says, by dialog or by expression. **open the quest**, **open the dialog** and a click on a line go to that place in the [Story](app-story.md).
  - **reel**: every animation side by side on one floor at one scale, playing together. Animations whose height is off are marked.
  - **sides**: one animation from every direction the character faces, each placed where it faces: one floor for a side view, a square from above for top-down, a diamond for isometric (set under game › about). A missing side shows the opposite one mirrored, or offers **assign animation…**; **make the missing sides…** opens the slot that makes them.
  - **relations**: the character's ties to the others, grouped by kind, and a small map of them. See [Relationships](#relationships).
  - **sounds**: one row per action, each animation and each voice line (*greet*, *win*), with its sounds. **add…** takes files from disk, tracks from the assets, or **generate…**, which opens a generate tab with a prompt made from the character's description and the action; pick an audio pipeline there. **missing** shows the actions with no sound yet.
- **Standing height** comes from the frame sets linked to the character (**use median**), or, before any are, from its portrait: **measure the portrait** measures how tall it stands in it. The sections under the form (requires, references, items, from the board) fold to one line each; click a section's title.
- **Line-up**: every character side by side, to check heights and pace. Show one animation with a height ruler and a table, or every animation in a grid. **set from file** saves the measured height as the character's standing height.
- **Relations**: every character on one map, with the ties between them. See [Relationships](#relationships).
- **Backgrounds**: areas down the side, layers across the top. Variants (night, rain) get their own rows.
- **Assets**: everything else, in an editable tree of types (Sprite > Prop > Furniture).
- **Gaps**: everything not approved yet, blockers first. Copy it as Markdown or CSV to hand to an artist.
- **Setup**: animation types, requirement templates, layer presets, auto-tag rules, and backup and restore.

## Working on a character

- **Add references** from the board, renders, the assets, frame sets or a file. A star makes one the portrait.
- **Make ▾** beside the portrait has what any picture's menu has (see [Assets](app-assets.md), make from this picture): **edit…**; **missing directions…**, with the moves that lack sides under it, which opens the first of them; **change view…** renders the portrait from other sides and adds the views you pick as references (not yet tried on a real ComfyUI); **make moves…** makes the moves the character still owes, a clip each, onto one sheet assigned to it (see [Assets](app-assets.md), make moves).
- **Sounds on an animation**: open its cell and add sounds under the frames. Type the frame a sound starts on and a tick marks it on the strip; several sounds on one frame are takes the game picks between.
- **Make the missing directions**: mirror an existing direction, or render a new view and a clip from it. Tick the view to use; a click enlarges it.
- **Assign to the catalog**: put a kept sheet's animation on a character's animation type for the chosen directions. A new character, asset or background can also be made from pictures in the [Assets](app-assets.md) (**add to the catalog**), or from the idea board.
- Click a sprite in the reel or line-up for a player with frame stepping, onion skin and the pixel grid. **open in scene** opens it in layers.

## Relationships

Who is whose mother, sister, rival or mentor. The catalog keeps these ties, so every board and every place that shows the characters agrees on them.

A tie goes from one character to another and reads "from is to's label": *Ember Matron is Fire Mage's mother*. It has:

- a **kind**: family, friend, ally, rival, enemy, mentor, serves or other. The kind decides how the tie is drawn: family is a solid line, friends and allies dotted, rivals and enemies dashed, a mentor or who serves whom solid with an arrow.
- a **label**: a few words of your own, such as *mother*, *older sister* or *rival since the frost festival*.
- **both ways** or **one way**. Sisters and rivals hold both ways and show ⇄; a mother or a mentor holds one way.
- a **note**, in markdown, for whoever writes the story with the two of them.

Two characters have one tie each way, and a tie both ways is their only one. A character cannot be tied to itself. Removing a character removes its ties.

### An example: a family and a rival

1. Open the catalog, **Characters**, and pick *Ember Matron*. Choose **relations** in its view switch.
2. **relate to…**: pick *Fire Mage*; under *Ember Matron is their* pick **family**; label *mother*; **one way**. Then **relate**. The row reads *Ember Matron is Fire Mage's mother*. Made the wrong way round, **reverse** in the row's **⋯** menu turns it.
3. Pick *Fire Mage* and **relate to…** again: *Snow Fox Noble*, **rival**, label *rival since the frost festival*, **both ways**. Fire Mage's list now has *Ember Matron* under *family* and *Snow Fox Noble* under *rivals and enemies*, and her small map shows both ties.
4. Open **Relations**. Every character is on the map. Click the dashed *rival ⇄* chip: the panel at the side changes its kind, label, both ways or one way and note, turns it round with **reverse**, or removes it.

On the map, drag a card to move it; **tidy** lays them out again. The chips at the top show only the kinds you pick. **relate two…** ties any two characters without opening either.

### On a board

Put two characters' cards on a board and the tie the catalog has between them shows as a line with a link mark. It is read only there: change it in the catalog. A relation you draw on the board between two characters' cards has **save to the catalog as ▾** in its bar: pick a kind, or **just this label, as written**, and it becomes a tie in the catalog.

## Variations and items

A **variation** is another form of a character: a fire form, a winter coat, a recolour, the same body holding a staff. It is a character of its own under its base, sharing the base's role, directions and template, with its own name, portrait, gallery, items and animations. In the character list a variation stands under its base with its own picture and ring. Open a character that has variations (or is one) and a strip of its family sits under its name: the base (called by what you type in **called among its variations**, else *the base*) and each variation, with what it owns. Click one to open it; every view then shows that one. **+ a variation…** and **make ▾ › a variation…** start a new one.

To make one, choose **make ▾ › a variation…** in her head. **Start from** says where its picture comes from: **her picture** renders her portrait through an edit pipeline, with her own prompt to change and presets such as *fire form* or *winter coat*; **a picture I have** uses a picture you already kept, with no render; **items** renders her portrait together with an item's picture; **a recolour** opens recolour on her portrait, which makes the variation named by the look. Give it a **name**, and tick in **its own from the start** the animations it will have of its own; the rest follow the base. **render the variation** makes it at once and puts the render on the line: you can close the dialog, and when the render lands its first picture becomes the variation's portrait and the first of its gallery, the rest wait in assets. Another person (a sister, a rival) is a character of their own: make one with **+ character** and relate them.

A variation's **details** are in two halves: **its own** (picture, name, *what is different*, gallery, items) and **follows the base** (role, directions, template, the ties and the story), which you change on the base. Its standing height is the base's until you type its own. Every character has an **items** section: a row per slot, with the item in it and whether it is attached or drawn in.

For each animation the base needs, a variation either has its own, **follows the base** (it uses the base's frames and costs nothing), or does not need it. In a variation's **sheets** view a followed animation is the base's card, faded, marked *the base's*: **make its own** gives the variation its own (planned in every direction), **not needed** takes it off the variation's list, and **needed again** brings it back. **the family**, beside *play* and *sheet*, shows the whole family against every animation, its picture, gallery, sounds and scenes at once. In **Coverage** turn **variations** to *shown* (or click the arrow by a base's name) to fold a base's variations out under it: a followed cell is the base's, faded and marked, and counts nowhere; one it does not need says so; its own cells are counted in its own ring. **Gaps** lists a variation's own animations as a group of their own. Game export writes a variation's sheets under its own folder (*snow_fox/fire/walk_down*); a character with no variations is exported as before.

An item is an asset, filed under **Item › Weapon**, **Accessory** or **Outfit**. In its drawer (Assets), drag the **grip** to where a hand holds it on the picture, and choose the slot it is **held in / worn on**, whether it is **usually** attached or drawn in, and its layer. **who holds it** lists the characters and variations that hold it; **give it to…** gives it to another. The slots (main hand, off hand, head, shoulders, back, waist, outfit) are the game's list, in **Setup**.

The looks of earlier versions are variations now: each became a variation named as the look, holding what the look held, with the look's picture and its own animations.

## Game export

Writes the approved animations (or, if you choose, those to review too with **+ to review**, or **all**) into your game's folder for Godot, Unity or plain files (a card each, saying what it writes), with an optional `assets.json` manifest. The right side shows exactly what will be written. Sheets whose height drifts are held back. A file you changed in the game is kept unless you choose to replace it.

A character's variations each get a folder under hers, with the same animation names, so the game swaps one for another: **variations** chooses **each its own folder** or **the base only**. An animation a variation follows is named in `assets.json`, pointing at the base's sheet; tick **write what one follows from the base too** to write a copy into the variation's folder as well. Each row shows the variation's portrait, and a copy says *the base's, copied*.

## Auto-tag rules

Rules like "prompt contains fox → tag fox" run when a render is kept. They only add tags.
