# Story

What the game tells: acts, quests and their steps, what each beat still needs from the catalog, and what is said in a step. Two views of the same quests: the **outline**, with a quest's card beside it, and the **map**; a step's **dialog** has a page of its own.

The place is experimental: settings › features turns it off. It stands on the catalog, so turning the catalog off turns it off too.

## The outline

Acts are groups; quests are the rows under them. Each row shows its steps as pips (empty, half for in progress, full for done), its kind, and how much it still owes. Click a quest to open it on the right. Drag rows by their handle to reorder them. **+ quest** and **+ act** ask for a name; the first quest makes *act 1* by itself.

## A quest

The card shows the quest's name (click it to rename), kind (main, side or barks), status, its act, and the quests before and after it. Below are its summary, the flags it needs and gives, and its steps as a table.

- **Click a step** to unfold its form right under the row: the goal, where it happens, who is in it, how it is staged, its dialog, the flags it needs and gives, and its state. Fields save when you leave them. **↑ ↓** move to the step above or below, **Esc** folds.
- **Click a step's pip** to move it on: planned → in progress → done.
- **+ step** adds an empty step. **+ steps from writing…** takes a few sentences about the quest and has the writer's model break them into steps you tick before they are added. While no model is known to be ready (no key stored, a failed test, or never tested), the dialog says so and links to settings › LLM. Steps written and not yet added wait while the page is open; the browser asks before a reload would lose them.

## What a step owes

A step owes what the catalog does not have yet: a background with a picture for the area it happens in, a portrait for a character in it, a flag it needs that no quest gives, and whatever its dialog's lines owe (a speaker that is not a character yet, an area or a dialog named that is not there). The owed chips along the card's foot take you where each is made.

## Flags

A flag is a short name for something the story remembers, such as *miller's key*. A step **gives** a flag when done and **needs** one before it can start. Flags are shared by the whole story; the map draws an arrow from the quest that gives one to every quest that needs it.

## The map

A lane per act, a node per quest. Solid arrows come from the flags; dashed lines are ties you draw yourself with **relate to…**. A quest that needs a flag nobody gives is outlined in red. Drag a node to place it (it stays there), **tidy** lays the lanes out again, **fit** shows everything. The wheel zooms, dragging the plane pans. Click a node for its card and **open the quest**.

## A step's dialog

In a step's unfolded form, **write one…** makes the step's dialog and opens its page; later the button there opens it again. The page is a **script**: one row per line. Click the row at the foot and type a line, **Enter** keeps it and opens the next:

- `Old Tinker (gruff) [door creak]: Keys are for people who pay their way.` is a character's words; the expression and the sound in brackets are optional.
- `♪ tense theme`, `▣ mill yard`, `🔊 coin` change the music, the background, or play a sound (`music:`, `background:`, `sound:` work too).
- `‣ I'll clear them. → clear if imps cleared` is one option of a choice: → the label it goes to, *if* its condition. A run of options is one choice; an option with no → falls through.
- `== clear` is a label: a block starts here. `→ the water runs` jumps into another dialog by its name. `ends · gives miller's favour` is an end, with the flags it gives.

Click a row to change it as text; **Esc** leaves it alone, **×** takes it out, after asking. Renaming a character, an area or a dialog rewrites the rows that name it, so nothing comes loose. A speaker becomes the catalog's character of that name, and a row shows what it still owes: no such character, no portrait, no picture for the background, no such area, no such dialog.

## The flow

**flow** in the head draws the dialog as blocks and the choices between them, read from the script: a block is the lines from a label to the next, an edge a choice (its words on it), a jump (dashed), or a block going on to the next (grey). A red stub is a label or dialog that is not there. Drag a block to place it, **tidy** lays them out again, **fit** shows everything; click a block and **open in the script** to land on its first line. **flow beside** keeps the flow at the script's side: the block you are editing is lit in both, and a click on a block scrolls the script to it.

The dialog screen, an export for Dialogic (a dialog add-on for Godot) and translations are planned next.
