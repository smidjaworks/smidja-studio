# Interaction and states

## States of a control

Every control moves through the same states with the same tokens.

| state    | how it looks                                                                                                                                                                                                                                |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| rest     | its surface and `--border-strong`                                                                                                                                                                                                           |
| hover    | one step up: a border `--border-strong` → `--border-input`, a surface `--bg-panel-raised` → `--bg-panel-hover`, a text button gains `--bg-panel-raised`; a filled button `brightness(1.08)`                                                 |
| focus    | the one ring (below)                                                                                                                                                                                                                        |
| open     | the focus ring, border `--border-input` (a select, combo or colour box while its list is open)                                                                                                                                              |
| on       | brand for where you are (a place, a tab, a step: an underline or edge bar); info for a choice that filters or switches (a filter chip, a switch, a check); the lit segment of a `Segmented` steps up to `--bg-panel-hover`; warn for a hold |
| selected | `--accent-info` border, or `--accent-info-bg` behind a row being edited                                                                                                                                                                     |
| disabled | `opacity: .4`, the default cursor, no hover                                                                                                                                                                                                 |
| error    | `--accent-danger` border and ring, the error line under the field                                                                                                                                                                           |
| busy     | the control's own spinner or the label says what it is doing ("writing…"); the button stays its size                                                                                                                                        |

## One focus ring

A focused control gets a solid 2px `--accent-info` outline at a 1px offset
(`-2px`, inside, for a row in a list, a tab and a place). The custom controls use
the same ring, with `--accent-danger` for an error. Only `:focus-visible` shows
it; a click does not. There is no second focus style.

One exception: a text written in a well (the board page) draws no ring; the
darker well is the field and its caret says it has the focus, so a ring round
the whole sheet would only frame the page.

## Lists and selection

- **A list has one lit row.** In a popover list the pointer moves the same
  highlight the keyboard uses (`--bg-panel-hover`), so only one row is ever lit;
  there is no separate `:hover` on rows.
- **Selection is blue, kept is green.** A selected tile has an `--accent-info`
  border; a kept or starred one an `--accent-ok` (or, for a star, brand) mark.
