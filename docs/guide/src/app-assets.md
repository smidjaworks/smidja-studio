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

When a render finishes, its message offers **review N →** for that run. So do its card in the jobs bar and generate's **this run**. The review then holds only what that run made, wherever retries put it, and says the run's name. Its chip **this run only** has an ×: click it to review everything that waits instead.

## Finding your way around

Under the head is a row of filters:

- The review state: **to review**, **kept**, **dropped** or **all**, each with its count. A dropped tile is dimmed, and **restore** in its right-click menu brings it back.
- The kind: **stills**, **clips**, **tracks**, **sheets** and **animations**. **frame sets** shows the game's [frame sets](app-framesets.md) here instead of the assets.
- **from disk**, once you have imported anything, shows what was imported.
- **pipeline**, when more than one made what is listed: **any pipeline**, or tick one or more. Each shows its kind (image, video or audio) and how many it made.
- The search, the sort (**newest first**, **oldest first**, **starred first**), the tile size and the layout.

![the assets showing what is kept: the review states and the kinds as chips with their counts, the search and the layout under them, and three tiles, an animation, a sheet and a still, each marked kept](../figures/place-assets.png)

The **layout** decides how the tiles are grouped:

- **by run**: a group for each run, newest first, with its date and generate tab.
- **grid**: no groups.
- **by prompt**: under the prompt that made them.
- **by look**: one group for each character (see [By look](#by-look)).
- **by sweep**, while a sweep exists: one table per sweep, with the same seeds in every cell.

### Tiles

A tile is its picture, one line under it (what it says and **keep**) and its tags. Pointing at a tile shows the star, and at the picture's lower right corner the button to enlarge it. Tiles come in three sizes, **S**, **M** and **L**; at **S** a tile is its picture alone.

**show…** picks what the tiles say here: title, seed, kind, date, size (px), file size, pipeline, tab, kept and star. Your choice is remembered. **reset to defaults** goes back to what settings › tiles and viewer says for every place.

A tile may carry a *busy bg* warning. It means the picture's border is not one flat colour, so removing the background later will leave some of it behind.

A clip's tile plays the clip in place while you point at it, muted and looping, with how far it is at the tile's foot. The file is loaded only then. If your system asks for reduced motion, it plays from the play mark on the tile instead. An animation's tile shows its first frame and plays the same way while you point at it.

A long list draws only the pictures near what you see. The rest fill in as you scroll to them.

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

Right-click one of several you have selected and the menu works on all of them; its first line says how many. What takes only one picture stays in the list, greyed, and says so.

The keys beside **keep**, **star** and **drop** work without the menu too, on the one under the cursor or on everything selected with it.

### Seeing them as a list

Next to the tile size are two buttons, a grid and a list. The list shows the same assets as rows of a table, one asset a row, which is handy when you want to compare seeds, sizes or pipelines at a glance. Ctrl+1 goes back to tiles and Ctrl+2 to the list, and the place remembers which you used.

Everything you do with the tiles works the same here. The arrows move up and down the rows, clicks select in the same way, a right-click opens the same menu, Enter opens the viewer and the bar comes up over the rows as it does over the tiles. Pointing at a row shows its **keep** and **drop** at its end.

The columns are what **show…** ticks, in the same order, so ticking **date** adds a **made** column and unticking **seed** takes the seed away. **kept and star** is the state of each row and its star. When the list holds more than one kind, the kind gets a column of its own, and a track plays from its size column, as **p** plays it on a tile. **S**, **M** and **L** set how tall a row is.

Click a column's heading to sort by it, and click again to turn it around. **made** and the star are the sort menu's own newest, oldest and starred first; any other column sorts the rows shown so far, and the sort menu then says **by** that column. Picking newest, oldest or starred in the menu goes back to the usual order.

The layout groups the rows as it groups the tiles. Each run, prompt, look or sweep starts with a heading row that has the same buttons as on the tiles, such as **keep these N** or renaming a look. **by sweep** gives every setting the sweep changed a column of its own.

### The details pane

At the right of the place is a pane that tells you about the asset you are on: its picture, its prompt, its kind, size, seed, pipeline, run, state and file, its star and **keep**, and its tags, which you can add to or take away from as in the viewer. **details ↵** opens the viewer, and **open in** opens a copy in another program. When Smidja Studio runs in its own window rather than in a browser, you also get **show in Explorer**, which opens the folder with the file selected.

Move with the arrows or click an asset and the pane follows. Select several and it tells you what they share instead: a strip of the first three, each fact once with **(all)** when they all have it or how many have each, and the tags that are on all of them and on only some. To act on them, use the bar at the foot.

Press **i** to fold the pane away for more room, and **i** again to bring it back. The place remembers whether it is folded.

## Search

There is one search box. Type a word to find it in prompts, tags and labels. Or type a term, a key and a value with a colon between: `tag:idle`, `project:fox`, `pipeline:flux`, `seed:40..60`, `date:week`, `busy:yes`. A finished term becomes a chip, and a minus in front takes away: `-tag:old` hides everything tagged *old*.

As you type, the box offers the keys, and then each key's values with how many assets hold each. Move with the arrows and take one with **Enter** or **Tab**.

**filters** opens the same terms as rows of chips to click, for when you would rather not type. **saved** keeps a search under a name and brings it back later; **save this search…** and **remove a saved search…** are in its list.

## The viewer

Open a picture (its enlarge button, or **Enter**) to see it large with everything known about it:

- **details**: what you can do with it, then its file (size, file size, kind, when it was saved), its tags, its prompt and the parameters it was made with.
- **history**: what it was made from and what was made from it (see [History](#history)).
- **made from**: the chain back alone.
- **more like this**: hands its prompt to generate, to make more.

The eye at the top of the viewer hides the sections you do not want to see. A section with nothing to say is left out. **open in** sends a copy of the file to another program, such as Aseprite or Photoshop. Only the programs that open that kind of file are offered. The viewer's **⋯** menu has **open full file**, **drop** or **restore**, **assign to catalog…** and **remove…**.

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

Pictures and sounds you already have come in as kept assets of the open game. Since you chose the files yourself, there is nothing to review. Pictures can be png, jpg, webp or gif, up to 12 MB each. Sounds can be wav, ogg, mp3 or flac, up to 20 MB each. Clips cannot be imported.

There are three ways in:

- **import…** opens the file chooser.
- Drop files anywhere on the place. It dims and says what the drop will do.
- Paste a copied picture, or files copied in your file manager.

The files are kept at once, and a message says how many came in. A file the game already holds is not copied twice. One that cannot come in is named with the reason, and the others still come in. A file is taken for what it is, not for what it is called: a jpg named `.png` comes in as the picture it is, and a text file named `.wav` is refused as *not a sound*.

Many files go in twenty at a time, with a row in the jobs bar while they do. If the import fails part-way, or you **stop** it from the jobs bar, what came in before is kept and shown, and a message says how many files were left.

Afterwards the **from disk** chip, or `imported:yes` in the search, shows what was imported. In the viewer such a file says *from disk* and the day it came.

Settings › assets › **import** chooses what import takes (pictures, sounds). It can also **list the files first**: then a dialog shows each file and whether it is new, lets you give tags to all of them, and keeps nothing until you press **import**.

## Copy from another game

**copy from another game…** shows what another game keeps, to tick and copy here. A copy brings the same file with its prompt, stars and tags.

## Clips and tracks

### Clips

A clip starts playing as it opens. If your system asks for reduced motion, it waits for play. If the browser will not start it with sound, it plays muted with mute lit: press it to hear the clip.

The player steps frame by frame (**,** and **.**), plays at a quarter, half, normal or double speed, loops, and zooms. Point at the seek bar to see that frame above it, with its number and time. Drag the bar's two ends to set a range (or press **[** and **]** at the frame shown); loop then plays the range.

From a clip you can:

- **pick frames from…**, which reads the clip's frames, or the range's, into a new frame set (a group of frames you work on together) and opens [Pick](app-pick.md) on it, where you choose the ones to keep. A line at the top says what was made. From there **change the range…** brings you back to this player to set the range again, and **remove** takes the set away and brings you back here. If you made a set from this clip before, the line also offers **or a new version of** that set, so your picks go into it instead.
- **every frame as a set…**, which takes all the frames in the range as a frame set.
- **save this frame to assets**, which saves the frame shown as a new picture. It waits for review like any render.

When you take every frame as a set, **on to a sheet** goes on past the frames. It picks the frames that stand out, removes the background and packs the sheet, each step with the settings you last used there. It stops at the first step that needs you, for example when too few frames stand out or the heights differ, and opens that step.

### Tracks

A track's tile is its waveform, marked *sung* or *instrumental*, with its length. Point at it for a play button, or press **p** to play the track under the cursor. Click the waveform to jump to that point. The viewer plays the track and shows the song's caption and lyrics.

### One thing heard at a time

Starting a track, or a clip with its sound on, pauses whatever was playing before, and closing the viewer stops what it played. A clip playing muted under the pointer does not stop a track.

## Sending work on

- **build sprites →** copies the chosen renders into a frame set, the frames a sprite sheet is built from, and opens it in pick, edit or the sheet, as you choose. You give the set a name and an order, and say whether it is a new set, adds to one or replaces one. **check they match** asks the describe pipeline whether the pictures all show the same character, so you can leave an odd one out. A frame set is made of pictures, so clips chosen among pictures are left out, and a message says so. One clip chosen by itself opens the pick dialog on its frames instead (see [Pick](app-pick.md)).
- **add to the catalog…** makes a character, an asset or a background from the pictures (see [Catalog](app-catalog.md)). A character takes every picture: one is the portrait and the rest are its references. An asset or a background takes one. **Describe from the portrait** fills in the description for you. The catalog then opens on what was made.
- **assign to catalog…**, on a kept sheet or animation, puts it on a catalog character's animation.
- **export** offers four ways out: a zip with the files and a list of each one's prompt, seed, star and tags; a copy to a folder on this computer; a contact sheet, which is one picture with all of them in a grid (clips and tracks are left out, and the list of prompts and seeds is kept inside the picture); or on to the build half as a frame set.

## Changing a picture and making from it

What a picture can become is one list, the same wherever a picture is: **edit…**, **change view…**, **make moves…** and **recolour…**. It is in a tile's right-click menu as **make from this picture**, and it is in the selection bar's **more**. The catalog's portrait and a board picture's right-click menu have it too. An entry that cannot run on what is chosen stays in its place, greyed, and says why: a view and moves take one picture, and none takes a clip, a track or a sheet.

In the viewer the list is **change it · make from it**. One button repeats the way you used last (**edit…**, until you use another), and its arrow lists every way, grouped as *change it*, *make from it* and *send to*.

The dialogs that render close when the renders start, so you can go on working. The jobs bar follows them and leads you back to the results.

### Again, with a new seed

When a render is nearly right, ask for it once more. Right-click it and choose **again, new seed…**, or press **R** on it; in the viewer it is the first entry of **change it · make from it**. It works for pictures, clips and tracks.

The dialog shows what went in and the words it was made with, and puts a new random seed in the box. Type a seed of your own if you have one in mind, or press **another** for a different one. You can change the words too. Everything else, the pipeline, the pictures, the size and the settings, is as it was the first time, whatever generate is set to now, and **as it was** lists it. **render again** puts one render on the line. The new one lands in assets to review, and the first stays as it is.

Two things can stand in the way. A picture from your disk, a recoloured copy or a turned one was not made by a pipeline, so the entry is greyed and says so. And if a picture the render was made from has been removed, the dialog tells you. Renders from before Smidja Studio kept their settings can still be asked again, with the size and settings the pipeline has saved.

### Turn, flip or crop

For small changes you need no dialog. In the viewer, the strip at the foot of a picture turns it left or right, flips it left to right or upside down, and crops it: drag a box, then press **crop** or **Enter**; **Esc** gives up. Each step shows on the picture at once, and **undo** takes the last one back.

Then choose how to keep it:

- **save as a new asset** keeps a new picture made from it (*name · edited*). The original is untouched.
- **replace this one…**, for a kept picture only, asks first and then puts the change in its place. Its star, its tags and whatever uses it stay. The old picture waits in *dropped* as *name · before*, so you can restore it if you want it back.

### Before and after

When a picture was made from another one, say an edit, a variant or a new view of a character, the strip at the foot of the picture also has **show**:

- **this** shows the picture alone.
- **before / after** lays the picture it was made from under it, with a line across. Left of the line you see the picture before, right of it after; drag the handle on the line, or use the arrow keys on it, to slide between the two.
- **side by side** shows the two next to each other at the same scale.

Press **c** to turn **before / after** on and off. Your choice stays as you step to the next picture. A picture made from nothing but its prompt has no **show**, since there is nothing to compare it with.

### The editor, for one picture

**open in the editor →** in the viewer opens the picture alone in the [frame editor](app-edit.md), with every tool and its undo. A row over the picture turns and flips it, and **crop** draws a box that is cut as the picture is kept. **save as a new asset** and **replace this one…** keep it as the strip does and bring you back to the viewer. **back to the assets** leaves without keeping.

### Match size

A character can come out bigger in one picture than in another, for instance in frames of a clip that zoomed in. **match size to…** (the ruler, in the editor) scales the picture so its character is as tall as in another picture, or as tall as the catalog character's standing height. The picture keeps its size and the feet stay where they were. Room that opens is see-through, and what passes the edge is cut. Pick the reference from the strip of the same character's pictures, or use **choose from assets…**.

**match size to one picture…**, in the selection bar's **more**, does the same for several pictures at once. Each keeps its own size, its character goes to the reference's height, and a picture already that tall is left as it is. Keep them as new assets or in their place.

### Edit… with a pipeline

**edit…** runs pictures through a pipeline that takes a picture. Over the text box you choose what you write:

- **say what to change**: an instruction to the edit pipeline, such as "seen from behind" or "holding a staff". You say what to change, and the rest stays.
- **rewrite its prompt**: the prompt that made the picture is filled in, and you change only what should differ. The picture goes in as the source and is rendered again from itself. This makes a variant, and it takes one picture: with more chosen it is greyed, since each picture has its own prompt. **back to its prompt** puts the prompt back, and **draft with the writer** asks the language model for a varied one. A picture that came with no prompt, such as one brought in from disk, opens on an empty box.

The way you chose last is remembered, and switching back and forth keeps what you wrote in each.

Under **pictures** you see what the pipeline is given. The picture it works on is the render. If the pipeline also takes a reference picture, you choose what goes there: **nothing** (it is left out), **the render** again, or **another picture…** from the assets or disk.

**render options** holds how many results to make of each picture and generate's settings: the longest side the picture is sent at, the size that comes back (*as the source* unless you type one), the seed strategy, and the pipeline's steps, cfg, sampler, scheduler, denoise and negative prompt when it has them. Folded, its line says what is set. See [Render options](#render-options).

The dialog shows no results of its own. They wait here, **to review**, as *name · variant*, or *name · edited* for an instruction, and each is linked to the picture it came from. The picture itself is never changed.

**open in generate →** takes another road: it makes the picture and the prompt a row of generate's prompts, in a tab whose pipeline takes a picture, for you to change and render there.

### An edit's results

In the **by run** layout, the results of one edit or one variant are a group under a band that names the picture they were made from, with its thumbnail. On the band:

- **again, with changes…** opens the same dialog on the same picture, with the words you asked with, to change and render again.
- **drop the rest** drops what you did not keep.
- **keep these N** keeps what still waits.

**see the edits…** and **see the variants…** in the jobs bar lead here.

### Recolour

**recolour…** opens the picture large beside its colours, gathered into groups by hue: a robe, a skin, an outline. Pick a group in the list, or by clicking it in the picture. Then choose the colour it becomes, or turn its hue, saturation and lightness. You can look at the picture recoloured, as it is, or side by side.

**keep the recolour** makes a new picture beside the old one, tagged `recolour` and linked to it. The original is never changed. A look you name is kept with the game, to use again on related pictures. For a picture of a catalog character you can also add a variant in the catalog with the new picture as its portrait, and recolour the character's frame sets the same way.

### Change view

**change view…** renders the character seen from up to eight sides and lets you pick one view for each side.

The picture is large on the left, with the way it faces under it. On the right, choose the sides on the direction pad: an arrow and a name for each, round a small copy of the picture. The arrow keys move across the pad and **Space** chooses. Every side you choose gets a row beside the pad for its own words. Left empty, the side's usual words are sent, and **×** leaves the side out. **+ another direction…** adds a row for a direction you name yourself, such as *seen from above*. If the game's view is set in the [Game](app-game.md) place, each side is asked for as that camera sees it.

Once the views are rendered, tick a view to pick it, click it to enlarge it, and use **compare N…** to lay a side's views side by side. **keep N in assets** keeps your picks. **keep and make clips…** keeps them too and goes on to a clip from each side, since every side is animated on its own; you then build each clip into its own frame set.

Change view has not yet been tried on a real ComfyUI.

### Make moves

**make moves…** takes one picture and renders a clip for each move (idle, walk, and the rest of the game's animation types) through an image-to-video pipeline such as MiniMax H3. It asks in two steps, and ends with the clips packed on one sheet.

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

With a larger canvas, two more settings appear. **where the character sits** places the picture on the canvas, with the feet on the bottom edge unless you move it. **fill** says what is round the picture: white, its corner colour, or transparent. Most clip pipelines see transparent as black.

## History

Every render, kept picture and frame set remembers what it was made from. The viewer's **history** shows the chain back to the first prompt, and what was made from it since. Every step in it opens.

## Removing

**remove…** is the last, red entry of a tile's right-click menu and of the selection bar. It asks first, and the question says whether the catalog, a board or a level still uses what you are removing, since those would be left with a missing picture or sound. A frame set built from a picture keeps its frames. A render that is removed is deleted with its file. A kept item is forgotten, and its file stays on disk.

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
