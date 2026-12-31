# Catalog

The catalog is the list of what your game needs and how far along each part is: the characters and their animations, the backgrounds of each area, and the props and other things besides. Come here to say what the game should have, to see what is still missing, to link finished work to the thing it was made for, and to hand the result on, either as a to-do list for an artist or as files in your game's folder. To see a character made and given her dance, watch [Into the catalog](guide.md#into-the-catalog) in the guide.

Each game keeps its own catalog. The place is on the rail, and settings › features can turn it off; the [Story](app-story.md) stands on it and goes off with it.

## How the catalog keeps count

Everything in the catalog that can be finished has a **status**:

- **missing**: needed, and nothing exists yet.
- **planned**: agreed, not started.
- **in progress**: someone is working on it.
- **to review**: delivered, waiting for a decision.
- **approved**: done.

You set a status by hand. Building a sheet does not move it, because only you know when something is good enough. Each thing also has a **priority**, **must** or nice to have, which only decides what comes first in the list of gaps.

A character's animations are counted per direction. A character that faces four ways needs its walk four times, and the catalog calls each of those a slot: one animation, in one direction, for one character. What a character needs comes from its **template**, a named set of animations such as *Basic Enemy*, which you can then adjust for that character.

The row of tabs at the top goes through the catalog's parts in three groups: the things the game needs (**characters**, **backgrounds** and **assets**), the views over them (**coverage**, **gaps**, **line-up** and **relations**), and **setup**. Each tab has one bar of tools under the tabs: its search and filters on the left, and the way to add on the right. The **to do** chip beside them counts what is not approved and opens the gaps.

## Coverage

**coverage** is the overview: characters down the side, animations across the top. Each cell is one animation of one character. It shows a small square for each direction, and its colour is the lowest status among them, so a walk with three directions approved and one missing still reads as missing. When a cell is linked to a frame set (the frames a sheet is built from), five marks show how far that set has got through the frame places: frames, picked, cutout, sheet and animation. Each row ends in a ring that says how much of the character is approved.

Above the table you can show one role only, show **must only**, and **hide complete** rows.

Click a cell to open it. The drawer that slides in edits that animation for the directions you pick on its compass: its status and priority, the frame set it is made from, its sheet and animation files, the number of frames, the speed and notes. What you type applies to the directions picked, and nothing is written until **save**. Close the drawer before that and it says *not saved* when you open the cell again, with what you typed still in it; **revert** throws it away. Where the picked directions differ, the drawer says **mixed**, and each keeps its own unless you change that field. The drawer shows the stages of the linked frame set and a button to open the set in the next place it needs (pick, edit or the sheet). Once every stage is reached, it offers **mark approved**. It also keeps the history of the status.

When you save a sheet or an animation from a frame set, the animations linked to that set get the new file by themselves, where they had none. A link you set by hand stays, and the status is not moved.

