# Assets

Assets is where everything [Generate](app-generate.md) made arrives, and where everything the game keeps lives. You come here after a run to decide what is worth keeping, and later to find a picture again, change it, make more from it, or send it on to become a sprite sheet or a catalog entry. To see a render reviewed and kept, watch [Make the character](guide.md#make-the-character) in the guide.

A few words the place uses:

- A **render** is one thing a run made: a picture, a clip or a track.
- An **asset** is any file the game holds here: a picture (a *still*), a clip, a track, a sprite sheet or an animation.
- A new render waits **to review**. **keep** saves it, and there is nothing else to save: what is **kept** is the game's. **drop** puts it aside. A dropped render can be restored, or removed for good.
- A **star** is a separate mark for the ones you like. It changes nothing else.

## Reviewing what you made

**Assets** in the rail carries a count of what waits for review. The place opens on that, grouped by run with the newest first, or on what is kept when nothing waits.

On any tile, **keep** keeps it, and **drop** is in the menu a right-click opens. To decide in bulk, a run's head has **keep these N**, which keeps that run, and **keep shown (N)** in the head of the place keeps everything the search shows. Under **to review**, what you keep or drop leaves the grid at once and the counts move, so what is left is what still waits.

### One picture at a time

**review N →** goes through what waits one picture at a time. The picture is large, its prompt and details are beside it with **drop**, the star, **skip** and **keep**, and the whole queue is a strip along the foot. In the strip a kept picture is green, a dropped one dim and a skipped one grey; click any to go to it. **side by side** shows the next picture too.

Keeping or dropping moves on to the next picture not yet decided. The arrows step one picture each way, so you can go back and on again, and skipping never undoes a keep or a drop. When the last one is decided, the review says how many you kept, dropped and skipped.

### Reviewing one run

When a render finishes, its message offers **review N →** for that run. So do its row on the jobs page and generate's **this run**. The review then holds only what that run made, wherever retries put it, and says the run's name. Its chip **this run only** has an ×: click it to review everything that waits instead.

## Finding your way around

Under the head is a row of filters:

- The review state: **to review**, **kept**, **dropped** or **all**, each with its count. A dropped tile is dimmed, and **restore** in its right-click menu brings it back.
- The kind: **stills**, **clips**, **tracks**, **sheets** and **animations**. **frame sets** shows the game's [frame sets](app-framesets.md) here instead of the assets.
- **from disk**, once you have imported anything, shows what was imported.
- **pipeline**, when more than one made what is listed: **any pipeline**, or tick one or more. Each shows its kind (image, video or audio) and how many it made.
- The search, the sort (**newest first**, **oldest first**, **starred first**), the tile size and the layout.

![the assets showing what is kept: the review states and the kinds as chips with their counts, the search and the layout under them, and the first tiles, a backdrop, an animation, a sheet and two clips, each marked kept, beside an empty details pane](../figures/place-assets.png)

The **layout** decides how the tiles are grouped:

- **by run**: a group for each run, newest first, with its date and generate tab.
- **grid**: no groups.
- **by prompt**: under the prompt that made them.
- **by look**: one group for each character (see [By look](#by-look)).
- **by sweep**, while a sweep exists: one table per sweep, with the same seeds in every cell.

### Tiles

A tile is its picture, one line under it (what it says and **keep**) and its tags. Pointing at a tile shows the star, and at the picture's lower right corner the button to enlarge it. Tiles come in three sizes, **S**, **M** and **L**; at **S** a tile is its picture alone.

**show…** picks what the tiles say here: title, seed, kind, date, size (px), file size, pipeline, tab, kept and star. Your choice is remembered. **reset to defaults** goes back to what settings › tiles and viewer says for every place.

A tile may carry a *busy bg* warning. It means the picture's border is not one flat colour, so removing the background later will leave some of it behind. A magenta or green background may shade a little without the warning, since edit has settings that clear it. *other bg* means the background is flat, but not in the colour you asked for; it can still be removed, though parts of the character in a similar colour may go with it.

A clip's tile plays the clip in place while you point at it, looping and muted (unless you let previews play sound in settings › **playback**), with how far it is at the tile's foot. If your system asks for reduced motion, it plays from the play mark on the tile instead. An animation's tile shows its first frame and plays the same way while you point at it.

### Selecting

Selecting works as it does in a file explorer:

| press                          | what it does                                      |
| ------------------------------ | ------------------------------------------------- |
| click                          | select that one                                   |
| **ctrl**-click                 | add one, or take it out                           |
| **shift**-click                | select everything from the last one up to here    |
| **shift** + arrows             | the same from the keyboard                        |
| **ctrl+A**                     | select all that are shown                         |
| **Esc**, or between the tiles  | select none                                       |

A bar comes up over the grid that can keep, star, tag, export and remove what is chosen, send it to **build sprites →**, and under **more** edit it, compare it, match sizes or add it to the catalog.

### The right-click menu

Right-click a tile for everything you can do with it: **open** it, **open in** another program such as Aseprite or Photoshop, make it **again** with a new seed, make something from it, keep it, star it, add it to the catalog, export it, drop it or remove it. From the keyboard, **shift+F10** opens the same menu.

Right-click one of several you have selected and the menu works on all of them; its first line says how many. What takes only one picture stays in the list, greyed, and says so. **deselect** near the end lets the selection go, as **Esc** does.

The keys beside **keep**, **star** and **drop** work without the menu too, on the one under the cursor or on everything selected with it.

### Seeing them as a list

Next to the tile size are two buttons, a grid and a list. The list shows the same assets as rows of a table, one asset a row, which is handy when you want to compare seeds, sizes or pipelines at a glance. Ctrl+1 goes back to tiles and Ctrl+2 to the list, and the place remembers which you used.

Everything you do with the tiles works the same here. The arrows move up and down the rows, clicks select in the same way, a right-click opens the same menu, Enter opens it and the bar comes up over the rows as it does over the tiles. Pointing at a row shows its **keep** and **drop** at its end.

The columns are what **show…** ticks, in the same order, so ticking **date** adds a **made** column and unticking **seed** takes the seed away. **kept and star** is the state of each row and its star. When the list holds more than one kind, the kind gets a column of its own, and a track plays from its size column, as **p** plays it on a tile. **S**, **M** and **L** set how tall a row is.

Click a column's heading to sort by it, and click again to turn it around. **made** and the star are the sort menu's own newest, oldest and starred first; any other column sorts the rows shown so far, and the sort menu then says **by** that column. Picking newest, oldest or starred in the menu goes back to the usual order.

The layout groups the rows as it groups the tiles. Each run, prompt, look or sweep starts with a heading row that has the same buttons as on the tiles, such as **keep these N** or renaming a look. **by sweep** gives every setting the sweep changed a column of its own.

### The details pane

At the right of the place is a pane that tells you about the asset you are on: its picture, its prompt, its kind, size, seed, pipeline, run, state and file, its star and **keep**, and its tags, which you can add to or take away from here too. **details ↵** [opens it up close](#a-picture-up-close), and **open in** opens a copy in another program, and **show in folder** opens the folder with the file selected.

Move with the arrows or click an asset and the pane follows. Select several and it tells you what they share instead: a strip of the first three, each fact once with **(all)** when they all have it or how many have each, and the tags that are on all of them and on only some. To act on them, use the bar at the foot.

Press **i** to fold the pane away for more room, and **i** again to bring it back. The place remembers whether it is folded.

## Search

There is one search box. Type a word to find it in prompts, tags and labels. Or type a term, a key and a value with a colon between: `tag:idle`, `project:fox`, `pipeline:flux`, `seed:40..60`, `date:week`, `busy:yes`. A finished term becomes a chip, and a minus in front takes away: `-tag:old` hides everything tagged *old*, and `-walk` everything with that word. Put a comma between values to find any of them: `kind:clip,track`. A value with a space goes in quotes: `project:"fox girl"`.

As you type, the box offers the keys, and then each key's values with how many assets hold each. Move with the arrows and take one with **Enter** or **Tab**.

If you mistype a term, its chip turns amber and a line under the box tells you what went wrong. Usually one click puts it right: **use tag:fox**, say, or **take it out**.

**filters** opens the same terms as lists to tick, for when you would rather not type: characters, runs, tags, pipelines and more. Each line tells you what it is set to; click it to open its list. Long lists have a box to find one in, and you can find a run by its day or by words from its prompt. Above the list, choose how your ticks count: **any of** them, **none of** them, and for tags also **all of** them.

**saved** keeps a search under a name and brings it back later (saved under a name you already used, it replaces that search); **save this search…** and **remove a saved search…** are in its list.

## A picture up close

Open a picture with its enlarge button or **Enter** and it takes the place of the list. The places at the left and the bar at the foot of the window stay, and **Esc** or the arrow at the top left brings you back to the very spot you left. The left and right arrow keys go to the next one.

A picture has two views at the top:

- **picture**: the picture itself, with its edits in a line under it and a bar that asks what should change (see [Edit, in the bar](#edit-in-the-bar)).
- **recolour**: its colours, to change (see [Colours](#colours)).

Its sides and its moves belong to a character. **sides and moves…** at the top makes the picture a character first: give it a name and a role, choose whether to open **its sides** or **its moves**, and press **make it**. The character is made with the picture as its portrait, and its page in the [Catalog](app-catalog.md#sides-from-the-portrait) opens. A picture that is already a character's portrait goes straight to that character.

A clip, a track or a sheet opens the same way, with the picture view alone.

The pane at the right says everything known about it:

- **details**: its file (size, file size, kind, when it was saved), its metadata, its tags, its prompt and the parameters it was made with. Each is a line you click to open or fold, and a folded line still says what it holds: the size of the file, the picture's id, the tags, the start of the prompt, the seed and steps. **metadata** is what the app knows the picture by: its id, the render it was kept from, its game, the prompt's row and where the file is on disk, with **copy id**, **copy path**, **copy as JSON** and **show in folder**. The copy at the end of the prompt's line works while it is folded. File and tags are open when the viewer opens; settings › **tiles and viewer** › **open at first** chooses which are. One you open or fold stays so for the next picture, until you close the viewer. A long prompt stops after six lines; **show all** under it opens the rest, and **show less** folds it again.
- **history**: what it was made from and what was made from it (see [History](#history)).
- **made from**: the chain back alone.
- **more like this**: hands its prompt and settings to generate, to make more. It says where the prompt goes: the pipeline that made it, and the tab.

The eye at the top hides the sections you do not want to see. A section with nothing to say is left out. **open in** sends a copy of the file to another program, such as Aseprite or Photoshop. Only the programs that open that kind of file are offered. The **⋯** menu has **open full file**, **add to the catalog…**, **drop** or **restore**, **assign to catalog…** and **remove…**.

### Tags

Tags are short words you put on an asset to find it again. The tag box offers the game's own tags first. If you type a tag in a spelling the game has renamed or merged away, the box tells you how it is written now and adds that one. An asset carries at most 12 tags.

**suggest tags** asks the describe pipeline what is in the picture. The answer comes in three parts: tags picked from the ones the game already uses, words it kept under an existing tag ("said as kimono: kept as robe"), and new tags, listed apart. Nothing is added until you click a tag or **add the N from the list**.

The game's whole list of tags is kept tidy in the [Game](app-game.md) place.

### Compare

**compare** shows two to four renders together. **side by side** gives each a column where you can keep and star it, with its seed and its prompt, and the words the prompts do not share are marked. **overlaid** lays two over each other with a slider, a flicker, or the difference lit.

## By look

The **by look** layout sorts renders into groups that each show one character, which helps when a run mixed several. The describe pipeline reads each picture and the language model sorts them. Tick the pictures to group, or tick none to group everything shown. One run reads up to 300 pictures; the rest wait for the next run. You can stop it between pictures, and what was already described is not described again.

The model also names each look and picks a few tags for it (red hair, blue robe). Those go on the look's pictures together with the look's own tag, so a look can be found in any layout and stays on a picture you keep. Groups can be renamed or merged. Renders that arrived since the last grouping wait under *not grouped yet*, and can be added to the looks there are.

In a look's head, ✕ strikes a tag the model picked. It stays, crossed out, so ✓ can take it back. **+ tag** adds one. Nothing changes on the pictures until you press **apply to N**.

## Import from disk

Pictures and sounds you already have come in as kept assets of the open game. Since you chose the files yourself, there is nothing to review. Pictures can be png, jpg, webp or gif, up to 64 MB each. Sounds can be wav, ogg, mp3 or flac, up to 20 MB each. Clips cannot be imported.

There are three ways in:

- **import…** opens the file chooser.
- Drop files anywhere on the place. It dims and says what the drop will do.
- Paste a copied picture, or files copied in your file manager.

The files are kept at once, and a message says how many came in. A file the game already holds is not copied twice. One that cannot come in is named with the reason, and the others still come in. A file is taken for what it is, not for what it is called: a jpg named `.png` comes in as the picture it is, and a text file named `.wav` is refused as *not a sound*.

Many files go in twenty at a time, or fewer when they are large, with a row on the jobs page while they do. If the import fails part-way, or you **stop** it from the jobs page, what came in before is kept and shown, and a message says how many files were left.

Afterwards the **from disk** chip, or `imported:yes` in the search, shows what was imported. Opened, such a file says *from disk* and the day it came.

Settings › assets › **import** chooses what import takes (pictures, sounds). It can also **list the files first**: then a dialog shows each file and whether it is new, lets you give tags to all of them, and keeps nothing until you press **import**.

## Copy from another game

**copy from another game…** shows what another game keeps, to tick and copy here. Choose the game at the top, search if there are many, and tick the pictures you want, or **tick all** to take every one shown. The column on the right shows the picture you point at with its prompt, and the ones you have ticked so far; click one there to leave it out. Each copy is a file of this game's own, with its name, prompt, star and tags, so what you later edit or remove in one game leaves the other as it was. A sheet brings its animations along.

A picture this game already keeps is not copied again, and nothing you changed about it here is touched. The one exception is a picture copied by an early version of the app, which still uses the other game's file: copy it again and it gets a file of its own, with everything else about it kept. The message at the end says how many were copied and how many were already here. If the picture was edited in the other game since, it is a different picture now and comes in beside the first.

While this is your only game, the button is off and says **no other game yet**.

## Clips and tracks

### Clips

A clip starts playing as it opens, at the volume every player shares, or muted if settings › **playback** says a clip opens muted. If your system asks for reduced motion, it waits for play. If it cannot start with sound, it plays muted with mute lit: press it to hear the clip.

The player sits under the clip, as wide as the clip (never narrower than a comfortable row of controls). It steps frame by frame (**,** and **.**), plays at a quarter, half, normal or double speed, loops, and has a volume slider beside mute. Zoom and full screen sit on the clip's top-right corner. Point at the seek bar to see that frame above it, with its number and time. Drag the bar's two ends to set a range (or press **[** and **]** at the frame shown); loop then plays the range.

From a clip you can:

- **decode frames…**, which reads the clip's frames, or the range's, into a new frame set (a group of frames you work on together). It asks first: the set's name, the range in seconds, at most how many frames, and whether [Pick](app-pick.md) starts on the frames it suggests or on every frame. Above the questions it says how long the clip is, its frame rate and how many frames it has, and the bottom line says how many frames you will get. Press **decode · go on to pick →** and Pick opens on the new set, where you choose the ones to keep. A line at the top says what was made. From there **change the range…** brings you back to this player to set the range again, and **remove** takes the set away and brings you back here. If you made a set from this clip before, the line also offers **or a new version of** that set, so your picks go into it instead.
- **save this frame to assets**, which saves the frame shown as a new picture. It waits for review like any render.

The clip's right-click menu has **decode frames…** too, for the whole clip.

When you tick **on to a sheet** in that dialog, it goes on past the frames. It picks frames as the pick page would, by default a set number for the movement the set's name says, then removes the background and packs the sheet, each step with the settings you last used there. It stops at the first step that needs you, for example when too few frames stand out or the heights differ, and opens that step.

### Tracks

A track's tile is its waveform, marked *sung* or *instrumental*, with its length. Point at it for a play button, or press **p** to play the track under the cursor. Click the waveform to jump to that point. Opened, it plays the track and shows the song's caption and lyrics, in one column of reading width. The track player has the same volume slider as the clip player: there is one volume for every clip and track, set in either or in settings › **playback** (see [Sound](app-shell.md#playback)).

### One thing heard at a time

Starting a track, or a clip with its sound on, pauses whatever was playing before, and going back stops what it played. A clip playing muted under the pointer does not stop a track. If you let previews play sound in settings › **playback**, a preview stays silent while anything else is heard.

## Sending work on

- **build sprites →** copies the chosen renders into a frame set, the frames a sprite sheet is built from, and opens it in pick, edit or the sheet, as you choose. The selection bar asks for the set's name and where to go next, then **build the set**. The frames come in the order you selected the pictures, and each picture shows its number while the bar is open; select another to add it at the end. If the name is already a set's, the bar asks whether to add to it, replace it or pick a new name. **other ways…** opens a dialog with more: the frames as they will arrive fill the left side as tiles (**S**, **M** or **L**), and the choices stand on the right: the name, what to do if it is taken, another order, and **check they match**, which asks your game's describe pipeline whether the pictures all show the same character. A frame that differs is marked where it stands; **differ** beside the count shows only those, each with the reason and **leave out**. The check reads every picture, 32 at most at a time, one batch after another; the bottom of the dialog says which batch it is on, and each batch is compared within itself. A frame set is made of pictures, so clips chosen among pictures are left out, and a message says so. One clip chosen by itself is decoded at once into a set named after the clip's prompt, without the questions **decode frames…** asks, and [Pick](app-pick.md) opens on its frames.
- **add to the catalog…** makes a character, an asset or a background from the pictures (see [Catalog](app-catalog.md)). A character takes every picture: one is the portrait and the rest are its references. An asset or a background takes one. **Describe from the portrait** fills in the description for you. If you close the dialog before you make it, what you filled in stays with those pictures. The catalog then opens on what was made.
- **assign to catalog…**, on a kept sheet or animation, puts it on a catalog character's animation.
- **export** opens a menu of three ways out. **download a zip** saves the files at once, with a list of each one's prompt, seed, star and tags. **copy to a folder…** writes the same files into a folder on this computer, which you choose in your system's folder window. **contact sheet…** is the one way that asks first: how many columns, how big each picture, and what goes under each (prompt and seed, the seed only, or nothing). It downloads one picture with all of them in a grid; clips and tracks are left out, and the list of prompts and seeds is kept inside the picture. To see who is taller than whom, choose **one scale** instead: [the figures stand side by side](#who-is-taller). To make a frame set of them, use **build sprites →** beside it.

### Who is taller

Two pictures of people say nothing about their heights: each fills its own picture. Choose cut-out figures, rendered or brought in from elsewhere, then **export**, **contact sheet…**, and **one scale** as the layout, and they stand on a line together. The one you name under **measured against** stands first, and its height runs as a dashed line behind all the others.

The table lists every figure with where its head begins and where its soles are, counted in rows of the picture from the top. Both are found for you, as the highest and the lowest row anything shows in. That is wrong for a crown, a raised sword or somebody in the middle of a jump, so correct the number there; empty the field to have it found again. **how tall** is the height beside the first one's, so type 125 for somebody a quarter taller. Until you do, each is as large as it was drawn.

A picture that still has its background cannot stand there. The dialog says which one it is, and the sheet waits until you leave that picture out or [cut it out](#changing-a-picture-and-making-from-it).

## Changing a picture and making from it

What a picture can become is one list. Select a picture and the bar at the foot has it as **edit** and **recolour**; a tile's right-click menu has the same two. Sides and moves are a character's, so here they start from **sides and moves…** on the picture's page (see [A picture up close](#a-picture-up-close)). The catalog's portrait has them as **edit…**, **change view…**, **make moves…** and **recolour…**; a board picture's right-click menu has **edit…** and **recolour…**. An entry that cannot run on what is chosen stays in its place, greyed, and says why: recolour, a view and moves take one picture, and none takes a clip, a track or a sheet.

The dialogs that render close when the renders start, so you can go on working. The jobs page follows them and leads you back to the results. Close one before you render and nothing you wrote is lost: open it on the same picture again and your words are there.

### Again, with a new seed

When a render is nearly right, ask for it once more. Press **R** on it, or right-click it and choose **again, new seed**; with the picture open, the button is at the top of its details, beside **keep**. It works for pictures, clips and tracks.

Nothing is asked. One more goes on the render line at once, with the same words, pictures, pipeline and settings and a new random seed, and its tile appears beside the first. Until it is done, that tile shows the first picture dimmed, with how far the render is over it; press **stop** on it, or **undo** in the note, if you did not mean it.

Two things can stand in the way. A picture from your disk, a recoloured copy or a turned one was not made by a pipeline, so the entry is greyed and says so. And if a picture the render was made from has been removed, a note tells you.

### Again, with other words

Sometimes the seed is fine and the words are not. Click the render: the details pane at the right shows its prompt in a box. Change the words and click **render these words →**. One more goes on the render line with your words, and everything else as it was: the same pipeline, the same start picture and the same size. The button stays grey until the words differ from the ones it was made with. **again, new seed** beside it asks for it with its own words.

With one render selected, **again…** in the bar at the bottom does the same: the details pane opens with the cursor in the words.

On the jobs page, a render asked again says its pipeline and its words, and **its picture in assets →** takes you back to the render it is one more of.

### More like this

To make more of something you like with new words, right-click it and choose **more like this…**, just under **again, new seed**. Its prompt goes to the prompts step of the pipeline that made it, as a new row you can change before you render. If a generate tab is already on that pipeline, the row goes there; otherwise a new tab opens on it. Its settings go along too: the size, a clip's length and steps, and whatever else was changed for it. They take the place of the settings that tab had. Only the seed stays behind, so what comes out is new. When the pipeline starts from a picture, the picture goes along; for a clip, that is the picture the clip was made from.

The prompts step opens with the row marked **from assets**, and a message says which row it is, with **render it** to render it at once. It works for pictures, clips and tracks. With several selected, the menu says **more like these N…**: each gets a row, in a tab on its own pipeline. If the pipeline that made it is no longer in the game, the row goes to a tab of the same kind, and the message says so.

### Turn, flip or crop

Open the picture. The strip at its foot turns it left or right, flips it left to right or upside down, and crops it: drag a box, then press **crop** or **Enter**; **Esc** gives up. Each step shows on the picture at once, and **undo** takes the last one back.

Then choose how to keep it:

- **save as a new asset** keeps a new picture made from it (*name · edited*). The original is untouched.
- **replace this one…**, for a kept picture only, asks first and then puts the change in its place. Its star, its tags and whatever uses it stay. The old picture waits in *dropped* as *name · before*, so you can restore it if you want it back.

### Before and after

When a picture was made from another one, say an edit, a variant or a new view of a character, the strip at the foot of the picture also has **show**:

- **this** shows the picture alone.
- **before / after** lays the picture it was made from under it, with a line across. Left of the line you see the picture before, right of it after; drag the handle on the line, or use the arrow keys on it, to slide between the two.
- **side by side** shows the two next to each other at the same scale.

Press **c** to turn **before / after** on and off, or hold **space** to see the picture it was made from for a moment. Your choice stays as you step to the next picture. A picture made from nothing but its prompt has no **show**, since there is nothing to compare it with.

### The editor, for one picture

**open in the editor →**, at the top of an open picture, opens it alone in the [frame editor](app-edit.md), with every tool and its undo. A row over the picture turns and flips it, and **crop** draws a box that is cut as the picture is kept. **save as a new asset** and **replace this one…** keep it as the strip does and bring you back to the picture. **back to the assets** leaves without keeping.

### Match size

A character can come out bigger in one picture than in another, for instance in frames of a clip that zoomed in. **match size to…** (the ruler, in the editor) scales the picture so its character is as tall as in another picture, or as tall as the catalog character's standing height. The picture keeps its size and the feet stay where they were. Room that opens is see-through, and what passes the edge is cut. The two pictures stand side by side, a line at the top of each character. A picture need not be cut out first: on a plain background the character is found by itself. When it cannot be told from its background, the app says so and scales nothing: cut the background out, then match. Until you pick the reference, its place holds **choose from assets…**; for a character from the catalog it starts filled with one of that character's pictures, and the others wait in a strip underneath. **choose another…** swaps it.

For two pictures there is a quicker way. Click the one that has the right size, ctrl-click the other, and choose **match size to one picture…** in the bar's **more**. The bar then says how tall the first one is, and **make it 412 px** (or whatever that height is) makes a new picture of the other at that height.

With more pictures selected, or after **other ways…**, a dialog does the same for all of them at once. Each keeps its own size, its character goes to the reference's height, and a picture already that tall is left as it is. Keep them as new assets or in their place.

### Edit, in the bar

Select a picture and press **edit** in the bar at the foot, or right-click it and choose **edit**. The bar now takes your words: say what should change, such as "seen from behind" or "holding a staff", and press **Enter**. The rest of the picture stays.

Tiles appear beside the picture while the results render, and the results land in the same places, to review. The bar stays for your next change. **Esc** brings the bar's actions back, and words you have not rendered yet wait with the picture. With several pictures selected, the same words go to each, and the button says how many pictures that makes.

**+** adds a reference picture, when the pipeline takes one: a staff to hold, a style to follow.

The button beside it says how it renders: the pipeline, how many results of each picture, and any setting you changed. Press it to choose:

- **pipeline**, **pictures** (how many of each), **seed** and **longest side sent**.
- **snap to its colours**, and **skip the prompt enhancer** when the pipeline has one.
- **more** holds the pipeline's own settings, such as steps, cfg and sampler. **put it back** returns the changed ones to what the pipeline has saved.

#### A change, or the whole prompt

Before your words, the bar asks what they are. **a change** is what you have read so far. For one picture there is also **whole prompt**: point at it, and a card shows the prompt the picture was made with, which you can read and **copy**.

Press **whole prompt** and that prompt is in the bar for you to rewrite. Under it stands what you changed, and **put it back** returns the original. What you write there is sent exactly as it is. The words on the other side wait for you, so you can go back and forth.

Some pipelines have a model that turns a short change into a whole prompt. You can have it write that prompt first and read it before anything renders:

1. Type your change, then point at **whole prompt**.
2. Press **write it with my change** on the card. It is often ready in seconds, but it can take a few minutes: the first time, because the model has to load, and whenever the model does not make sense of your words. Say it as a request, such as "put a wooden staff in her hand" rather than "holding a wooden staff", and it goes faster. **stop** gives up on it.
3. Read what it wrote. **write it again** asks for another, and **copy** takes it with you.
4. Press **render**, and exactly that prompt is used. To change it first, press **whole prompt**: it is in the bar.

If you type a different change, the written prompt no longer fits it and is not used. With the result open, **details** shows both what you asked and the prompt written from it.

With several pictures selected, only a change can be asked, since each picture has a prompt of its own.

If ComfyUI is not running, the bar says so, and **connections…** takes you to its settings.

The picture itself is never changed. Each result is linked to the picture it came from.

### An edit's results

In the **by run** layout, the results of one edit or one variant are a group under a band that names the picture they were made from, with its thumbnail. On the band:

- **again, with changes…** opens a dialog on the same picture, with the words you asked with, to change and render again.
- **drop the rest** drops what you did not keep.
- **keep these N** keeps what still waits.

**see the edits…** and **see the variants…** on the jobs page lead here.

### Colours

The **recolour** view shows the picture large beside its colours, gathered into groups by hue: a robe, a skin, an outline. Pick a group in the list, or by clicking it in the picture. Then choose the colour it becomes, or turn its hue, saturation and lightness. The picture changes as you drag.

**undo** takes the last change back, and **hold to see before** shows the picture as it was for as long as you hold it. **save a copy** makes a new picture, tagged `recolour` and linked to this one, which stays as it is. A look you name is kept with the game, to use again on related pictures. For a picture of a catalog character you can also add a variant in the catalog with the new picture as its portrait, and recolour the character's frame sets the same way.

On a board and in the catalog the same work opens as **recolour…**, where **keep the recolour** makes the new picture.

### Change view

A character's sides are made on its **sides** tab in the [Catalog](app-catalog.md#sides-from-the-portrait). From a run's results and the portrait's **make** menu in the catalog, the same thing is a dialog, **change view…**. Choose the sides on the direction pad; every side you choose gets a row for its own words, and **+ another direction…** adds a direction you name yourself. Once the views are rendered, tick one for each side. **keep N in assets** keeps your picks, and **keep and make clips…** goes on to a clip from each side, since every side is animated on its own.

### Make moves

A character's moves are made on its **moves** tab in the [Catalog](app-catalog.md#moves-from-the-portrait). From a run's results, a frame set or the portrait's **make** menu in the catalog, the same thing is a dialog, **make moves…**. It takes one picture and renders a clip for each move (idle, walk, and the rest of the game's animation types) through an image-to-video pipeline such as MiniMax H3. It asks in two steps, and ends with the clips packed on one sheet.

**Step 1, the picture.** The left side shows the clip's canvas with the picture inside it at its own size. On the right you set the canvas (see [The clip's canvas](#the-clip-s-canvas)), which way the picture faces, and what every move shares:

- **the character, said in every move**: words that describe the character. They can be read **from its prompt** (the picture's own) or **from the catalog** (the character's description), or left at **none**. Either way you can edit them.
- **not wanted, in every move**, when the pipeline has a negative prompt: what no clip should show.
- how many clips to make of each move, and **start from its seed**.

**keep these as the game's moves setup** makes the next character's dialog start the same way, canvas included.

**Step 2, the moves.** **next: the moves…** opens the list of moves, under one line that sums the picture up, with **← change** to go back. Each move is a row: a tick, whether it loops, its length, and **how it moves** in a few plain words. Four ticks add to every move: the camera does not move, the character stays in place, the whole body is in frame, and the background is plain white.

A move's row unfolds, by its chevron or with **show what is sent for each**, to **what is sent**: the whole text its clip is asked with, put together from the character's words, how it moves and the four ticks. Change it and it is yours for that move, and the parts stop rewriting it. **back to the parts** returns it. When the pipeline has a negative prompt, **not wanted** says what this one move's clip should not show.

**write all for H3** has the language model turn every ticked move, the character's words and the ticks into the three parts MiniMax H3 reads: the picture and what moves, the sound, and the music. Each row's fold then holds that text, which is sent as it is and which you can change. **write for H3** and **write again** do one row, and **back to the plain words** drops the H3 text.

**Picking the clips.** When the clips land, there is a column for each move. Point at a clip to play it where it is, tick its corner to pick it, and click it to enlarge it in the viewer. **compare N…** in a move's head plays its clips side by side. Each clip says its seed and length. A looping move shows how far its last frame is from its first, and when that is far, **find the loop in it** ends the move where the first pose comes back.

**keep N in assets** keeps the picks. **keep and build the sheet…** goes further: it extracts, picks and cuts out each clip and packs the moves onto one sheet. A move that needs you stops and says so, and the others go on. Afterwards the moves can be assigned to a character in the catalog.

### Render options

Edit… (either way), change view, make moves and a frame set's edit share one fold of render options under their own fields: how many seeds, and the ticks below where the maker has them. Folded, its line says what is set. A **?** after a tick says what it does and opens this section.

A seed is the number a render starts from: the same seed with the same words gives the same picture. Asking for 1, 2, 4 or 8 seeds gives you that many results to choose from.

#### Longest side sent

> help: A big picture is sent to the pipeline smaller, its longest side this long. A Qwen edit keeps the character best with 1024 px or less going in; your picture stays as it is.

Edit…, change view and a frame set's edit can send a big picture smaller. Each choice says the size it gives your picture, such as *1024 px · 796×1024* for a 1792×2304 one, and **as it is** sends it unchanged; a picture already small enough is never made larger. The choice is remembered for each pipeline, and a Qwen-Image pipeline starts at 1024 px. Folded, the line says *sent at 1024 px*, and the picture under **what goes in** carries a small label, such as *1792×2304 → sent at 796×1024*.

What comes back is the size sent, unless you type a size in **size back**. A Qwen-Image 2.1 edit always answers at the size it was sent, so for it the longest side is the size of the results.

#### Background

> help: The colour asked for behind the character, so it is easy to remove afterwards, or the background the picture has now.

It starts at the colour set in settings › **ComfyUI**, magenta unless you changed it, and a choice here is for these renders only. **Keep its background** asks for nothing, and is what **change a colour…**, **remove…** and **fix hands** start from, since they change only a part of the picture. If your words name a background, they win. A picture that is already cut out is laid on the colour before it is sent.

Make moves shows **the picture's own** instead: a clip begins with your picture, so it keeps that background. To get clips on magenta, make the picture on magenta first. [Background colour](app-generate.md#background-colour) says more about which colour to choose.

#### Start from its seed

> help: The first result starts from the seed the picture was made with, and the others follow it, so the results stay closest to the picture.

The tick is offered only when the picture has a seed. It is off, and says why, for a picture whose seed is too high to count on from.

#### Snap to its colours

> help: Every result is moved to the source picture's colours, so it keeps them exactly, at the cost of smooth shading.

The colours are the picture's 16 colours, and results are snapped to them the way a palette's snap works in generate. It suits a picture of few, flat colours; a softly shaded one loses some of its shading. Clips are not snapped.

#### Skip the prompt enhancer

> help: A pipeline such as a Qwen-Image 2.1 edit has a model rewrite the instruction before every picture. Skipped, your words go as they are, and it is faster.

The tick shows only for a pipeline that has such a model. Leave the tick off, so the enhancer runs, when a short instruction should be filled out for you.

### The clip's canvas

> help: Each clip is rendered at the canvas's size. Give the character room to reach or jump; the picture is never scaled or cut.

In make moves, **as the picture** keeps the picture's own size, and is what you get if you change nothing. **square**, **16:9** or your **own** width and height give the character room to reach, walk or jump. The canvas is never smaller than the picture.

With a larger canvas, two more settings appear. **where the character sits** places the picture on the canvas, with the feet on the bottom edge unless you move it. **fill** says what is round the picture: its corner colour, so the room and the picture are one background, white, or transparent. Most clip pipelines see transparent as black.

## History

Every render, kept picture and frame set remembers what it was made from. Open one, and its **history** shows the chain back to the first prompt, and what was made from it since. Every step in it opens.

## Removing

**remove…** is the last, red entry of a tile's right-click menu and of the selection bar. It asks first, and the question says whether the catalog or a board still uses what you are removing, since those would be left with a missing picture or sound. A frame set built from a picture keeps its frames. A render that is removed is deleted with its file. A kept item is forgotten, and its file stays on disk. If you copied a picture to another game in an older version of the app, that game still shows this game's file: the file then stays on disk too, and the question says so.

Dropping is the gentler choice: a dropped render is out of the way and can be restored from the **dropped** state.

## Keys

In the grid:

- the arrows move
- **k** or **Space** keeps
- **d** drops
- **s** stars
- **x** selects
- **p** plays a track
- **Del** removes, after asking
- **Enter** opens the details
- **Esc** clears the selection
- **-** and **=** change the tile size

In the review:

- **k** keeps
- **d** drops
- **s** stars
- **→** skips and **←** goes back
- **Esc** returns to the assets

Both sets can be rebound in settings › keys.
