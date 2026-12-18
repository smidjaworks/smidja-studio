# Board

The board is where a game starts, before anything is generated. It is a free canvas, a large surface you can pan and zoom, on which you collect reference pictures, notes, colour swatches, drawings and groups, and draw named links between them ("Fox Girl → favourite weapon → Lantern blade"). You come here to gather what the game is about and to think it through.

A board is not only a pinboard. What is on it can be turned into characters, prompts and palettes, so the ideas you collect here carry on into the rest of the app. To see a board started and put to use, watch [Start on the board](guide.md#start-on-the-board) and [A board for a cast](guide.md#a-board-for-a-cast) in the guide.

![a board with a character's notes, two colour swatches and her picture, joined by named relations; the list of everything on the board is on the left, the dock for adding things is at the foot, and a small map of the board sits in the corner](../figures/place-board.png)

## Boards

A game can have several boards, for example one for ideas, one for the world and one for a look you want to try. Each board is a tab above the canvas, with a count of the things it holds.

**+ new board** makes a **blank** one, a copy of the one you are on (**duplicate**), or one **from a board file…** that you exported earlier. Double-click a tab, or choose **rename…** on its right-click menu, to rename it; two boards cannot share a name. The same menu has **duplicate**, **export…** and **remove…**, and **×** on a tab removes the board too.

Removing a board asks first. Its things and relations go, but what was made from it stays, and you can bring the board back: the **+ new board** menu lists each removed board under **bring back**.

### Exporting a board

**export…** in the board's head exports the board you are looking at; the same line on a tab's right-click menu exports that tab's board. The dialog first says what will leave (the board's name and how many things, groups, relations and pictures it holds), then asks the format:

- **a board file** (`.smidjaboard`) holds the whole board with its pictures, under the names they came with. It is the one to keep as a backup or to bring into another game with **from a board file…**.
- **a board zip** is the same content as a plain `.zip`.
- **markdown** is a zip with the board written out as a text document you can read anywhere, and its pictures beside it: the things in no group first, then a section for each group, then the relations. Each drawing is written as an SVG picture beside the page.

An export is always one whole board. A picture whose file is gone is left out. Sounds and character cards are not copied into an export: a board file keeps only a pointer to them, so a sound plays again when the board is brought back next to the same assets, and the markdown names them in a line.

## What goes on a board

- **Pictures**: from the assets, a render, or a file dropped or pasted.
- **Animations and sheets**: a kept animation or sheet chosen in the picture dialog plays on the board (see *Animations on the board*).
- **Sounds**: a track kept in the assets, as a small card you can play (see *Sounds on the board*).
- **Characters**: a character of the catalog, as a card that shows it as it is now (see *Characters on the board*).
- **Notes**: short stickies written in markdown, for a thought or a comment on something.
- **Pages**: documents for long or formatted text.
- **Swatches**: a row of up to 16 named colours.
- **Drawings**: drawn freehand with the mouse or a touchpad (see *Drawing*).
- **Groups**: named frames that hold other things.
- **Relations**: labelled arrows between two things, with an optional note.

## Adding things

The dock at the foot of the board has a button for each kind of thing: **note**, **page**, **pictures…**, **sound…**, **character…**, **colours** and **draw**. An empty board asks *what is the game about?* and offers the same buttons in its middle.

What you add from the dock lands in free space near the middle of the view, beside what is already there and outside any group, and the view moves just enough to show it. The same goes for a note added with **N** and for anything you paste. To make the new thing part of a group, drag it in.

When you want a thing in an exact spot, put it there directly: double-click the canvas to write a note at that point, drop a file where you want the picture, or right-click the canvas and choose one of the *… here* lines.

Pasting works anywhere on the board. A pasted file becomes a picture, and pasted text becomes a note.

## Working on the canvas

The mouse wheel zooms, towards the pointer, between 10% and 400%. Hold **space** or the middle button and drag to pan. The dock also has zoom buttons and a fit button, and **F** fits the whole board into view.

Drag on empty space to draw a box that selects what it touches; hold **shift** to add to the selection. Drag a selected thing to move it. A group is dragged by its title and takes what it holds with it. The small square at a thing's corner resizes it; a picture keeps its shape unless you hold **shift**.

A bar appears over the canvas for whatever is selected. It holds what you can do with that kind of thing: a name field for a picture or a group, the tools for a note or a swatch, and group, relate and remove for several things at once.

Right-click a thing or a selection for its menu. Among other lines it has **move to board…** and **copy to board…**, which send the selection to another board or to a new one. What goes takes the relations among itself along; a message confirms the move and offers **undo**.

The minimap in the bottom-right corner shows the whole board. Click it to move there.

### From the board to generate

Above the minimap, a dashed button carries the board on to the next stage. With things selected it reads **make from the selection… →**, and with nothing selected **make from the board… →**. The line under it says what the make would read, for example *reads 2 pictures · 1 note*. It opens the same choices as **make…**, described below.

Once the board has written prompts, and nothing is selected, the button reads **N prompts wait in generate →** and takes you to them.

## Notes and pages

A note is a sticky: a thought or a comment in a few lines. Double-click it, or select it and press **Enter**, to write; **Esc** stops. Notes are written in markdown, so headings, lists, bold and italic, links, quotes and code all work. A to-do item can be ticked in place, and a colour code such as `#b3262e` is shown with its colour. Write `[[name]]` to link to another thing on the board by its name: a click on the link selects and shows that thing.

A note never scrolls. When its text is longer than its frame, it fades out at the foot and says how many words are left. Long text belongs on a page.

A page is a document card for long or formatted text. On the board it shows its title, the start of its text, and counts of its to-dos and links. The title is the page's first heading. Double-click a page, or press **Enter** on it, to open it in a drawer that rises over the foot of the board. There you write it, with a row of buttons for headings, bold, italic, lists, to-dos, quotes, links to things on the board and colours, and you can switch between writing, a preview, and both side by side. **Ctrl+B** and **Ctrl+I** make bold and italic. Typing `#` at the start of a word offers the board's colours to put in. **Esc**, **×** or a click on the board closes the drawer.

A selected note's bar switches it between note and page, so a note that has outgrown its frame can become a page, and a page can be made a note again.

## Swatches

A swatch is a row of colours, each optionally named (*coat*, *outline*). It can hold up to 16.

Double-click a swatch, or press **Enter** on it, to open its colours in a sheet over the foot of the board. Each colour is a row with a picker, its hex code and a name; drag a row by its grip to reorder it. **copy hexes** copies all the codes. The **add a colour** menu adds a new colour, the colours of a picture on the board, or a darker and a lighter shade of a colour you have.

A selected picture's bar has **its colours**, which makes a swatch from the picture's main colours.

## Groups and relations

A group is a named frame around other things. Select the things and press **Ctrl+G** to group them; **Ctrl+Shift+G** ungroups. A thing belongs to a group when it sits inside the group's frame, so dragging something in or out changes what the group holds. On the board, double-click a group's frame, away from the things in it, to select the group.

A relation is a labelled arrow from one thing to another. To make one, drag the round dot on a thing's right edge onto another thing, or select two things and press **L**. With a relation selected, its bar lets you type a label or pick a suggested one (*favourite weapon*, *lives in*, *rides*, *enemy of*…), reverse it, remove it, or mark it **loose**. A loose relation is drawn dashed and stands for a weaker tie, such as *reminds me of*; it is left out when prompts are written from the board.

A relation can carry a note, in markdown, that says why the two are related. Its chip then shows a note icon, and the note is shown under the chip while the relation is selected.

## The list beside the board

Everything on the board is listed in a strip at its left, the way the editor lists layers: the groups from top to bottom with their things under them, then the things in no group. Each row has a thumbnail, the thing's name and a line on what it is. The list is there to find things on a crowded board and to act on them without hunting for them on the canvas.

- Click a row to select its thing (**shift** or **ctrl** to add more); the board brings it into view if it is off screen. Point at a row and its thing is ringed on the board.
- Double-click a picture or a group to rename it (or press **F2**); double-click anything else to zoom to it.
- Right-click a row for the thing's menu, plus **show on the board**, **send to back**, **bring to front** and **take out of** its group.
- Drag a row onto a group to put the thing in that group, or onto a row in no group to take it out of its group.
- A group with things in it can be folded with its arrow.
- **find on the board** keeps the rows whose name or words match.
- The selected thing's relations are at the strip's foot; click one to select that relation.

**Alt+1** folds the strip to a narrow tab and shows it again. While it is folded, the selected thing's relations float in the board's corner instead.

The strip grows with your screen at first: a little wider on a big monitor, a little narrower on a laptop. If you want it a different width, drag its right edge. The edge lights up blue when you point at it, and the width shows next to it while you drag. The width you set is kept on every board and in every game, anywhere from quite narrow to about twice the usual. Double-click the edge to let the strip follow the screen again. You can also click the edge and press the left and right arrow keys to change the width a step at a time.

## Pictures

Choose **pictures…** in the dock to add a picture from the assets, from the game's renders or from disk. Its name is shown under it, and you can change the name in its bar.

Right-click a picture and its menu opens with **make from this picture**: edit and recolour, the same list a picture has in the [Assets](app-assets.md). A picture's other sides and its moves belong to a character: make it one with **add to the catalog…**, then use the character's card. A picture the board holds itself (one you pasted or dropped) is kept in the assets first. A recoloured picture is put beside the one it was made from, and the two are related. The same list is under **make** on the bar of a selected picture, beside **its colours**, each line saying what it makes.

If a picture's file is later deleted, the picture keeps its place on the board as a dashed frame that says *its picture is gone*.

## Animations on the board

The picture dialog behind **pictures…** also offers the animations and sheets kept in the assets. A sheet is a sprite sheet: one picture that holds an animation's frames. One you choose lands as a picture that plays, the size of one frame; small pixel art is enlarged by a whole number so its pixels stay square.

- An animation plays its file. A sheet plays one of its animations: select it and choose which in its bar. Until you choose, it plays the sheet's first.
- **animate** at the top right of the board stops and starts everything that plays. Stopped, each shows its first frame. The switch appears once the board holds something that plays, and its setting is remembered. It starts off if your system asks for reduced motion.
- All of them play on one clock, so they stay in step. One that is scrolled out of view, or zoomed down to a few pixels, does not play.
- Selected, its bar says what it is (*sheet · 4 frames*), and **open on its sheet →** takes you to the frame set it was saved from, where you change it. A frame set is the set of frames an animation is built from. The board shows the sheet as it was saved; reopen the board after saving it again.
- It is still a picture: it moves, resizes, groups and links, **its colours** makes a swatch from it, and an exported board carries its file. The **make from this picture** lines are shown but turned off for it.

A gif dropped or pasted onto the board stays a still picture. Keep it in the assets and add it from there to see it play.

## Sounds on the board

Choose **sound…** in the dock to see the tracks kept in the assets. The one you choose lands as a small card with its name, a play button, its waveform and its length.

- Press play to hear it. A sound never starts by itself, and only one thing is heard at a time: starting it pauses any other track or clip.
- Pressing play does not select or move the card. Take the card anywhere else to move it. Selected, its bar shows its length and lets you rename it.
- The board points at the track in the assets; it does not copy it. An exported board file carries no audio.
- **animate** does not affect sounds.

## Characters on the board

Choose **character…** in the dock to see the characters of the catalog as tiles. Each tile has the character's portrait, its role, how much of it is made, and its made animations, which play while you point at the tile. Search by name or role. Click a tile and press **put on the board**, or double-click it. A character already on this board is marked and cannot be put on twice.

The one you choose lands as a card: its portrait, its name, and a line with its role, its standing height and how many of its animations are made.

- The card shows what the character has. Under its head is a reel of its made animations, playing, then its sounds, each with a play button. **animate** stops the reel. The card is as tall as these; dragging its handle changes its width only. A character with nothing made is just its head.
- The card copies nothing. It shows the character as the catalog has it, so a new animation or a new name appears the next time you open the board. You cannot rename a character on the board.
- Right-click it for **sides…** and **moves…**, which open the character's page in the [Catalog](app-catalog.md) on its sides or its moves.
- Selected, its bar says what is still owed (*owed: run*) and has **open in the catalog →**, **make…** (which reads its portrait, its references and its description), **lay out its parts** (its portrait, references and sheets as pictures in a group beside it) and **take off the board**.
- While a card is on a board, the character's *from the board* list in the catalog names that board. Taking the card off removes it from the list; the character stays in the catalog.
- If the character is removed from the catalog, its card turns dashed and says *no longer in the catalog*. It can only be taken off.

When two characters that the catalog ties together (family, friend, rival and so on) both have cards on one board, the tie is drawn between them, marked as kept in the catalog. It is read-only here and changes only in the catalog. In the other direction, a relation you draw between two character cards can be saved as such a tie: its bar has **save to the catalog as**, with the kinds of tie to choose from. The relation stays on the board as well.

## Drawing

Press **draw** in the dock at the foot of the board (or **P**) to pick up the pen. While you hold it, the dock becomes the pen's bar: pen, marker, highlighter and eraser, a colour (the board's colours are offered beside the picker), and three widths. **done** or **Esc** puts it down. The pen remembers its tool, colour and width.

