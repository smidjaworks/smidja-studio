# Assets

Everything generate made and everything the game keeps, in one place. A new render waits **to review**; **keep** saves it (there is nothing else to save), **drop** puts it aside, and a dropped one can be restored or removed for good. A **star** just marks one you like.

## The place

- **Assets** in the rail counts what waits for review. It opens on that, grouped by run, newest first, or on what is kept when nothing waits.
- The review state: **to review**, **kept**, **dropped** or **all**, each with its count. Then the kind (stills, clips, tracks, sheets, animations), the pipelines, sort, tile size and layout.
- Layouts: by run, a grid, grouped by prompt, grouped by look, or a table per sweep.
- **Keep shown** keeps everything the search shows; a run's **keep these** keeps that run.
- **Review N →** goes through what waits one picture at a time, with its details beside it and the whole queue in a strip below. **Side by side** shows the next one too. When a render finishes, its toast offers **review N →** for that run, and so do its card in the jobs bar and generate's **this run**: the review then holds only what that run made, wherever retries put it, and says the run's name. Its chip **this run only** has an ×: click it to review everything that waits instead.
- A tile is its picture, one line under it (what it says, keep and the ⋯ menu) and its tags; pointing at it shows the star, and enlarge and open in at the picture's lower right corner. Tiles come in three sizes. Select with click and shift-click; the selection bar can keep, star, tag, export, compare, edit, change view, make moves, build sprites, add to the catalog or remove.
- **Show…** picks what the tiles say here (title, seed, kind, date, size, file size, pipeline, tab, keep and star). It is remembered; **reset to defaults** goes back to settings › tiles and viewer.
- Open a picture for its details (its file, tags, prompt and parameters), its history, what it was made from, and more like it. The eye at the top of the viewer hides the sections you don't want. **Open in** sends a copy to an external editor (Aseprite, Photoshop, …); only the programs that open that kind of file are offered.
- The tag box offers the game's own tags. **Suggest tags** asks the describe model what is in the picture: it picks from the game's tags first, says which words it kept under an existing tag ("said as kimono: kept as robe"), and lists the new ones apart. Nothing is added until you click a tag or **add the N from the list**.
- **Compare** shows two to four renders side by side or overlaid, with the words their prompts don't share marked.
- A clip's tile plays the clip in place while you point at it (muted, looping, with how far it is at the tile's foot); the file is loaded only then. With reduced motion on, it plays from the play mark on the tile instead. An animation's tile shows its first frame and plays the same way while you point at it.
- A long list draws only the pictures near what you see; the rest fill in as you scroll to them.
- **By look**: the LLM sorts renders into groups that each show one character, names each one and picks a few tags for it (red hair, blue robe, …), which go on its pictures with the look's own tag. Groups can be renamed or merged and work as tags. In a look's head, ✕ strikes a tag the LLM picked (it stays, crossed out, so ✓ can take it back) and **+ tag** adds one; nothing changes on the pictures until **apply to N**.
- **Copy from another game** brings in pictures kept in another game.

## Import from disk

Pictures (png, jpg, webp, gif, up to 12 MB) and sounds (wav, ogg, mp3, flac, up to 20 MB) you already have come in as kept assets of the open game.

- **Import…** opens the file chooser. Or drop files anywhere on the place: it dims and says what the drop will do. A copied picture can be pasted too.
- They are kept at once, and a toast says how many came in. A file the game already holds is not copied twice; one that cannot come in is named with the reason, and the others still come in. A file is taken for what it is, not for what it is called: a jpg named `.png` comes in as the picture it is, and a text file named `.wav` is refused as *not a sound*.
- Many files go in twenty at a time. If the import fails part-way, or you **stop** it from the jobs bar, what came in before is kept and shown, and a message says how many files were left.
- The **from disk** chip (or `imported:yes` in the search) shows what was imported. Its viewer says *from disk* and the day it came.
- Settings › assets › **import** chooses what import takes (pictures, sounds) and can **list the files first**: a dialog with each file, whether it is new, tags for all of them, and nothing kept until you press **import**.

## Search

One box. Type a word to find it in prompts, tags and labels, or a term like `tag:idle`, `project:fox`, `pipeline:flux`, `seed:40..60`, `date:week`, `busy:yes`; a finished term becomes a chip, and `-tag:old` takes away. As you type, the box offers the keys and then their values with how many hold each (arrows, then Enter or Tab). **Filters** opens the same terms as chips to click; **saved** keeps a search under a name and brings it back.

## Clips and tracks

