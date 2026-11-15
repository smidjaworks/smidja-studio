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

| ends in | when                            | example                |
| ------- | ------------------------------- | ---------------------- |
| `…`     | it opens a question or a dialog | "remove 3…", "export…" |
| `→`     | it takes you to another place   | "build sprites →"      |

The `→` is part of the words (`t("build sprites →")`), never an `IconArrowRight` after them;
a menu item's icon is not a label and may still be the arrow.
| nothing | it does the thing now | "download" |

A dialog's foot is cancel then the yes, the yes last. Cancel is "cancel", or
"close" when nothing would be lost.

## One word per action

| say                    | not                                                                                                                     |
| ---------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| choose files…          | browse, pick files (a file from disk)                                                                                   |
| choose pictures…       | (pictures the workbench already holds)                                                                                  |
| use this               | use this one, use it, take this                                                                                         |
| assign to catalog…     | add to catalog… (*add to the catalog…* makes something new of a picture; this puts a kept sheet or animation on a slot) |
| make from this picture | make…, more…, send to (the head over edit with a pipeline…, change view…, make moves…, the same words in every menu)    |
| start from its seed    | start from this picture's seed, same seed                                                                               |
| build sprites →        | send to build                                                                                                           |
| download               | export, when it only saves a file                                                                                       |
| export…                | export, when it opens a dialog                                                                                          |
| remove…                | delete, drop (discard only for a draft)                                                                                 |
| deselect               | clear selection, clear, none, drop the selection (emptying a selection or the ticked frames)                            |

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

## Numbers

- Frames are counted from 1 wherever they are shown or typed: tiles, timelines,
  counters ("3 / 8", spaced), animate's holds ("5-8=200"). The builders count from
  0; the page converts at the edge.
- Sizes are `880×1184` with the multiplication sign, in mono.
- A count beside a title is just the number; "of" only when it is a part ("24 of
  96 selected").