- Drag to draw; hold **shift** for a straight line. The wheel still zooms and **space** still pans. While you hold the pen, a press anywhere draws, even on top of a thing, and selecting is off.
- Strokes drawn near each other while you hold the pen become one drawing. A stroke far away starts another.
- The eraser takes off a whole stroke; with **alt** held it cuts only what it touches.
- A drawing is a thing like any other: it moves, resizes (the strokes scale), groups and links. Selected, its bar has **draw into** (or **Enter**, or a double-click), a colour and a width for all its strokes, and remove.
- **P**, **M**, **H** and **E** switch tools, **[** and **]** change the width, **Ctrl+Z** takes back a stroke.

A markdown export writes each drawing as an SVG beside the page.

## Make…

This is how the board hands its ideas on. Right-click a group or a selection, or use the dashed button above the minimap, and choose what to make. A group stands for the things in it, including the things of groups inside it.

- **add to the catalog…**: a character (the way to its sides and moves), an asset or a background, named after the group, with its description started from the notes. It needs at least one picture, and the pictures are kept in the assets on the way.
- **prompts…**: a batch for generate, written by the LLM from the notes, the pictures (described first), the swatches' colours and the firm relations. The dialog shows what the writer will read and asks how many prompts and where they go: a new generate tab, or after the prompts of an open one. Choose **write, stay here** or **write, open in generate →**. You can close the dialog while the writer works; it carries on, and a message says when the prompts are ready.
- **palette for generate**: the swatches' colours become the palette of the active generate tab, switched on. Its other palette choices stay as they were. Without swatches, the main colours of up to four pictures are used.
- **save as palette…**: the swatches' colours, with their names, kept as a saved palette that every game offers (generate's palette, every colour picker). The board does not change.
- **describe the pictures**: a note under each picture saying what is in it.