- **Selecting moves nothing.** The bulk bar floats above the key hints; tiles do
  not shift or grow a checkbox (see [`../patterns.md`](../patterns.md#a-grid-with-a-selection)).

## Closing what is open

What opens over a page closes by Escape (the innermost first, see Keyboard) and
by its ×, and by a press outside it where that press means "done with this":

| What                                   | A press outside it                                                           |
| -------------------------------------- | ---------------------------------------------------------------------------- |
| a menu, a list, a picker (popovers)    | closes it                                                                    |
| a `Dialog`                             | on its scrim closes it if it began there too, unless it is `locked`          |
| a bottom sheet (`Drawer side="bottom"`) | on its page closes it (sliding away) and still reaches the page: it is for the one thing it opened on |
| a side drawer (`Drawer`)               | stays: the page under it takes the press and the drawer follows the tile picked |

A popover drawn inside a drawer or sheet is inside it: a press there is not
outside. Closing never throws work away; what was typed is kept as it is typed:
a dialog or a drawer that takes words holds them in `createDrafts` and opens on
them again, until they are saved or sent (`lib/unsaved.ts`). One name or a path
may be lost.

## Keyboard

- Every key an action answers is in the keymap (`lib/keymap.ts`): a place
  declares its scope once, with each action's default keys and label, and
  answers actions, not keys. Settings › keys lists every scope and rebinds a
  key; the kept keys are the shared preference `keymap`, only what differs
  from the defaults. A key is written as its chord, "ctrl+shift+z": meta counts
  as ctrl, shift is kept only for a letter or digit.
- A scope may have a dotted sub-scope for a part of a place with keys of its own
  (`board.page` while a page is written, `edit.tools` for the tools' shortcuts).
  The tool in hand hears a key first, after undo, Escape and the held keys.
- Every view that is a grid or a canvas shows its keys in `KeyHints` under it,
  read from its scope, so a rebound key shows as it is bound. A gesture
  ("dbl-click", "drag") is a hint written by hand beside them.
- Escape closes the innermost thing only: a menu, then the viewer, then a dialog,
  then a drawer. Nothing under a dialog hears a key. These, Enter choosing, the
  arrows of a list and a held space or alt are declared `fixed`: listed in
  settings, greyed with a lock, never rebound. So are the keys a part answers
  only in place: in a page's list Enter starts the next item and Tab or
  shift+Tab indent it (off a list they stay the browser's), and a tool's own
  keys while in hand (the pencil's sizes, nudging, the anchors' Enter and Delete).
- A number a place reads to behave (a zoom step, a nudge, the players' seek, the
  board's double-click) is a knob (`lib/knobs.ts`), declared by that place and
  changed in settings › behaviour; a value out of range falls back to the
  default. Key hints under the views are a knob too (`shell.hints`).
- Arrow keys move inside tabs, segmented controls and lists; Enter chooses;
  ctrl+K opens the palette everywhere, and no place may reuse a shell key.
- A shortcut is written as `kbd` in `--font-mono` 11px: "ctrl shift Z", "del",
  "←". A button or menu entry that shows its key reads it from the keymap.

## Errors and layout

- **Errors don't move layout.** A field's error line is placed under it, out of
  the flow, so the row's other fields stay put.
- An error toast stays until closed; a done or info toast leaves on its own.
- A request a button started shows its error by the button (`useAction({inline})`)
  when the button is in view, else as a toast.

## Status colours

A long job (writing prompts, rendering, a build) is shown by the stage that
started it and by a strip elsewhere. State colours mean one thing each,
everywhere they appear (segment bars, tiles, chips, the strip, the log):

| state         | colour                                      | where                                                |
| ------------- | ------------------------------------------- | ---------------------------------------------------- |
| running       | `--accent-brand`, pulsing                   | the live segment, the step bar, the strip's fill     |
| done          | `--accent-ok`                               | a finished segment, a rendered chip, a kept mark     |
| failed        | `--accent-danger`                           | a failed tile, the error panel, a strip that stays   |
| current phase | `--accent-info`                             | the phase chip being worked on, a running tile frame |
| waiting       | grey (`--border-strong`, `--text-tertiary`) | queued segments and tiles                            |
| paused, held  | `--accent-warn`                             | a paused render, a held prompt's row, chip and tiles |
| interrupted   | grey stripes                                | an image stopped on purpose; never red               |
| skipped       | `--border-subtle`                           | a step the run left out                              |

Green is always *done*, never an action on offer.

## Reduced motion

Spinners, pulses, the caret, the shimmer, the striped step bar, the jobs ring
and every slide are under `@media (prefers-reduced-motion: reduce)`, which turns
them off. A spinner becomes a still ring; the state colour carries the meaning
on its own. What slides in (the rail, a drawer, the bottom sheet, a toast) fades
in instead.

## Accessibility floor

- `--text-primary` and `--text-body` reach 7:1 on every surface in every theme;
  `--text-secondary` reaches 4.5:1 on the page, a panel and a raised surface
  (4.1–4.6 on a hover). `--text-tertiary` reaches 4.5:1 on a panel, and 3.9–4.3:1
  on a raised surface; it is for hints and captions, a step quieter than a label.
  `--text-faint` is for marks only and never carries the only copy of something.
- An accent used as text or a ring reaches 3:1 on a panel, and the brand as text
  (`--accent-brand-ink`, never `--accent-brand`) 4.5:1 there; text on a filled
  button reaches 4.5:1 (`--accent-brand-text` is dark in every theme). Where one
  falls short it is listed in [`../drift.md`](../drift.md); none does today.
- Colour is never the only signal: a state also has an icon, a word or a shape
  (the done tick, "held", stripes).
- Toasts live in an `aria-live` region; an error is also an `alert`. Dialogs are
  `role=dialog` with a name, and take and give back focus.