The **export** menu on this tab holds the two ways to hand the catalog on: **hand-off…** (see [Gaps](#gaps)) and **game assets…** (see [Game export](#game-export)).

## Characters

**characters** lists every character on the left and shows the one you pick on the right. Type in **find a character**, or pick a role, to list fewer. **+ character** adds one: a new row stands at the top of the list and its form on the right; fill it in and press **add**.

### Details

A character has a name, a description, a role (player, npc, enemy, boss or other), the number of **directions** it faces (1, 2, 4 or 8; the ones that fit how the game is seen are offered, see [Game](app-game.md)), a template, a standing height, a portrait, references and tags, and room for the artist, the licence and notes.

![a character open in the catalog: the catalog's tabs along the top, the list of characters on the left, and Sora's details, with her portrait, name, role, directions and standing height, under the row of her views from details to relations](../figures/place-catalog.png)

The fields you change wait for **save**. Until then the form says *not saved* and the character's row in the list carries a dot. What you typed is kept while you look at another character, another tab or another place, so nothing is lost by wandering off, and closing the window with changes not saved asks first. **revert** puts the form back as it was saved. The template and what the character requires are the exception: those are written at once.

**Standing height** is how tall the character stands in the game's own pixels. It matters because sheets are drawn at all sizes: the frame places bring a character's frames to this height, and the line-up checks against it. You can type it, or take it from what exists: **use median** takes the middle height of the frame sets linked to the character, and **measure the portrait** measures how tall the character stands in its portrait, which works before any frame set is linked.

Under the form, five sections fold to one line each; click a section's title to open or fold it:

- **requires**: the animations this character needs, from its template or added one by one. If you stop requiring an animation that already has work, the work stays in the coverage table, marked *extra*.
- **references**: the pictures the character is drawn from.
- **items**: what it holds or wears (see [Variations and items](#variations-and-items)).
- **frame sets**: the frame sets that belong to the character, and on a character with variations each variation's sets under its name. A click on a set opens it in the frame places, and **in assets →** shows every set of the game, where **by character** draws the same tree (see [Frame sets](app-framesets.md)). A set is given to a character with **belongs to…** on it.
- **from the board**: the idea boards the character came from. A character made on the [idea board](app-board.md) links back to it, with **open on the board →**, and **link a board…** links another.

**remove…** is in the **⋯** menu beside **save**. It first counts what goes with the character (its animation slots, scenes, the items it holds and its sounds) and what is left without it (story steps, dialog lines, cards on boards). Removing an area counts its backgrounds and the story steps that happen there the same way.

### A character's views

A saved character has a row of views under its name:

- **details**: the form above.
- **gallery**: every picture the character keeps, described under [The gallery](#the-gallery).
- **sheets**: a card for each animation, playing, with its status, its number of frames and its speed. A character that faces several ways has a picture for each direction on the card. Click a picture to open the player, or point at it to see which sheet it comes from. Right-click it for the rest: edit its frames, pick them again, open its sheet, open it in a scene, or **assign another file…**. An animation you have not made yet offers **assign a sheet…**: a menu of the animations on your newest sheets, where one click assigns it. Choose **sheet** at the top to see the sheets themselves instead of the animations.
- **scenes**: several sprites animated together, with sounds along the way, such as a sword swing. A card plays its animation while you point at it. Open it for a player that steps frame by frame, **view…** for the full player, and **open in the scene →** to open its frame set in the layers place. You add a scene by name and then choose its file, an animation from your assets.
- **story**: where the story names the character. You see each quest it is in with all of the quest's steps, the ones it is not in dimmed, and what it says, by dialog or by expression. Nothing is edited here: **open the quest**, **open the dialog** and a click on a line go to that place in the [Story](app-story.md).
- **reel**: every animation as a small playing tile, and the one you click big on a stage beside them, standing on the floor with the idle faint behind it. Under it you read how tall it stands, how fast it plays and how much taller or shorter it is than the idle, or than the standing height you set. An animation whose height is off from the standing height is marked. This is checked on looping animations such as idle, walk and run; a jump or an attack is meant to differ. A character with several directions has them above the stage. **edit its frames** opens the frames the animation was made from, and **⋯**, or a right-click on a tile or the stage, has the other ways on: picking its frames again, its sheet, its scene. An animation not made yet is a dashed tile with **assign a sheet…**.
- **sides**: its portrait from every side (see [Sides from the portrait](#sides-from-the-portrait)), or, under **its animations**, one animation from every direction the character faces, each placed where it faces: on one floor for a side view, in a square for top-down, round a diamond for isometric. A side with no file shows the opposite one mirrored, or offers **assign a sheet…**, and **make the missing sides…** opens the cell that makes them.
- **moves**: the character's moves, made from its portrait (see [Moves from the portrait](#moves-from-the-portrait)), with how many of the moves the game needs are done. Each move is a row with its clips; the ones the game still needs are listed from the start and marked **the game needs it**. **render the N missing** renders a clip of each, and **build the sheet →** puts the chosen clips on one sheet that belongs to the character. Click a move's name to change what happens in it or how long it lasts. A character needs a portrait from your assets first; without one, the tab says so and **choose a portrait…** takes you to its details.
- **relations**: the character's ties to the others, grouped by kind, with a small map of them. See [Relationships](#relationships).
- **sounds**: one row for each action, meaning each animation and each sound of its own (*laugh*, *growl*), with its sounds. **missing** shows only the actions with no sound yet.

Click the stage in the reel, or a sprite in the line-up, for a player: one animation large, frame by frame, with onion skin (the frames before and after shown faintly) and the pixel grid. From there you can open the cell, assign another file, or **open in the scene →** to open it in layers.

### The gallery

The gallery holds every picture the character keeps, and each one is a **reference**, **promotional** art or **concept** art. The difference matters: only references are used when new pictures of the character are made (when you generate with a character, or from its card on a board). Promotional and concept art is never sent to a render.

Filter chips show one kind at a time. Drop pictures on the gallery, or use **+ pictures**; they are added as the kind the filter shows, or as references when it shows all. **S · M · L** sets how big the pictures are.

Click a picture to see it large beside the grid. There you can give it a caption, say what it is, make it the portrait with **use as portrait**, show it with **open in assets →**, or **take out of the gallery…**, which removes it from the character only: the picture stays in your assets.

To work on several at once, shift-click a range, or ctrl-click or tick pictures one by one. A bar comes up that sets what they all are, opens them in the assets or takes them out. A double-click opens a picture big in the same viewer the assets use, where the arrows step through the gallery.

The **references** section in the details shows the gallery's references only, and **gallery →** on it opens the gallery.

## Working on a character

### References and the portrait

**+ pictures** opens a picker with the places to look on the left (the character's board, your renders, the assets, frame sets, every board's pictures), the pictures beside them with **from disk…** above for a file from your computer, and on the right the picture you point at with what you picked under it, in order. A star there makes one the new portrait.

### Sides from the portrait

The **sides** tab opens on **the portrait**: the eight sides the character can be seen from, with the back at the top and its portrait in the place it faces. If the portrait does not face the front, click it and set **this picture faces** in the pane. The places the character's directions need are marked **the game needs it** until they have a picture. **its animations**, beside **the portrait**, shows its animations from every direction instead.

Click the empty places you want, then press **render** in the bar at the foot. Each side waits in its own place and the pictures land there. If you want something on all of them, type it in the bar; for one side alone, click the side and use **words only for this side**. The place under the middle, **your own words**, is for a view you describe yourself, such as *from above, looking down*. If the game's view is set in the [Game](app-game.md) place, each side is asked for as that camera sees it.

Click a side that has pictures and the pane shows every take. Click the one to use, and the side shows it from then on. **more** renders that side again, **flip the opposite** makes it by turning the picture of the opposite side around, and **open it** opens the take as a picture of its own.

### Moves from the portrait

The **moves** tab gives the portrait a row for each move: the ones the game needs of the character first, marked **the game needs it**, and any you add. Each row says what happens in the move, shows its clips, and ends with what you can do next.

1. Look through the rows. **+ hurt**, **+ death** and the others under the list add a move, and **+ your own…** adds one the game does not have yet. To take one away, click its name and choose **leave this move out** in the pane.
2. Click a move's name to change it. The pane beside has **what happens**, in a few plain words, its length, and the way the portrait faces. **what is sent…** shows the whole text the clip is asked with.
3. Click **what every move shares** at the top for the things they have in common: the canvas (see [The clip's canvas](app-assets.md#the-clip-s-canvas)), words about the character, and the ticks that keep the camera and the background still.
4. The button in the bar with the pipeline's name opens how the clips render: which image-to-video pipeline, how many clips of each move, and from which seed.
5. Press **render the 5 missing**. The clips land in their rows. You can go on working; **stop** at the end of a row stops that move.

Point at a clip to play it, or click it to see it playing in the pane. The clip with the blue border is the one the move uses: the newest, until you click another. **2 more** asks for more of the same move. If a looping move jumps when it starts over, **find the loop in it** ends it where the first pose comes back. **leave off the sheet** keeps a move's clips but leaves it out of the sheet.

When you are happy, press **build the sheet →**. Each clip is turned into frames, thinned out and cut from its background, and the moves are packed on one sheet. A move that needs you stops and says so, and the others go on. The sheet belongs to the character; **open the sheet →** opens it. **← the moves** brings the rows back.

### Making more from the portrait

**make ▾** beside the portrait has what any picture's menu has in the [Assets](app-assets.md), for this character:

- **edit…** changes the portrait through a pipeline.
- **change view…** renders the portrait from other sides and adds the views you pick to the character's references. How well the views come out depends on the edit pipeline your ComfyUI runs, so the prompt may need adjusting for yours.
- **make moves…** makes the moves the character still owes, a clip each, onto one sheet assigned to it, as a dialog rather than the **moves** tab.
- **recolour…** moves the portrait's colour groups to other colours, as a new picture.
- **missing directions…** lists the animations that lack directions and opens the first of them (see below). It is there for a character that faces more than one way.

These need the portrait to be a picture in your assets. When it is not, the entries stay in the menu, greyed, and say so.

### Making the missing directions

When one direction of an animation is linked to a frame set and others have nothing, the cell's drawer offers to make the rest. For each missing direction you choose how:

- **mirror** flips the opposite direction, which is made at once and waits for your review. It is offered only when the opposite side exists.
- **edit + clip** renders a new view of the character from that side, and then a clip that starts from it.
- **skip** leaves it out.

For the rendered ones the steps are: render the views, tick the one to use for each direction (a click enlarges a view, and **compare N…** lays them side by side), then render the clips. From a clip on, it is the usual build: build sprites from it, pick, cut out, and save the sheet onto the animation.

### Assigning a finished sheet

**Assign to the catalog** puts a kept sheet's animation on a character's animation for the directions you choose. You open it from a sheet's menu in the assets, from the sheet page, or with **all sheets…** in the **assign a sheet…** menu. Choose the sheet, which of its animations, the character, the animation and the directions, then **assign**. When a direction already points at another file the dialog names it, and the button becomes **replace and assign**. Assigning does not change the status.

A new character, asset or background can also be made straight from pictures in the [Assets](app-assets.md) with **add to the catalog…**, or from the idea board.

### Sounds

A character's sounds each belong to one of its animations, starting on a frame of it or as it starts, or are its own, called by the game by a name such as *laugh*. Several sounds on the same action and frame are takes, and the game picks between them.

To put sounds on an animation, open its cell and add them under the frames. Type the frame a sound starts on, and a tick marks it on the strip. In the **sounds** view, **+ sound** on a row takes sound files from disk (**choose files…**), tracks you already keep (**choose from assets…**), or **generate…**. That last one opens a tab in [Generate](app-generate.md) with a prompt written from the character's description and the action; you pick an audio pipeline there and link what you keep afterwards. **a sound of its own** names a new one with its first file or track. While sound effects are on, **make a sound effect →** takes you to the action in the [Sound](app-sound.md) place, where you make one from words, and the character's name at the top there brings you back. An action whose new takes nobody has picked yet says so in the list, with **pick →** beside it. What you add or remove there is kept at once, and a message says so; there is nothing to save.

## Line-up

**line-up** puts every character side by side so you can check two things: does each stand as tall as it should, and do they move at the same pace.

- **one animation** shows one animation of every character on one floor, with a height ruler, and a table beside it: how tall each stands in its file, the standing height you set, its speed and frames. **true scale** draws every file at one zoom, and **same height** scales each to the tallest. **set from file** saves the measured height as the character's standing height.
- **every animation** shows a floor for each animation, with the whole cast across it.

A character is marked as off when its measured height is more than a tenth from its standing height, or when its speed is two or more frames a second from the middle of the group. You can choose which way the characters face, order them by height, name or role, and show one role only. Where a character has only the other side, that one is shown mirrored.

## Relationships

Who is whose mother, sister, rival or mentor. The catalog keeps these ties, so every board and every place that shows the characters agrees on them.

A tie goes from one character to another and reads "from is to's label": *Ember Matron is Fire Mage's mother*. It has:

- a **kind**: family, friend, ally, rival, enemy, mentor, serves or other. The kind decides how the tie is drawn: family is a solid line, friends and allies dotted, rivals and enemies dashed, a mentor or who serves whom solid with an arrow.
- a **label**: a few words of your own, such as *mother*, *older sister* or *rival since the frost festival*.
- **both ways** or **one way**. Sisters and rivals hold both ways and show ⇄; a mother or a mentor holds one way.
- a **note**, in markdown, for whoever writes the story with the two of them.

Two characters have one tie each way, and a tie both ways is their only one. A character cannot be tied to itself. Removing a character removes its ties.

There are two places to work on ties. A character's **relations** view lists that character's ties and has **relate to…**. The **relations** tab shows the characters on one map, and you work it much as you work a board.

### An example: a family and a rival

1. Open the catalog, **characters**, and pick *Ember Matron*. Choose **relations** in its row of views.
2. Choose **relate to…** and pick *Fire Mage*. Under *Ember Matron is their*, pick **family**. Type the label *mother* and choose **one way**. Then press **relate**. The row reads *Ember Matron is Fire Mage's mother*. If you made it the wrong way round, **reverse** in the row's **⋯** menu turns it.
3. Pick *Fire Mage* and choose **relate to…** again: *Snow Fox Noble*, **rival**, the label *rival since the frost festival*, **both ways**. Fire Mage's list now has *Ember Matron* under *family* and *Snow Fox Noble* under *rivals and enemies*, and her small map shows both ties.
4. Open the **relations** tab. The three of them are on the map. Click the dashed *rival ⇄* chip. The panel at the side changes its kind, its label, whether it holds both ways, and its note. It can also turn the tie round with **reverse**, or remove it. Each change is saved as you make it.

On the map, drag a card to move it, and it stays where you put it; **tidy** lays the cards out again. The wheel zooms and dragging the background pans. The chips at the top show only the kinds you pick. A click on a card opens that character.

### Ties drawn on the map

You can tie two characters right on the map, the way you relate two things on a board:

1. Point at a card. A small dot shows on its right edge.
2. Drag the dot onto another card. A dashed line follows the pointer, and the card under it lights up.
3. Let go. A menu asks what kind of tie it is, each kind shown with its line. Pick one and the tie is saved one way, then opened in the panel at the side, where you give it a label, a note, or both ways. **with a label and a note…** opens the full form with both characters filled in instead.

If the two are already tied that way, the app says so and nothing changes. **relate two…** still ties any two characters from a form.

Right-click a tie's line or its chip for its menu: change its **kind**, **reverse** it, make it hold **both ways**, open its **label and note…**, or **remove…** it. Right-click a card to open the character, to relate it to someone through the form, or to take it off the map.

Hold shift and drag on the background to draw a box: the cards it touches are selected, and dragging one of them moves them all. Shift-click a card to add it to the selection or drop it. The small map in the corner shows the whole map; click in it to go there.

### Who is on the map

Beside the map, while no tie is open, is the **cast**: every character of the game, with **find a character** to narrow it. A character tied to someone is on the map; the others wait in the list. Drag a character from the list onto the map to put it there, or onto a card to put it beside that card and tie the two at once. **put on the map** and **take off the map** on each row do the same without dragging. Who is on the map, and where each card stands, is remembered for the game.

### On a board

Put two characters' cards on a board and the tie the catalog has between them shows as a line with a link mark. It is read only there: change it in the catalog. A relation you draw on the board between two characters' cards has **save to the catalog as ▾** in its bar. Pick a kind, or **just this label, as written**, and it becomes a tie in the catalog.

## Variations and items

A **variation** is another form of a character: a fire form, a winter coat, a recolour, the same body holding a staff. It is a character of its own under its base, sharing the base's role, directions and template, with its own name, portrait, gallery, items and animations.

In the character list a variation stands under its base with its own picture and ring. Open a character that has variations, or is one, and a strip of its family sits under its name: the base and each variation, with what each owns. The base is called by what you type in **called among its variations**, or *the base* when you leave that empty. Click one to open it, and every view then shows that one.

Another person, such as a sister or a rival, is not a variation. Make a character of their own with **+ character** and relate the two.

To make a variation without rendering anything, choose **make ▾** and then **fill it in by hand…**. It opens an empty form with **variation of** already set to the base; fill it in and press **add**.

### Making a variation

Choose **make ▾** in the character's head and then **describe it…**, or use **+ a variation…** in the list or the family strip. A bar comes up at the foot of the catalog with the character's picture. Finish the sentence it starts, for example *Moss Imp, but made of embers*, and press **render**. The variation is made at once, named after the first words you typed (rename it in its details), and the character's picture goes through an edit pipeline with your words. The chip beside the button sets how it renders. When the render lands, its first picture becomes the variation's portrait.

For the other ways to start, press **other ways…** in the bar. It opens a dialog with the pictures that go in on the left and what you decide on the right. **start from**, at the top of the left, says where the variation's picture comes from:

- **her picture** renders the base's portrait through an edit pipeline. The base's own prompt is in the box for you to change, and presets such as *fire form* or *winter coat* add their words.
- **a picture I have** uses a picture you already kept. Nothing is rendered.
- **items** renders the portrait together with an item's picture. Both stand on the left, each with what it is and, under it, the pipeline's picture slot it goes into.
- **a recolour** opens recolour on the portrait, which makes the variation, named by the look you save.

Give it a **name**, and in **its own from the start** tick the animations it will have of its own. The rest follow the base. Under them are the prompt, the pipeline and its render options. Close the dialog before you render and all of it is kept for the next time you open it on the same character. **render** (with how many pictures) makes the variation at once and puts its render on the line. You can close the dialog. When the render lands, its first picture becomes the variation's portrait, and all of them wait in the assets for review.

### What a variation owns and what it follows

A variation's **details** are in two halves. **its own** holds its picture, its name, *what is different*, its gallery and its items, which you edit as you would a base's. **follows the base** shows the role, directions, template, the ties and the story, which you change on the base. Its standing height is the base's until you type its own.

For each animation the base needs, a variation either has its own, follows the base, or does not need it. Following costs nothing: the variation simply uses the base's frames. In a variation's **sheets** view, an animation it follows is the base's card, faded and marked *the base's*:

- **make its own** gives the variation its own, planned in every direction.
- **not needed** takes it off the variation's list.
- **needed again** brings it back.

In the **sheets** view, **the family**, beside **play** and **sheet**, shows the whole family against every animation, its picture, gallery, sounds and scenes at once.

In **coverage**, turn **variations** to *shown*, or click the arrow by a base's name, to fold a base's variations out under it. A cell the variation follows is the base's, faded and marked, and is counted nowhere. One it does not need says so. Its own cells are counted in its own ring. **gaps** lists a variation's own animations as a group of their own.

### Items

An item is something a character holds or wears. It is an asset of the catalog, filed under **Item › Weapon**, **Accessory** or **Outfit**. Open it in the catalog's **assets** tab, and in its drawer:

- drag the **grip** to where a hand holds it on the picture;
- choose the slot it is **held in / worn on**;
- say whether it is **usually** attached (its picture rides a point of every animation) or drawn in (it is drawn into the character's frames), and its layer, in front or behind. An outfit is always drawn in.

**who holds it** lists the characters and variations that hold it, and **give it to…** gives it to another.

Every character has an **items** section in its details, with a row for each slot: the item in it, and whether it is attached or drawn in. The slots (main hand, off hand, head, shoulders, back, waist, outfit) are the game's own list, which you change in **setup**.

## Backgrounds

**backgrounds** says what each area needs, layer by layer. An area is a level, an area of the world or a menu of the game; its **kind** says which. The areas are listed on the left; pick one to see its layers in a table, front to back, with the area's own details under them. Click a layer to open it. To see every area against every layer at once, open **coverage** and switch it to **backgrounds**.

**+ area** puts a new row at the top of the list and its form on the right: give it a name and a kind, pick a layer preset if you like, and press **add**. Changes to an area wait for **save** and are kept until then, as a character's are. So are the ones you make in the drawer of a background, an asset or a scene.

A preset, such as *Parallax forest*, makes one background to draw for each of its layers, all starting as missing. Layers the area already has are left alone, and you can add layers one by one as well. A variant of a background, such as *night* or *rain*, gets a row of its own. Click a cell to set its status, link its picture and write notes.

The app does not lay out levels. You put one together outside it, in your engine or in a level editor such as [Tiled](https://www.mapeditor.org/), from the backgrounds and sprites you made here. For Tiled there is a command that writes the tilesets from your pictures: see [tilesets for Tiled](app-terminal.md#tilesets-for-tiled).

## Assets

The **assets** tab holds everything that is not a character or a background: props, items, pickups, projectiles, effects and parts of the interface. They are filed in a tree of types that you edit yourself, such as Sprite › Prop › Furniture. Each type has the status a new asset of that type starts with. Pick a type to list only what is filed under it, or search by name. Click an asset to open its drawer.

Do not confuse this tab with the [Assets](app-assets.md) place in the rail. That place holds the pictures and files themselves. This tab lists the things the game needs, each of which can link to one of those files.

## Gaps

**gaps** lists everything that is not approved yet, grouped by who it is for, with what blocks you first. Directions of one animation that share a status fold into one line, and a line whose frame set is under way says what its next step is.

The same list is the hand-off for an artist. **hand-off…** writes it as Markdown, a page to read with a table for each group, or as CSV, a row for each missing thing for a spreadsheet. You choose how it is grouped, whether it holds the gaps only or everything, and how much of the catalog it covers.

## Setup

**setup** holds the lists the rest of the catalog is built from:

- **animation types**: the master list every character draws from, and whether each loops or plays once.
- **requirement templates**: named sets of animations to apply to a character. A template is live: changing it here changes every character that uses it.
- **layer presets**: the sets of layers applied to an area.
- **item slots**: where items are held or worn.
- **auto-tag rules**: see [Auto-tag rules](#auto-tag-rules).
- **backup**: **download a backup** saves the whole catalog as one file. **restore from a backup…** replaces everything in this catalog with the file, so what is here now is lost.

Pick a list on the left and it fills the rest of the page as a table. To change a row, click it: it opens right there, with **cancel** and **save** under it. Nothing changes until you save. To add one, use the **+** button above the table: an empty row opens at the top, and **add** keeps it. Each row's **⋯** menu holds **remove…**, which asks first and says what still uses it, and for animation types **move up** and **move down**, the order every character's list follows.

## Game export

**game assets…**, in the **export** menu on **coverage**, writes the catalog's finished animations into your game's folder as sprite sheets, and the sounds and recorded lines you picked beside them.

The dialog shows what will be written on the left and your choices on the right.

On the right you choose:

- the **engine**: Godot, Unity or plain files. The line under it says what the one chosen writes. Every engine gets each sheet's picture and its atlas. Godot gets a SpriteFrames resource for each sheet and a file of its own for each sound as well, Unity the `.png.meta` file it cuts the sheet into sprites by, and plain files nothing more, for any other engine.
- the **game folder**. Nothing outside it is written. For Unity, choose a folder under the project's *Assets* folder, not the project itself: Unity shows only what is inside *Assets*.
- what to do with files you changed in the game since they were exported, when there are any: keep the game's, or **replace** them.
- whether to write frame data (pivots, boxes and points), an `assets.json` manifest, a file that lists every sheet exported, and the **sounds and lines** (see [below](#sounds-in-the-export)).

Under **more** is the **id pattern**: the name the game loads each sheet by, and the path it is written to. It is built from four placeholders, `{character}`, `{variation}`, `{animation}` and `{direction}`, and starts as `{character}/{variation}/{animation}_{direction}`, which gives *snow_fox/fire/walk_down*. `{variation}` is empty for a character that has none. Names are written in plain lower-case letters, so *Liška* becomes `liska`. Earlier versions of the app dropped accented letters instead (`li_ka`): such a sheet is now written under its new name, and the old file stays in your game until you delete it. The variations are there too (see below).

On the left, **sheets** lists exactly what goes, a row for each sheet. Above the list, **which sheets** chooses the approved ones only, those to review as well (**+ to review**), or **all**, each with the number of sheets it would list, then a count of how many are ready and how many are held back, and beside it whether to **hold back sets whose height drifts**. Once the game folder is chosen, the **in the game** column says whether each sheet is new there, an update of what was exported last, or changed in the game. The tab **assets.json** shows the manifest it writes. A sheet is held back, unticked, with the reason beside it, when the height of its frames drifts from the character's, when its animation is no longer on its sheet, or when its frame set, or the version of it that is used, is gone. Height counts only for animations that loop, such as a walk: a jump, an attack or a death is meant to stand taller or shorter. You can tick it to export it anyway, as long as its frames are still there. A sheet whose animation was not found then goes out with every frame of the set. A file you changed in the game since it was exported is kept, unless you choose **replace**. A sheet that has not changed is not written again.

What goes into the game is what the app shows you: an animation made on a sheet goes out with the frames that sheet was saved from, and an animation that only names a frame set goes out with the set's current [version](app-build.md#versions). So when you pick, clean or resize a set after its sheet was saved, save the sheet again before you export.

If the list is empty, the usual reason is that no animation made from a frame set is approved yet. A status is set by hand, so approve the animations you want first, or widen **which sheets**.

### Sounds in the export

What you made in [Sound](app-sound.md) goes to the game too. **sounds and lines, with sounds.json** on the right is on until you turn it off, and the game remembers your choice. You see it once the sound place is turned on.

The tab **sounds and lines** lists them, in one group for each folder they go to: a character's sounds, the sounds outside a character, a dialog, a character's lines outside dialogs. Click the arrow before a group to fold it. A sound shows its file, how many takes it has and when the game plays it, such as *from frame 3*. A line shows its words. Several takes of one sound all go, and the game plays one of them at random.

Only what is **in use** goes. When something has takes and you have not picked one, the line above the list counts it and **pick in sound →** takes you there.

A line whose words, direction or voice changed after it was recorded is left out, since the game would say something your script does not. Record it again, or tick it to send it as it is. A sound that starts after its animation has ended goes, with a warning beside it. Point at the word in the last column to read the whole reason.

The tab **sounds.json** shows the list the game gets with the sounds: which sound is on which animation, from which frame, and which recording is which line. In Godot, load the `.tres` of a sound and it picks a take by itself. In Unity and any other engine, your game reads `sounds.json` and plays the takes.

### Variations in the export

A character's variations each get a folder under hers with the same animation names (*snow_fox/fire/walk_down*), so the game can swap one for another. A character with no variations has no such folder: its sheets sit right under its own name (*snow_fox/walk_down*). **variations** chooses **each its own folder** or **the base only**.

An animation a variation follows is named in `assets.json`, pointing at the base's sheet. Tick **write what one follows from the base too** to write a copy into the variation's folder as well. Each row shows the variation's portrait, and a copy says *the base's, copied*. An animation a variation does not need is never written. An attached item is not exported yet.

## Auto-tag rules

A rule adds a tag by itself: "prompt contains fox → tag fox", "kind is clip → clip", "size over 1024 → hires". A rule can look at the prompt, the label, the game, the kind or the size. Rules run when a render is kept, and **run on kept assets** runs them again over everything already kept. They only ever add tags. Removing a rule leaves the tags it already put on.