What was made shows as a green chip on the board, on the group or on each thing it was made from, such as *→ character Ember* or *→ 6 prompts · tab 2*. Click the chip to open what it names. A character made this way remembers the board it came from, and its **open on the board →** in the catalog brings you back with those things selected.

Drawings and sounds are not read by make.

## Changed elsewhere

The board is kept by the workbench, not by the page, so it can be open in two windows, or changed by a script or an agent, without one overwriting the other. Each window sends only what it changed, and two changes to different things, or to different parts of one thing, are both kept. The head of the board says *saved*, *saving…* or *not saved*.

- A change made elsewhere shows up in place: what it touched is ringed for a moment and a message says how many things changed, with **undo**. Changes arriving one after another count up in the same message, and one undo takes them all off.
- If the workbench does not answer, the head says *offline · kept, retrying* and keeps trying; after a few seconds a message offers **retry now**. A change not sent yet survives a reload of the page.
- If another window removes the board you are looking at, the active board is shown, with a message that can **bring it back**.

## Talk to the board

The chat lets you change the board by saying what you want. An LLM, the language model you set up in settings › LLM, reads the board and changes it while you watch.

Open it with **talk to the board…** in the dock, right after the add buttons, with **Alt+2**, or with the same line in the Ctrl+K palette. The chat rises at the foot of the board with the board still there above it; clicking things on the board does not close it. Drag its top edge to make it shorter. Pin it with the pin in its head and it stays as a band under the board, on every board and every game, until you unpin it.