- A clip starts playing as it opens (with reduced motion on, it waits for play). If the browser will not start it with sound, it plays muted, with mute lit: press it to hear the clip. It plays frame by frame. Point at its seek bar to see that frame above it, with its number and time. Set a range to loop it or to pick frames from (**pick frames from…** opens them in a dialog; they become a frame set you edit), or save the current frame as a picture.
- **On to a sheet**, when building sprites from a clip, goes on past the frames: it picks the frames that stand out, removes the background and packs the sheet, each step with the settings you last used there. It stops at the first step that needs you (too few frames stand out, or the heights differ) and opens it.
- **Make moves…** on one picture renders a clip per move (idle, walk, the game's animation types) through an image-to-video pipeline like MiniMax H3, each with its own words and length. It asks in two steps. **The picture** comes first: the clip's canvas, drawn large with the picture at its own size inside it. Leave it **as the picture**, or give the character room to reach and jump: **square**, **16:9** or your **own** width and height (never smaller than the picture), **where the character sits** (feet on the bottom edge by default) and what is round it (white, its corner colour or transparent). The picture is never scaled; the clip is rendered at the canvas's size. The settings every move shares are here too. **Next: the moves →** opens the moves, under one line that sums the picture up, with **← change** to go back. A move's row unfolds (its chevron, or **show what is sent for each**) to **what is sent**: the whole text its clip is asked with, put together from the character's words, how it moves and the four ticks. Change it and it is yours for that move, and the parts stop rewriting it; **back to the parts** returns it. **Write all for H3** has the writer turn every ticked move, the character's words and the ticks into MiniMax H3's three parts (the picture and what moves, the sound, the music); each row's fold then holds that text, sent as it is, which you can change. **Write for H3** and **write again** do one row, **back to the plain words** drops the H3 text. On the picture step, **the character, said in every move** can be read **from its prompt** (the picture's own) or **from the catalog** (the character's description), or left at **none**; either way you can edit it. When the pipeline has a negative prompt, **not wanted** says what a move's clip should not show, and **not wanted, in every move** says it for all of them. **Keep these as the game's moves setup** makes the next character's dialog start the same way, its canvas too. Pick one clip per move: point at a clip to play it where it is, tick its corner to pick it, click it to enlarge it in the viewer, and **compare N…** in the move's head plays the move's clips side by side. Each clip says its seed and length. A looping move shows how far its last frame is from its first, and **find the loop in it** ends it where the first pose comes back. **Keep and build the sheet** extracts, picks and cuts out each clip and packs the moves onto one sheet, then can assign them to a character in the catalog.
- A track shows its waveform. The viewer plays it and shows the song's caption and lyrics.
- One thing is heard at a time: starting a track or a clip with its sound on pauses the one playing before, and closing the viewer stops what it played. A clip playing muted under the pointer does not stop a track.

## Sending work on

- **Build sprites →**: copies the chosen renders into a frame set and opens it in pick, edit or the sheet, as you choose. **Check they match** asks whether they all show the same character.
- **Add to the catalog**: makes a character, asset or background from the pictures (see [Catalog](app-catalog.md)). Kept sheets and animations can be assigned to a catalog character.
- **Make from this picture** heads a tile's ⋯ menu and is part of the selection bar's **more**: edit, change view, make moves and recolour, the same entries in the same order wherever a picture is (the catalog's portrait and a board picture's right-click menu have them too). An entry that cannot run on what is chosen stays in its place, greyed, and says why (a view and moves take one picture; none takes a clip, a track or a sheet).
- In the viewer it is **change it · make from it**: one button repeats the way you used last (edit…, until you use another), and its arrow lists every way, grouped as *change it*, *make from it* and *send to*. The viewer's ⋯ menu keeps open full file, drop and remove.
- **Turn, flip or crop** a picture right in the viewer: the strip at the foot of the picture turns it left or right, flips it left to right or upside down, and crops it (drag a box, then **crop** or Enter; Esc gives up). Each step shows on the picture at once and **undo** takes the last one back. **Save as a new asset** keeps a new picture made from it (*name · edited*), the original untouched. **Replace this one…** (a kept picture only) asks first, then puts the change in its place: its star, tags and whatever uses it stay, and the old picture waits in *dropped* as *name · before*, to restore if you want it back.
- The filled **Edit…** in the viewer opens the picture alone in the frame editor, with every tool and its undo. A row over the picture turns and flips it; **crop** draws a box that is cut as the picture is kept. **Match size to…** (the ruler) scales the picture so its character is as tall as in another picture, or as the catalog character's standing height: the picture keeps its size, the feet stay where they were, room that opens is see-through and what passes the edge is cut. Pick the reference from the strip of the same character's pictures, or **choose from assets…**. **Save as a new asset** or **replace this one…** keep it as the strip does and bring you back to the viewer; **back to the assets** leaves without keeping. The strip's **open in the editor →** opens the same page.
- **Match size to one picture…** in the selection bar's **more** does the same for several pictures at once, for frames of a clip that zoomed in: each keeps its own size, its character goes to the reference's height, and a picture already that tall is left as it is. Keep them as new assets or in their place.
- **Edit…** (in the make list) runs pictures through a pipeline that takes a picture. Over the text box, choose what you write: **say what to change** (an instruction to the edit pipeline: what to change, the rest stays) or **rewrite its prompt** (the prompt that made the picture is filled in; change what should differ). The way you chose last is remembered. Rewriting its prompt makes a variant and takes one picture: with more chosen it is greyed, since each picture has its own prompt. Switching back and forth keeps what you wrote in each. With its prompt rewritten the picture renders again from itself: the picture goes in as the source, and the prompt box holds the prompt that made it, so you change only what should differ. **back to its prompt** puts it back, **draft with the writer** asks the writer for a varied one. Under **pictures**, the picture the pipeline works on is the render; a reference beside it takes **nothing** (it is left out), **the render** again or **another picture…** from the assets or disk. **render options** has generate's knobs too: the size (*as the source* unless you type one), the seed strategy and the pipeline's steps, cfg, sampler, scheduler, denoise and negative when it has them; folded, it says what is set. The dialog closes when the renders start and shows no results of its own: they wait here, **to review**, as *name · variant* (*name · edited* for an instruction), linked to the picture. **open in generate →** makes the picture and the prompt a row of generate's prompts instead, in a tab whose pipeline takes a picture, to change and render there. A picture that came with no prompt (one brought in from disk) opens on an empty box.
- **An edit's or a variant's results** are one group under a band that names the picture they were made from, with its thumbnail. **again, with changes…** opens the same dialog on the same picture with the words you asked with, the same way, to change and render again; **drop the rest** drops what you did not keep; **keep these N** keeps what still waits. The jobs pill's **see the edits…** and **see the variants…** lead here.
- **Recolour…** opens the picture big beside its colours, gathered into groups by hue: a robe, a skin, an outline. Pick a group (in the list, or by clicking it in the picture) and choose the colour it becomes, or turn its hue, saturation and lightness. Look at it recoloured, as it is, or side by side. **Keep the recolour** makes a new picture beside the old one, tagged `recolour` and linked to it; the original is never changed. A look you name is kept with the game. For a picture of a catalog character you can also add a variant with the new picture as its portrait, and recolour the character's frame sets the same way.
- **Edit…, say what to change**: runs the chosen pictures through a pipeline that takes a picture, with an instruction ("seen from behind", "holding a staff"), a few seeds each. The results wait for review as *<name> · edited*, linked to the render they came from; the render is not changed.
- **Change view**: renders the character seen from up to eight sides and lets you pick one view per side. The picture is large on the left, with the way it faces under it; on the right, choose the sides on the direction pad, an arrow and a name each round a small copy of the picture (the arrow keys move across it, Space chooses). Every side chosen gets a row beside the pad for its own words; left empty, the side's own words are sent, and **×** leaves the side out. **+ another direction…** adds a row for a direction you name yourself, such as *seen from above*. Once rendered (tick a view to pick it, click it to enlarge it, **compare N…** lays a side's views side by side); the picks are kept (not yet tried on a real ComfyUI). Its **render options** are a variant's: the size, the seed strategy and the pipeline's own parameters go with every side. **Keep and make clips** goes on to a clip from each side, since every side is animated on its own; build each clip into its own frame set.
- **Export**: a zip, a folder copy, a contact sheet, or on to build.

