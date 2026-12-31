# Story

The story place is where you plan and write what the game tells. You break the story into acts, quests and steps, see what each step still needs from the [Catalog](app-catalog.md) before it can be built, and write what is said in a step as a dialog. Come here when you want to know what happens in the game, in what order, and which characters and places it calls for.

There are two views of the same quests, switched in the head: the **outline**, with a quest's card beside it, and the **map**. A step's dialog has a page of its own.

The place is experimental, and settings › features turns it off. It stands on the catalog, so turning the catalog off turns the story off too.

## The words

- An **act** is a group of quests.
- A **quest** is one thing the player does: a **main** quest, a **side** quest, or a character's **barks** (the short lines it calls out).
- A **step** is one beat of a quest: what the player does, where, and with whom.
- A **flag** is a short name for something the story remembers, such as *miller's key*.
- A step **owes** what the catalog does not have for it yet, such as a background or a portrait.

## The outline

The outline lists the acts, with their quests as rows under them. Each quest's row shows its steps as pips (empty for planned, half for in progress, full for done), its kind and how many steps it has, and how much it still owes.

To start, press **+ quest** and give it a name. The first quest makes *act 1* by itself, and **+ act** adds more. Click a quest to open it on the right. Drag a quest or an act by its handle to reorder it. A row's **⋯** menu renames or removes it. Removing an act or a quest removes its steps too, after asking. The catalog's characters, areas and pictures stay.

![the story's outline: one act with one quest on the left, and the quest's card on the right with its summary, the flags it needs and gives, and its steps, the second step unfolded to its goal, place, characters and flags](../figures/place-story.png)

## A quest

The quest's card shows its name (click it to rename), its kind, its status, the act it is in (choose another to move it) and arrows to the quests before and after it. Its status is read from its steps: planned, in progress or done.

Below are its **summary**, a sentence or two on what the quest is about, and the flags the quest needs and gives. Each flag links to the quest on the other end of it. Then come its steps as a table: the step's state and goal, where it happens, who is in it and what it owes. A quote mark on a step means it has a dialog.

### Steps

**+ step** adds an empty step and unfolds it. Click any step's row to unfold its form right under the row:

- **goal**: what the player does here, in a sentence.
- **where**: one of the catalog's areas.
- **who**: the catalog's characters in it. **+ a character…** adds one.
- **staging**: how the beat is shown: as an **overlay**, **in the world**, or as a **bark**.
- **dialog**: what is said in this step (see [A step's dialog](#a-step-s-dialog)).
- **needs** and **gives**: the flags that must be set before the step can start, and the flags it sets when done. Type a flag and press **Enter**, or pick one the story already uses from **known**.
- **state**: planned, in progress or done.

A field is saved when you leave it, and a chip at once. One step is open at a time: **↑** and **↓** unfold the step above or below, and **Esc** folds it. To move a step on without opening it, click its pip: planned becomes in progress, then done.

### Steps from writing

**+ steps from writing…** takes a few sentences about the quest and has the LLM you set up in settings › LLM break them into steps. The steps are listed first, each with the place, the characters and the flags it named. A place or a character the catalog has is shown in green. One the model made up is shown in amber, and the step is added without it. Tick the steps you want and press **add n steps**; nothing you did not tick is added. **write again** asks once more.

While no model is known to be ready (no key stored, a failed test, or never tested), the dialog says so and links to settings › LLM. Steps written and not yet added wait until you add them or close the window.

## What a step owes

A step owes whatever the catalog does not have for it yet:

- a background with a picture, for the area it happens in;
- a portrait, for a character in it;
- a flag it needs that no quest gives;
- whatever the lines of its dialog owe: a speaker who is not a character yet, a character with no portrait, a background that names an area the catalog lacks or one with no picture, or a jump to a dialog that is not there.

What is owed shows as chips: on the step, along the foot of the quest's card, on the quest's row, and as one count for the whole story in the head. A chip takes you where the thing is made. All of it is in the [catalog](app-catalog.md): a missing background opens the area it belongs to, a missing area opens the form of a new one, and a missing portrait opens that character. A flag nobody gives and a dialog that is not there are only named, since you fix those here.

If you later remove a character or an area in the catalog, its steps stay, without it. The catalog counts them before it removes anything.

## Flags

A step **gives** a flag when it is done and **needs** one before it can start. Flags are shared by the whole story: a quest that gives *miller's key* and a quest that needs it are joined by it, and the map draws an arrow from the one to the other.

## The map

The map shows the whole story at once: a lane for each act and a node for each quest, with its kind, its step pips, what it owes and the flags it gives.

A solid arrow comes from a flag: it runs from the quest that gives the flag to every quest that needs it, with the flag's name on it. You do not draw these. A dashed line is a tie you draw yourself. A quest that needs a flag nobody gives is outlined in red and names the flag.

Click a node for its card: what it needs and from whom, what it gives and to whom, its ties, and **open the quest**. To draw a tie, choose **relate to…** there, then click the other quest.

Drag a node to place it, and it stays there. **tidy** lays the lanes out again, and **fit** shows everything. The wheel zooms and dragging the background pans.

## A step's dialog

In a step's unfolded form, **write one…** makes the step's dialog and opens its page. Later, the button with the dialog's name opens it again. The page's head shows where the dialog belongs, its name (click it to rename), and counts of its lines, choices, ends and jumps.

The page is a **script**: one row per line, read from top to bottom. Click the row at the foot and type a line. **Enter** keeps it and opens the next. What you type decides what kind of line it is:

- `Old Tinker (gruff, wants to be left alone) [door creak]: Keys are for people who pay their way.` is a character's words: a name, a colon, the words. In round brackets goes the expression and, after a comma, the intent: what they want from whoever listens. The sound goes in square brackets. Both brackets are optional.
- `♪ tense theme`, `▣ mill yard` and `🔊 coin` change the music, change the background, or play a sound. You can also write `music:`, `background:` and `sound:`.
- `‣ I'll clear them. → clear if imps cleared` is one option of a choice. After → comes the label it goes to, and after *if* its condition. `>` or `-` starts an option too. Options that follow each other are one choice. An option with no → carries on to the lines below.
- `== clear` is a label: a block of lines starts here, and choices go to it by this name.
- `→ the water runs` jumps into another dialog, by its name.
- `ends · gives miller's favour` is an end, with the flags it gives.

Click a row to change it as text. **Enter** keeps it and opens a new row under it, leaving the row keeps a change too, **Esc** leaves the row as it was, and **×** takes it out, after asking. A row the script cannot read stays open until you correct it.

A speaker becomes the catalog's character of that name, and a row shows what it still owes: *no such character*, *no portrait*, *no picture* for a background, *no such area*, *no such dialog*. Renaming a character, an area or a dialog rewrites the rows that name it, so nothing comes loose.

## The flow

**flow** in the head draws the dialog as blocks with the choices between them. It is read from the script and never drawn by hand. A block is the lines from one label to the next, and the first block is *start*. The lines between blocks are:

- a choice, with the option's words on it;
- a jump into another dialog, dashed;
- a block that simply goes on to the next, grey.

A red dashed stub is a label or a dialog that is not there. Drag a block to place it, **tidy** lays them out again, and **fit** shows everything. Click a block and choose **open in the script** to land on its first line.

**flow beside**, on the script view, keeps the flow at the script's side. The block you are editing is lit in both, and a click on a block scrolls the script to it.

## What is not here yet

A screen that plays the dialog, an export for Dialogic (a dialog add-on for Godot) and translations are planned and not built.
