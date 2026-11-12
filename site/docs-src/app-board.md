# Idea board

A free canvas where a game starts: reference pictures, notes, colour swatches and groups, with named links between them ("Fox Girl → favourite weapon → Lantern blade"). What is on it can be turned into characters, prompts and palettes.

## Boards

A game can have several boards, each a tab. **+ new board** makes a blank one, a copy, or one from a board file. A board can be renamed, duplicated, exported as a board file (`.smidjaboard`, with its pictures under the names they came with; also offered as a plain `.zip`) or as markdown, and removed (removed boards can be brought back).

## What goes on a board

- **Pictures**: from the library, a render, or a file dropped or pasted.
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

## The list beside the board

Everything on the board is listed in a strip at its left, the way the editor lists layers: groups top to bottom with their things under them, then the things in no group, each with a thumbnail and what it is.

- Click a row to select its thing (**shift** or **ctrl** to add more); the board brings it into view if it is off screen. Point at a row and its thing is ringed on the board.
- Double-click a picture or a group to rename it (or **F2**); double-click anything else to zoom to it.
- On the board, double-click a group's frame (away from the things in it) to select the group.
- Right-click a row for the thing's menu, plus **show on the board**, **send to back** and **take out of** its group.
- Drag a row onto a group to put the thing in that group.
- **find on the board** keeps the rows whose name or words match.
- The selected thing's relations are at the strip's foot. **Alt+1** folds the strip (its relations then float in the board's corner).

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

The chat button at the right of the board's head (or alt+2, or **talk to the board…** in the
palette, ctrl+K) opens a chat rising at the foot of the board, with the board still there
above it; clicking things on the board does not close it. Pin it with the pin in its head
and it stays as a band under the board, on every board and every game, until you unpin it. Say what you want ("a few notes and a palette for a game about a fox who carries lanterns",
"group what belongs together", "add a note for each character", "put her kept render beside her notes": it can list the game's renders and what you kept, and put one on the board); the LLM reads the board and changes it while you watch, each change a
row in the chat and one undo on the board, ringed as it lands. Point at a row to see its thing.
Select things on the board first and the LLM reads them as "this". **stop after this change**
ends a turn.

Turn on **ask first** in the chat's head and the LLM only proposes: its changes are drawn on the
board dashed and listed with tick boxes. Untick what you do not want (what depends on it goes too)
and **apply**, or **discard** them all. The chat is kept per board; **clear…** empties it, once you say yes.

The chat can also look things up on the web. Turn on **web search in the board's chat** in
settings › features (it is experimental and off at first), store a Tavily key in settings › LLM
(**web search key (Tavily)**; what you search for is sent to Tavily), then click **web** by
**send** before a line. The LLM may search for that line only: each search is a row, the pages it
found are links under its answer, and its changes are always proposed, as with ask first, since
a page's text is not yours to trust.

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

`workbench-mcp` is an MCP server through which an agent such as Claude Code reads your boards and
works on them while you watch. It can add notes, pages, swatches, pictures (from a file, the library or a
render), drawings and groups, look at the pictures, relate things, move them into groups, edit
and remove them (the same tools the board's chat uses). Its changes arrive like any change made
elsewhere: ringed, with **undo**, one undo per thing it did.

Install it with `task mcp:install` (it lands on your PATH as `workbench-mcp`), then add it to
Claude Code:

```
claude mcp add smidja -- workbench-mcp
```

Claude Code started in the repo finds it by itself, through the repo's `.mcp.json`.

It finds the running desktop app by itself. For a workbench started from the command line, add
`--url http://127.0.0.1:<port>`. It places things for you, never asks for coordinates, and cannot
remove a board or make anything.

## Keys

**Ctrl+Z** / **Ctrl+Shift+Z** undo and redo, **Ctrl+G** groups, **F** fits the board, **L** links the two selected things, **N** adds a note, **P** picks up the pen, **F2** renames, **Alt+1** shows or folds the list, **Delete** removes.