### Render options

Edit… (either way), change view, make moves and a frame set's edit share one fold of render options under their own fields: how many seeds, and the ticks below where the maker has them. Folded, its line says what is set. A **?** after a tick says what it does and opens this section.

#### Start from its seed

> help: The first result starts from the seed the picture was made with, and the others follow it, so the results stay closest to the picture.

It is off, with why, for a picture made without a seed or one whose seed is too high to count on from.

#### Snap to its colours

> help: Every result is moved to the source picture's colours, so it keeps them exactly, at the cost of smooth shading.

They are the picture's 16 colours, snapped as a palette's snap does in generate. Clips are not snapped.

#### Skip the prompt enhancer

> help: A pipeline such as a Qwen-Image 2.1 edit has a model rewrite the instruction before every picture. Skipped, your words go as they are, and it is faster.

Leave it on when a short instruction should be filled out.

### The clip's canvas

> help: Each clip is rendered at the canvas's size. Give the character room to reach or jump; the picture is never scaled or cut.

In make moves, **as the picture** keeps the picture's own size. **square**, **16:9** or your **own** width and height give the character room to reach, walk or jump; the canvas is never smaller than the picture. **where the character sits** places the picture on the canvas (feet on the bottom edge by default), and **fill** says what is round it: white, its corner colour, or transparent.

## History

Every render, kept picture and frame set remembers what it was made from. The viewer's history tab shows the chain back to the first prompt and what was made from it since.

## Keys

Arrows move, **k** or **space** keeps, **d** drops, **s** stars, **x** selects, **p** plays a track, **Del** removes (the question first says whether the catalog, a board or a level still uses it), **Enter** opens, **Esc** clears, **-** and **=** change the tile size.

In the review: **k** keeps, **d** drops, **s** stars, **→** skips, **←** goes back, **Esc** returns to the assets. The arrows step one picture each way, so you can go back and on again; skipping never undoes a keep or a drop. Both sets can be rebound in settings › keys.
