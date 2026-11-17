# Board

A free canvas where a game starts: reference pictures, notes, colour swatches and groups, with named links between them ("Fox Girl → favourite weapon → Lantern blade"). What is on it can be turned into characters, prompts and palettes.

## Boards

A game can have several boards, each a tab. **+ new board** makes a blank one, a copy, or one from a board file. A board can be renamed, duplicated and removed (removed boards can be brought back). **export…** in the board's head, or on a tab's right-click menu, says what will leave and asks the format: a board file (`.smidjaboard`, with its pictures under the names they came with), the same as a plain `.zip`, or markdown.

## What goes on a board

- **Pictures**: from the assets, a render, or a file dropped or pasted.
- **Animations and sheets**: a kept animation or sheet chosen in the picture dialog plays on the board (see *Animations on the board*).
- **Sounds**: a track kept in the assets, as a small card you can play (see *Sounds on the board*).
- **Characters**: a character of the catalog, as a card that shows it as it is now (see *Characters on the board*).
- **Notes**: short markdown stickies, for a thought or a comment on something. A note does not scroll: when its text is longer than its frame it fades out and says how many words are left. `[[name]]` links to another thing on the board.
- **Pages**: documents for long or formatted text, written in a drawer with a preview. A note's bar turns it into a page.
- **Swatches**: a row of up to 16 named colours. They can be picked from a picture on the board.
- **Drawings**: drawn freehand with the mouse or a touchpad (see *Drawing*).
- **Groups**: named frames that hold other things.
- **Relations**: labelled arrows between two things, with an optional note.

## Working on the canvas

- The mouse wheel zooms. Hold **space** or the middle button to pan.
- Drag on empty space to select. Drag the dot on a thing's right edge onto another thing to link them.
- Paste a file to add a picture, or text to add a note.
- What you add from the dock, with **N** or by pasting lands in free space near the middle of the view, beside what is already there and outside any group; drag it into a group to make it part of one. A double-click, a drop or the right-click menu's *… here* puts it under the pointer.
- Right-click a thing or a selection to move or copy it to another board.
- The minimap in the bottom-right corner shows the whole board; click it to move there. Above it, a dashed button carries the board on: with things selected it is **make from the selection… →**, with nothing selected **make from the board… →**, and its line says what the make would read (*reads 2 pictures · 1 note*); it opens the same **make…** as below. Once the board has written prompts it says **N prompts wait in generate →** and takes you to them.

## The list beside the board

Everything on the board is listed in a strip at its left, the way the editor lists layers: groups top to bottom with their things under them, then the things in no group, each with a thumbnail and what it is.

- Click a row to select its thing (**shift** or **ctrl** to add more); the board brings it into view if it is off screen. Point at a row and its thing is ringed on the board.
- Double-click a picture or a group to rename it (or **F2**); double-click anything else to zoom to it.
- On the board, double-click a group's frame (away from the things in it) to select the group.
- Right-click a picture and its menu opens with **make from this picture**: edit with a pipeline, change view, make moves and recolour, as in the [Assets](app-assets.md). A picture the board holds itself is kept in assets first. A recoloured picture is put beside the one it was made from, the two related. The same list is under **make** on the bar of a selected picture, beside **its colours**, each line saying what it makes.
- Right-click a row for the thing's menu, plus **show on the board**, **send to back** and **take out of** its group.
- Drag a row onto a group to put the thing in that group.
- **find on the board** keeps the rows whose name or words match.
- The selected thing's relations are at the strip's foot. **Alt+1** folds the strip (its relations then float in the board's corner).

## Animations on the board

**pictures…** in the dock also offers the animations and sheets kept in the assets. One you choose lands as a picture that plays, the size of one frame (small pixel art is enlarged by a whole number so its pixels stay square).

- An animation plays its file. A sheet plays one of its animations: select it and choose which in its bar. Until you choose, it plays the sheet's first.
- **animate** at the top right of the board stops and starts everything that plays; stopped, each shows its first frame. The switch appears once the board holds something that plays, and is remembered. It starts off if your system asks for reduced motion.
- All of them play on one clock, so they stay in step. One that is scrolled out of view, or zoomed down to a few pixels, does not play.
- Selected, its bar says what it is (*sheet · 4 frames*) and **open on its sheet →** takes you to the frame set it was saved from, where you change it. The board shows the sheet as it was saved; reopen the board after saving it again.
- It is still a picture: it moves, resizes, groups and links, **its colours** makes a swatch from it, and an exported board carries its file.

A gif dropped or pasted onto the board stays a still picture. Keep it in the assets and add it from there to see it play.

## Sounds on the board

**sound…** in the dock offers the tracks kept in the assets. The one you choose lands as a small card with its name, a play button, its waveform and its length.

- Press play to hear it. A sound never starts by itself, and only one thing is heard at a time: starting it pauses any other track or clip.
- Pressing play does not select or move the card. Take the card anywhere else to move it; selected, its bar shows its length and lets you rename it.
- The board points at the track in the assets; it does not copy it. An exported board file carries no audio.
- **animate** does not affect sounds.

## Characters on the board

**character…** in the dock shows the characters of the catalog as tiles, each with its portrait, its role, how much of it is made and its made animations (they play while you point at the tile); search by name or role. Click a tile and **put on the board**, or double-click it. A character already on this board is marked and cannot be put on twice. The one you choose lands as a card: its portrait, its name, and a line with its role, its standing height and how many of its animations are made.

- The card shows what the character has: under its head a reel of its made animations, playing, then its sounds, each with a play button. **animate** stops the reel. It is as tall as these; dragging its handle changes its width only. A character with nothing made is just its head.
- The card copies nothing. It shows the character as the catalog has it, so a new animation or a new name appears the next time you open the board. You cannot rename a character on the board.
- Selected, its bar says what is still owed (*owed: run*) and has **open in the catalog →**, **make…** (which reads its portrait, its references and its description), **lay out its parts** (its portrait, references and sheets as pictures in a group beside it) and **take off the board**.
- While a card is on a board, the character's *from the board* list in the catalog names that board. Taking the card off removes it from the list; the character stays in the catalog.
- If the character is removed from the catalog, its card turns dashed and says *no longer in the catalog*. It can only be taken off.

## Drawing

**draw** in the dock at the foot of the board (or **P**) picks up the pen. While you hold it, the dock becomes the pen's bar: pen, marker, highlighter and eraser, a colour (the board's colours are offered beside the picker), and three widths. **done** or **Esc** puts it down.