Write a line and press **Enter** (**Shift+Enter** starts a new line). For example: "a few notes and a palette for a game about a fox who carries lanterns", "group what belongs together", "add a note for each character", or "put her kept render beside her notes". The LLM can list the game's renders, the pictures you kept and the catalog's characters by itself, so you do not need to tell it where they are.

The chat can fill the catalog too: "make a character for each of these notes", "give Fox a winter variation" or "tag the forest pictures *night*". It adds characters and their variations, and puts tags on characters, assets, backgrounds, saved prompts and kept pictures, reusing the tags your game already has. It can find what carries a tag ("what is tagged *forest*?") and tidy your tags as the tags tab does: rename one, merge two that mean the same, or remove one from everything. It never makes a second character of a name the catalog already has. These go into the catalog at once, so they cannot be undone on the board; with **ask first** on, or in a line that searches the web, the chat leaves them out.

Each change it makes is a row in the chat and one undo on the board, and it is ringed as it lands. Point at a row to see its thing. Select things on the board first and the LLM reads them as "this". **stop after this change** ends a turn early. A turn makes at most 12 changes and reads, or 24 when it may use the web.

### Ask first

Turn on **ask first** in the chat's head and the LLM only proposes. Its changes are drawn on the board dashed and listed with tick boxes. Untick what you do not want (what depends on it is unticked too) and **apply**, or **discard** them all. Sending a new line discards a proposal that is still waiting. The setting is kept for each board.

