# Voice

The page speaks like the command-line tools it drives: plain, lowercase, short,
and exact about what will happen.

## Case

Labels, titles, headings, empty states and hints are lowercase prose; so are
dialog and drawer titles ("remove fox?"). Proper nouns, acronyms and names people
typed keep their case (`ComfyUI host`, `LLM provider`, a character called `Mira`).
A hint of several sentences may start each with a capital.

## Buttons

A button says the verb and what it acts on: "render all prompts", "stop after
this image", "use as portrait". Never "OK", "submit" or "yes".

| ends in | when                                                    | example                                  |
| ------- | ------------------------------------------------------- | ---------------------------------------- |
| `…`     | it opens a question, a dialog or the dialog's next step | "remove 3…", "keep and build the sheet…" |
| `→`     | it takes you to another place                           | "build sprites →"                        |
| nothing | it does the thing now, even when that closes the dialog | "download", "make 2 clips"               |

The `→` is part of the words (`t("build sprites →")`), never an `IconArrowRight` after them;
a menu item's icon is not a label and may still be the arrow.

A dialog's foot is cancel then the yes, the yes last. Cancel is "cancel", or
"close" when nothing would be lost. The one exception is "not now", for a question the page
asks of its own accord and will ask again (the games merge, `shared/games.tsx`): there the
person is putting it off, not cancelling anything.

## One word per action

| say                    | not                                                                                                                     |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| choose files…          | browse, pick files (a file from disk)                                                                                   |
| choose pictures…       | (pictures the workbench already holds)                                                                                  |
| use this               | use this one, use it, take this                                                                                         |
| assign to catalog…     | add to catalog… (*add to the catalog…* makes something new of a picture; this puts a kept sheet or animation on a slot) |
| make from this picture | make…, more…, send to (the head over edit…, change view…, make moves…, the same words in every menu)                    |
| start from its seed    | start from this picture's seed, same seed                                                                               |
| build sprites →        | send to build                                                                                                           |
| download               | export, when it only saves a file                                                                                       |
| export…                | export, when it opens a dialog                                                                                          |
| remove…                | delete, drop (discard only for a draft)                                                                                 |
| deselect               | clear selection, clear, none, drop the selection (emptying a selection or the ticked frames)                            |

## One word per state

What a job, a render or a run came to is said with one word each, wherever it shows. The server's
own names (`aborted`, `interrupted`, `parked`, `needs_review`, `todo`, `begun`) are never drawn.

| state                                              | the one word                               | not                                          | where it shows                                                         |
| -------------------------------------------------- | ------------------------------------------ | -------------------------------------------- | ---------------------------------------------------------------------- |
| it was tried and an error ended it                 | **failed** (*the edit failed: …*)          | did not run, did not work, stopped           | a tile, a job's legend, a run's state, a dialog's line, a toast        |
| you ended it while it ran; what it made is kept    | **stopped** (the button: *stop*)           | cancelled, interrupted                       | a job's result, a run's state, a toast (*…: stopped*)                  |
| you took it out before it started; nothing is made | *take it off* (the line), *clear the line* | stop, cancel (*cancel* only closes a dialog) | the jobs page's waiting rows, the job panel's rows, the held notes     |
| the one image *stop now* ended half-made           | **interrupted**                            | failed, aborted (it is not a failure)        | its tile, a job's legend (*1 interrupted*), the result's hint          |
| a restart or a reload ended it; it can go on       | **cut off** (*cut off by a restart*)       | interrupted, stopped                         | a recipe run's state and step, refine's row, the jobs page, held notes |
| it stands until you let it go on                   | **paused** (a line, a render)              | stopped, held (*held* is one prompt's row)   | the job panel, the jobs page, the held notes                           |
| it stands because it needs your answer             | **waits for you**                          | parked, paused                               | a recipe run, the jobs page's group                                    |
| it stands because ComfyUI stopped answering        | **waits for ComfyUI**                      | reconnecting, offline, stuck, failed         | a running render's row on the jobs page and its stage's strip          |
| ComfyUI does not answer                            | **not reachable** (*offline* as a state)   | stopped answering, down, did not answer      | `ServiceNotice`s, the held notes; *offline* on the marks and bars      |
| made or delivered, and it needs your yes or no     | **to review**                              | review, in review, needs review              | assets' state, a catalog status, the export's *+ to review*            |
| agreed, nothing made yet                           | **planned**                                | to do (a count of gaps is *N to do*)         | a catalog status, a quest, a story step                                |
| somebody is on it                                  | **in progress**                            | begun, started                               | a catalog status, a quest, a story step                                |
| a render you said no to (its file stays)           | **dropped** (*drop*, *drop the rest*)      | discarded, removed (*remove…* deletes)       | assets, the review stage                                               |

*review* alone is the verb: the review stage, a button that opens something to decide on.

## Names that mean two things

- **version.** A frame set's version is *v<n>* (*make v2 the current*, *v2 is the current*) and a saved
  prompt's is its own (*a prompt's versions*); the app's release is a number (*added in 1.0.0*).
  Prose that could mean either says whose: *a set's version*, *a prompt's version*.
- **layers and scene.** The rail's place is **layers**, and so is what it does in prose; a
  **scene** is the catalog's entity. Words of the page that still say *scene* for layers (*open in
  scene →*, the palette's *open in scene*) are left until the place's words are next touched.
- **frame places.** Edit, sheet and layers together are *the frame places*; *step* is for
  generate's stepper. Pick is something done to a set (*pick again…*, or a clip's *decode
  frames…* leading there), not a place.

## Web search

The feature is **web search**. Who answers it is its **provider**, called by its own name:
Tavily, smidja-search. A row names its provider (*Tavily key*, *smidja-search address*), because
the settings search shows a row without its section. Never "service" on its own, and never
"adapter": that stays the library's word. A pointer says *settings › web search*.

## Messages

- **Done** says what was done, in the past: "copied 3 renders", "saved the sheet".
- **An error** says what was tried and what happened, then what to check:
  "could not reach ComfyUI at 127.0.0.1:8188: connection refused. Is it running?"
- **An empty state** says what will be here and how to start: a title, one line,
  one action. One that needs something first names it (*needs a pipeline that takes a picture*)
  and its action goes there. **Loading** says what it reads: *reading the sheet…*, never a bare
  *loading…*.
- **A hint** is one line under what it explains, `--text-tertiary`.
- **A dialog's outcome**, the line at the left of its foot, is a lowercase fragment with no
  period: what is made and what is left ("a new set · deer-walk stays as it is";
  `tests/ui/test_dialog_outcomes.py`). A dialog of steps counts them one way, "1 of 2 · the
  picture".
- **No key hints in a dialog.** A dialog (the palette, compare and review too) names no key in
  its title, body or foot, and a player's play title names none; the keys are in settings › keys.

## Numbers

- Frames are counted from 1 wherever they are shown or typed: tiles, timelines,
  counters ("3 / 8", spaced), animate's holds ("5-8=200"). The builders count from
  0; the page converts at the edge.
- Sizes are `880×1184` with the multiplication sign, in mono.
- A count beside a title is just the number; "of" only when it is a part ("24 of
  96 selected").