- Drag to draw; hold **shift** for a straight line. The wheel still zooms and **space** still pans.
- Strokes drawn near each other while you hold the pen become one drawing. A stroke far away starts another.
- The eraser takes off a whole stroke; with **alt** held it cuts only what it touches.
- A drawing is a thing like any other: it moves, resizes (the strokes scale), groups and links. Selected, its bar has **draw into** (or **Enter**, or a double-click), a colour and a width for all its strokes, and remove.
- **P**, **M**, **H** and **E** switch tools, **[** and **]** change the width, **Ctrl+Z** takes back a stroke.

A markdown export writes each drawing as an SVG beside the page.

## Make…

From a group or a selection:

- **add to the catalog**: a character, asset or background.
- **prompts**: a batch for generate, written from the notes, pictures and colours.
- **palette for generate**: the colours become the generate tab's palette.
- **save as palette…**: the swatches' colours, with their names, kept as a saved palette that every game offers (generate's palette, every colour picker). The board does not change.
- **describe the pictures**: a note under each picture saying what is in it.

What was made shows as a green chip on the board that opens it.

## Changed elsewhere

The board is kept by the workbench, not by the page, so it can be open in two windows (or changed
by a script) without one overwriting the other. Each window sends only what it changed, and two
changes to different things, or to different parts of one thing, are both kept.

- A change made elsewhere shows up in place: what it touched is ringed for a moment and a toast
  says how many things changed, with **undo**. Changes arriving one after another count up in the
  same toast, and one undo takes them all off.
- If the workbench does not answer, the head says *offline · kept, retrying* and keeps trying;
  after a few seconds a toast offers **retry now**. A change not sent yet survives a reload of the
  page.
- If another window removes the board you are looking at, the active board is shown, with a
  toast that can **bring it back**.

## Talk to the board

**talk to the board…** in the dock at the board's foot, right after the add buttons (or **Alt+2**,
or the same line in the Ctrl+K palette), opens a chat rising at the foot of the board, with the board still there
above it; clicking things on the board does not close it. Pin it with the pin in its head
and it stays as a band under the board, on every board and every game, until you unpin it. Say what you want ("a few notes and a palette for a game about a fox who carries lanterns",
"group what belongs together", "add a note for each character", "put her kept render beside her notes": it can list the game's renders and what you kept, and put one on the board); the LLM reads the board and changes it while you watch, each change a
row in the chat and one undo on the board, ringed as it lands. Point at a row to see its thing.
Select things on the board first and the LLM reads them as "this". **stop after this change**
ends a turn.

Turn on **ask first** in the chat's head and the LLM only proposes: its changes are drawn on the
board dashed and listed with tick boxes. Untick what you do not want (what depends on it goes too)
and **apply**, or **discard** them all. The chat is kept per board; **clear…** empties it, once you say yes.

With web search turned on (settings › features, off until you turn it on), the **web** chip beside **send** lets a line search the web and read the pages it finds or you name, through the provider in settings › web search. The chip stays on until you turn it off. Such a turn always proposes, as with ask first: each search is a row, the pages it read are links under its words, and with smidja-search it can also put a picture from a page it read on the board (Tavily finds pictures but does not fetch them). Without the provider's key the line is refused and says so.

An empty board offers the chat as its first button: say what the game is about and the LLM
starts the board with a few notes and a palette.

The chat works best with an LLM that can call tools (Qwen 3, Llama 3.1 or newer, GPT-4.1). One
that cannot writes down the changes it wants and the workbench makes them for it, which is
less sure; the turn says so, and the workbench remembers that model so its next turn writes at
once. The chip beside **send** picks which model this board's chat asks: the one in settings,
or any model of a provider you have set up and tested in settings › LLM (its **test** passed;
each says whether it calls tools); a provider with no key, one never tested at its URL, or one
not answering, is not offered. With none tested the chip says so. Each board keeps its own.
The chat is experimental: settings › features turns it off.

## Let an agent work on it

An agent connected over MCP, such as Claude Code, can work on your boards while you watch. It can
read the boards and change them: add notes, pages, swatches, pictures (from a file, the assets or a
render), sounds (kept tracks), characters' cards, drawings and groups, look at the pictures, read a picture's colours, relate things, move
them into groups, edit and remove them, and make a new board. It can also list the game's recipes
and run one on a board or a group; the run shows in recipes. It cannot remove a board, and it never
asks for coordinates: the workbench places what it adds. Its changes arrive like any change made
elsewhere: ringed, with **undo**, one undo per thing it did.

How to set it up is in the MCP server's [README](../../../apps/workbench-mcp/README.md).

## Keys

**Ctrl+Z** / **Ctrl+Shift+Z** undo and redo, **Ctrl+G** groups, **Ctrl+Shift+G** ungroups, **F** fits the board, **L** links the two selected things, **N** adds a note, **P** picks up the pen, **F2** renames, **Alt+1** shows or folds the list, **Alt+2** shows or hides the chat, **Delete** removes.