The chat is kept for each board. **clear…** empties it, once you say yes; the board itself stays as it is.

### Searching the web

Web search is experimental, which its flask on the chip says, and it is off until you turn it on in settings › features. With it on, a **web** chip beside **send** lets a line search the web and read the pages it finds or the ones you name, through the provider chosen in settings › web search. The chip stays on until you turn it off.

A turn that used the web always proposes, as with ask first. Of the 24 changes and reads such a turn may make, at most 14 may search or read a page; after that the LLM is told to write up what it found. Each search is a row, and the pages it read are links under its words. With smidja-search as the provider it can also put a picture from a page it read on the board; Tavily finds pictures but does not fetch them. Without the provider's key the line is refused and says so.

### Starting from nothing

An empty board offers the chat as its first button: say what the game is about and the LLM starts the board with a few notes and a palette. An empty chat also offers a few lines to start from.

### Which model

The chat works best with an LLM that can call tools (Qwen 3, Llama 3.1 or newer, GPT-4.1). One that cannot writes down the changes it wants and the workbench makes them for it, which is less sure. The turn says so, and the workbench remembers that model so its next turn writes at once.

The chip beside **send** picks which model this board's chat asks: the one in settings, or any model of a provider you have set up and tested in settings › LLM (its **test** passed). Each model says whether it calls tools. A provider with no key, one never tested at its address, or one that is not answering, is not offered. With none tested the chip says so. Each board keeps its own choice.

The chat is experimental: settings › features turns it off.

## Let an agent work on it

An agent connected over MCP, such as Claude Code, can work on your boards while you watch. MCP is the way such an agent is given tools from another program, here the workbench.

The agent can read the boards and change them: add notes, pages, swatches, pictures (from a file, the assets or a render), sounds (kept tracks), characters' cards, drawings and groups, look at the pictures, read a picture's colours, relate things, move them into groups, edit and remove them, and make a new board. It can also list the game's [recipes](app-recipes.md) and run one on a board or a group; the run shows in recipes. It cannot remove a board, and it never asks for coordinates: the workbench places what it adds. Its changes arrive like any change made elsewhere: ringed, with **undo**, one undo per thing it did.

To set it up you need the workbench's MCP server, a small program named `workbench-mcp` that is built from the project's source (`task mcp:install` there builds it and puts it on your path). Then tell your agent about it; for Claude Code that is one command:

```
claude mcp add smidja -- workbench-mcp
```

The server finds the running desktop app by itself, and looks again on every call. If you started the workbench from the command line instead, give the server its address: `workbench-mcp --url http://127.0.0.1:31288`.

The server offers the agent every tool it has. If you only want it on your boards, give it the groups you want: `workbench-mcp --tools board` leaves out the catalog's characters, the tags and the recipes, so the agent has fewer tools to read through. The groups are `board`, `catalog`, `tags` and `recipes`, apart by commas: `--tools board,tags`.

## Keys

- **Ctrl+Z** undoes and **Ctrl+Shift+Z** (or **Ctrl+Y**) redoes.
- **Ctrl+A** selects everything.
- **Ctrl+G** groups the selection and **Ctrl+Shift+G** ungroups it.
- **L** links the two selected things.
- **N** adds a note.
- **Enter** writes the selected note or opens the selected page; **Esc** stops.
- **P** picks up the pen.
- **F** fits the board into view.
- **F2** renames the selected picture or group.
- **Alt+1** shows or folds the list.
- **Alt+2** shows or hides the chat.
- **Delete** removes what is selected.
- Hold **space** to pan.

Most of these can be changed in settings › keys.
