# Design decisions

A log of why the workbench UI looks and behaves the way it does where the answer
is not obvious from the class list. [`README.md`](README.md) is the system,
[`components.md`](components.md) the catalogue; this file is the reasoning, so a later
change can see what it is overturning. The entries headed with a date first run newest first
(2026-12-20 down to 2026-10-05); those after them, headed with the date last, were added at the
end in the order they were made.

Scope: these decisions were made in asset-workbench. Where sprite-workbench is
affected it is said so.

## 2026-12-23 · Edit: canvas size is a tool, and pixels are deselected

The canvas is made larger or cut by a tool on the rail, not by a dialog as in Photoshop (canvas
Di8q9DxePdiLxT9pAM7rms, A over B): the edges are dragged on the picture and the numbers are in the
size tab, whose *canvas | scale* says apart what adds room and what resizes. Its box borrows the crop
box's handles. A cut into the character is said and allowed, since undo takes it back. Its key is S:
K plays the frames.

*Clear the selection* is *deselect* again, in edit too. Beside *erase the selection* it read as
taking the pixels out, and it was not found in the frame's menu. Frames are *checked* and
*unchecked*, so the word is free. It stands first in the selection's rows.

## 2026-12-21 · Edit: one strip head, one scope, one filled button

The review of the edit page (canvas 6rWxswnqEiCdUcnMXLvfmu) found one thing said in several places:
what the work goes to in five (a scope row a tab, two *apply to*s, the frames tab, a batch chip), the
frame's number in three, the heights in two strips. Each is said once now: the frames in the
filmstrip's head and the panel's *work on* row, which are one state. A tab's take is tonal and the
save is the page's one filled button, so `Transport` got `quiet` and `SaveSplitButton` `filled`. The
save names the version it makes and stays; the sheet is a press of its own. In a window under 1000 px
high `PanelTabs` opens one dock (`oneOpen`), because two left neither tab the room to show its own
button; the person's layout is kept for a taller one. No key is written on the edit page; tooltips, menus and settings › keys name them.

## 2026-12-20 · Tabs are three parts, not four

A tab is `Tabs` (the parts of a dialog, a place or a drawer, one shown at a time), `TabStrip` (a
place's own tabs that close, rename and hold menus, a named toolbar) or `PanelTabs` (docks of tabs
that drag). `ChipGroup` lost its `kind="tab"`: the saved prompts
drawer's *prompts · styles* is a `Tabs` now, since chips choose a value and tabs show a part.
`Tabs` and the docks share one arrow-key helper (`ui/roving.ts`); `Tabs` names the region it shows.

## 2026-12-19 · Every file-open is the system's window

The dialogs canvas (TODO canvas 2026-12-19) decided that a folder or a file is chosen in the
system's own window, with its pinned folders, drives and search. `FolderField` keeps its path and
*choose…*, shown only in the desktop window, and lost the folder list it drew under them (and
`GET /browse` behind it). A browser cannot reach that window, so there the path is typed.

## 2026-12-19 · Four dialog kinds, the settings' rows in a form

The approved "Dialogs, one set" page draws every dialog as one of four kinds: a question (440),
a form of rows (680), a picker (880, 1120 with pictures) and a tool (1120). They are new `Dialog`
sizes (`question`, `rows`, `chooser`, `tool`) beside the old ones rather than the old ones
resized, so a dialog changes kind only when its board is built and nothing else moves under it.
A form's rows are the settings' own `.set-row`, with a 300 column instead of settings' 340, so a
form and a settings page read alike. The 880 size is `chooser`, not `picker`: `.picker` is
already the class `PickerDialog` puts on its box. *cannot be undone* moves out of a question's
body into its foot, after the outcome, and the foot's key hints go.

## 2026-12-16 · Making asks in a bar, not in a dialog

In the window canvas, rows a and b (picked). The edit dialog covered the pictures it was about, asked
eight things where one changes from time to time (the words), and closed on every render, so a second
try started over. In the window the selection bar, already at the foot, takes the words; the rest is
one chip that says it and opens a panel over the bar; the results land beside their picture and the
bar stays. The order never changes: back, what it acts on, the words, +, the chip, one filled button.
*Again* asks nothing, since it was confirmed as it stood: it renders and can be undone.

A dialog stays where an answer is needed before anything else can happen (removing, a name that is
taken, exports). The alternative drawn, everything in the right pane, took the words away from the
pictures and needed the pane open.

## 2026-12-04 · The title bar is the window's caption, and status moved to the foot

Desktop look canvas, row T (T5 = T3, picked). The desktop window showed Windows' caption (the
icon and *Smidja Studio*) over the app's own title bar (the mark, *smidja studio*, the game):
the name and the mark twice, and 32px of chrome that did nothing the bar under it did not. The
window is frameless now and the app's bar is its caption, as Docker Desktop's is: it drags the
window, a double-click maximises, the edges resize, and its right end holds the window's own
minimise, maximise and close (`WindowControls`), Windows' 46px and its red close, so they read
as the system's buttons in the app's colours. Windows keeps drawing the border (in the theme's
colour), the shadow and the rounded corners; Windows 11's snap layouts on hovering maximise are
lost, since the page's maximise is not a system button (see the shell spec). In a browser the bar
is what it was, less the status icon.

The status icon left the top for a status bar across the foot, in the window and in a browser:
the top is where a person goes to act (search, jobs, history, settings), the foot where they
glance at how things are. At the foot there is room to name what the icon only counted (ComfyUI
and the host in use, the LLM and its connection, the version), each still opening the one status
panel; what else needs a look (a game's engine behind, another check down, news) gets an item
only while it does, so the S3 rule holds: a new source is a row in the panel and, if it earns
one, a line in `app/status_bar_items.ts`, never a mark of its own. The bar's left says the place's
count and selection, which a place says through `usePlaceStatus` without the bar knowing it. The
middle of the title bar, free now, is the search: a way into the ctrl+K palette, not a second
search, for people who never learn the key.

## 2026-12-04 · A dialog is as big as its fields

Desktop look canvas, row G. A medium dialog was 880 by min(820px, 86vh) whatever it held, so a
form of four fields stood in a box half empty, and an option card said a sentence for every
choice. Small, the new `form` (560) and medium are now as tall as their fields up to that
ceiling; only a medium dialog with tabs keeps it on every tab, since a box that jumps as the
tabs change is worse than one that is a little empty. Large keeps its fixed height: it holds a
picker, a canvas, a grid or a preview, which fill whatever they are given. The board's make and
export dialogs and import into assets were 560 through a class of their own; they are `form`
now, so the list of dialogs that size themselves shrank by three. Enter says a dialog's yes in
`Dialog` itself, once, rather than in each dialog that remembered to; it leaves a key a field or
a button took alone, so a path field still browses on Enter.

## 2026-12-04 · One table component, and a details pane beside the list

Desktop look canvas 2026-12-04, row L: the assets gain a details view (rows, not tiles) and a
details pane. The table is `DataTable`, a general component, not the assets' own markup, because
the page already draws five tables by hand (the prompts table, the disk's, the game's, a model's
uses, the pipelines') and each would grow its own sorting, keys and selection the next time it
needs them; one component keeps one sort model (`lib/table_sort.ts`), one heading look and one
row look. Its look is the prompts table's (`.ptable`'s rules take `.dtable`), the table the
page had made best, rather than a second look; and its keys are the grid's own cursor, because
a row carries `data-at` as a tile does, so a person moving between tiles and rows keeps every
key and the one selection. The prompts table stays on its own markup for now (a `tbody` a
prompt, its editor opening under it, which `DataTable` does not draw): drift.md says it moves.

The pane is not only the viewer because the viewer covers the list: to read what a thing is,
then the next, the person opened it, read, closed it and lost their place. The pane stands
beside the list (the list narrows; nothing is covered), follows the cursor, and folds away with
one key; the viewer stays where a picture is looked at whole, compared, edited or turned (details
↵ opens it). With several selected the pane says what they share rather than offering actions:
the selection bar already acts on them, and two places that act would differ.

## 2026-11-24 · A choice's hover card is the ? popover

TODO canvas 2026-11-24, 2A: edit's method tiles said what they were, and why a greyed one was
off, in a native `title`, which looks like the OS rather than the page, cannot hold the guide's
link, and is the *title of sentences* component-catalog.md forbids. They now open a card on
hover (after 400 ms) or keyboard focus, `HoverTip`, which draws HelpTip's own popover (`HelpPop`,
`.dd-list.help-pop`) rather than a tooltip look of its own, so help in the page has one look and
one source of words (the guide's help line). It is a `role=tooltip` the control names in
`aria-describedby`, not a dialog: it takes no focus, and Tab from the control reaches its link. A
greyed tile is `aria-disabled` instead of `disabled`, so it can still be hovered and focused for
the reason, which shows as a warning (`--accent-warn`, the warn icon). A click's focus opens
nothing, so choosing a tile never leaves a card over the panel.

## 2026-11-23 · A tree row of its own, not a layer row

The sets and characters canvas (C1, https://claude.ai/artifact/DzsSbTgnRG5vT1o92MpQuU) shows the
frame sets as one tree: character › set › its versions, sheets and users. `LayerRow` already
indents (`.depth-1`) and folds (`.layer-fold`), but it is a layer: 44px tall with a 34px
thumbnail, an eye and a lock, and its fold is a pair of chevrons swapped. The tree's rows are
`TreeRow` (`ui/tree_row.tsx`), a new part: the same hover and radius as `.layer-row`, half its
height, four levels of 20px indent, a mono mark with a strong border for the version a set is
at, and FoldSection's own chevron (`.fold-chev`, turned 90° while open), so a fold reads the
same in a form and in a tree. Which rows are open is the caller's (the tree keeps it as the
person's pref); the row only asks.

## 2026-11-21 · One status icon over a mark per service

Canvas 2026-11-21, S3 (row 6): the title bar no longer carries ComfyUI's always-visible mark, a
mark per connection that stops answering and a dot on the gear for a newer version; it carries
one status icon (Lucide *activity*), quiet and wordless while everything answers, red with a
count while some need a look, blue while there is news. A press opens the status panel, a
`.dd-list` popover as HelpTip's is (`role=dialog`, not a menu, since its rows hold buttons of
their own): a row per source with a dot, its name, a state line and one `btn text small`
action. S1 (a dot per service) and S2 (marks) were not picked: every new service (the game's
engine sync) would have widened the bar, where here it is one more row registered in
`state/status_sources.ts`. What is lost is ComfyUI being seen up at a glance; a render that
cannot reach it is still off, and every step that renders still says so (`ComfyNotice`, the
2026-11-20 entry below). A failing check no longer wears ComfyUI's offline mark and a newer version no longer
dots the gear (a toast still says it once), and the 2026-11-20 entry's *offline* is not in the
title bar: the status row says *no answer: <why>*, or *key refused* / *needs a key*.

## 2026-11-20 · The relations map is worked like a board

A tie was made only through *relate two…*'s form (TODO 2026-11-20, 8). The TODO canvas's row R
(R1 + R2 + R3 picked) gives the map the board's own parts, moved into `shared/` so neither draws
them alone: a card's relate dot dragged onto another card, its dashed ghost line, the selecting
box and the minimap. The kind is asked at the drop in the page's `ContextMenu`, each kind with its
line, and a click saves the tie one way and opens it in the editor: the kind is the one thing a
tie cannot be without, the rest is said after. The box is drawn with shift, not by a plain drag as
on the board: the map, like the story's maps on the same plane, pans when dragged, and a person
who pans it daily should not find it selecting. Who is on the map is the game's pref
(`catalog.relations.cast`, beside the places), not a column: a character tied to another is on it
unless taken off, the rest wait in the cast list, so a catalog of many characters keeps a map of
the ones that matter.

## 2026-11-20 · A service that does not answer is one ServiceNotice

ComfyUI being down was said four ways (TODO canvas 2026-11-20, row N): a warn box in the render
bar, describe, refine and the level split, a grey hint line over a pipeline's parameters, a
different box for the paused line (`.waiting-note.held`), and nothing at all in six dialogs that
render; meanwhile the render bar said *✓ ready* and its button stayed orange. N1 was picked over a
title-bar chip (N2) and one band per place (N3): one `ServiceNotice` (`ui/service_notice.tsx`) in
the old `.comfy-offline` look, a warn-tinted band, with a state (*down*, *key*, *untested*,
*paused*, *saved*) that picks only its icon and whether it is an alert, and a one-line `compact`
form without buttons for a dialog that only needs to know. ComfyUI's (`ComfyNotice`), the model's
(`ModelNotice`), the held lines' and the saved-values line are all it, so the per-container boxes
and the hint line are gone. While ComfyUI is down every action that would render is off (the
render bar's button is off; its notice above is the one thing there that says so, with no state
pill beside the button: 2026-12-04, three marks in one corner read as a bug), since the server
refuses it at once anyway. The words are one: *not reachable* in a sentence, *offline* only as a
short state (the status mark). No new token: it is the warn pair the box already wore.

## 2026-11-18 · The rail's runs are cards

The rail set its runs (make, kept, plan) apart by a hairline and 8px above each heading but the
first, and they still read as one column (TODO 2026-11-18: hard to find one's way). Of the TODO
canvas 2026-11-18-b's rail rows (a bigger gap, tinted runs, gaps alone, cards) R5 was picked: each
run is a `.place-run` box. It is a structural panel, not a card in the README's sense: a hairline
on `--bg-panel` at 8px corners, no shadow, so the rule stands. The foot (the game, the guide) is
not a run and stays loose. The last flow place lost its ▾, which pointed into the next run.

## 2026-11-18 · The open dialog has one yes

The open dialog had two yeses, *open game* and *open on frames or video*, whose filled and tonal
swapped by the door that led there, so the same dialog's main button moved. The dialog consistency
canvas (6B) makes the way a choice in the body (`OptionCards` *open it*) and leaves one filled yes
that says it, as a foot holds words only. It starts on what the folder holds where the page can
tell (a game when `.asset-workbench/` is in it); nothing reads its pictures or videos, so a
folder of footage is still told by the door.

## 2026-11-18 · An export chooses its engine as cards in the body

The level export chose its engine in a `SelectBox` inside its title, the game export in a wide
`Segmented` under *where*, the gaps hand-off its format in a `Segmented`; the board and images
exports already used `OptionCards`. The dialog consistency canvas (4A) gives every one cards in the
body, each with a line on what it writes: the engine or format is the export's biggest choice, a
line on what it writes is what tells Godot's from Unity's, and a select in a title is found last.
The conflict question had two captions (*files changed since written*, *files changed in the game*)
and is now one, `ConflictChoice`.

## 2026-11-18 · A taken name: the chips are the answer

Making a set under a taken name was asked three ways: a `ChipGroup` *if the name is used* (build
sprites), one *if the name is taken* (import frames), and a `Switch` *replace the set called …* that
came only on a clash (a mirrored copy, frame edit's results), and a replace was then asked again in
a `RemoveDialog`. The dialog consistency canvas (3A) keeps the chips, `IfTaken`, in every one:
*add to it* is a real use in build sprites and import frames, which the switch alone would drop,
and chips that are always there are found before the yes is pressed, where a switch that appears
on a clash moves the form. With the choice made in the dialog a second question is one too many;
what a replace drops (versions, cutouts, hand work) is said under the chips instead, as a warn line,
while the yes is still to press.

## 2026-11-18 · A set's version is one select with pictures

The frame places (2026-11-17) first drew a set's versions as history cards in the viewer, a `Segmented` in
the assets band and words inside the set's label in edit's set bar: one thing chosen three ways. The
dialog consistency canvas (2B) keeps one: `VersionSelect`, a `SelectBox` whose options carry the
version's first frame (`thumb` on a choice, `.dd-thumb`), *v<n> what made it* and its line. Every
save is a version, so the list grows; a select holds thirty as well as two and searches itself past
eight, where cards or a `Segmented` run out of room. The picture is what tells two versions apart
(a cut-out against its frames), so it rides in the closed box too. The set bar shows it always, v1
alone included, so where the version is never moves; there a choice makes it the current again
(what the frame places read), in the band and the viewer it only plays it, beside *make v<n> the
current*. The cards stay what history is drawn as (`History`).

## 2026-11-17 · The frame places: versions as cards, sets by source, the sheet in the set bar

The build places rethink canvas split the one compose place into three frame places (edit, sheet,
layers) and gave a set's frames versions (ADR 0004). Two choices are not obvious from the class
list (a set's versions, first drawn as cards, are one select since 2026-11-18, above). The frame sets left their place for a kind chip of
the assets and gained a *by source* layout (board B): each clip or folder with the sets made from
it, then the sheets packed from them as `SheetTile`s, an `ImageTile` card with a *sheet* kind
badge, so a sheet sits beside its sets in the same tile as everything else in assets. The sheet
place has no stepper: its set bar opens a sheet by name (`SheetOpener`, a `SelectBox` with
*+ new sheet from <set>…*), since a sheet, not a step, is what the place is on. Each step's ms
(`StepTimes`) moved from the layers place's timeline to the sheet's *what plays*, where the timing
is owned.

## 2026-11-17 · One caption style above; one error block at the body's end

Dialogs had three captions: an upper-case 11px tertiary one (`.fedit-cap`, `.sent-text-cap`), a
12px one put by hand over a bare control (`.rot-cap`), and the components' own `label.field`; some
selects had none (the variant dialog's pipeline). D1 of the dialog captions canvas keeps one:
every caption in a dialog sits above its control in `label.field`'s look (12px, `--text-secondary`,
4px over it), through the control's own `label` where it draws above (`TextArea`), `Captioned`
where it has none, `.field-cap` over a group. The upper-case micro head stays for a group outside a
form. A foot's control (change view's clip pipeline) keeps its caption beside it, as a `Select`,
so the foot stays one row. What went wrong is one `DialogError` at the end of the body (or of its
form's column): a danger-tinted block with a warning icon, never a red line in the middle of the
fields or in the foot, so the fields above it do not move when it comes.
`tests/ui/test_no_hand_rolled.py` holds both.

## 2026-11-15 · A menu's rows all have an icon or none has; a footer's buttons are words

The 2026-11-01 rule (every row of an action menu has an icon) had worn: read through on
2026-11-15, some 45 modules hold menu rows, and of their lists these mixed the two.

| menu                                            | what was mixed                                        | now                         |
| ----------------------------------------------- | ----------------------------------------------------- | --------------------------- |
| level: the plane's, a thing's, a layer's, tiles | add, duplicate, replace, remove had icons; camera, in | every row an icon           |
|                                                 | front, solid, forward, back, flip, show/hide had none |                             |
| a saved prompt's ⋯                              | edit, variation of…, make a root bare over a red      | every row an icon           |
|                                                 | remove… with its bin                                  |                             |
| generate's *+ new tab*                          | a pipeline had its kind; duplicate, blank, every      | every row an icon           |
|                                                 | pipeline…, reopen had nothing                         |                             |
| prompts: *copy to a tab*                        | a tab had its kind; *a new tab…* nothing              | every row an icon           |
| prompts: the batch's *more*                     | save had a bookmark; download nothing                 | every row an icon           |
| settings: a program's ⋯                         | detect, choose had icons; *use the one found* none    | every row an icon           |
| animate: a run's right-click                    | *play more than once* alone had an icon               | words only, as edit's menus |
| refine: *the picture to match*, its footer      | the one footer button of 55 with an icon (a tick)     | words                       |

Nothing else mixed. The lists that are words only (the board's, edit's, tabs', the set bar's)
and those that are all icons (assets, the viewer, the catalog reel, compose's rows, the frame
sets, story) were already whole. So the rule is said by menu, not for all: a menu is one or the
other, and which goes by what it is ([patterns](patterns.md#menus)). Edit's three colour dots
stay: a dot is the colour the row will use, which no other row has to show. A test reads every
list for a mix (`tests/ui/test_menu_icons.py`); it cannot see a menu put together from two
places, which is why the board strips the make list's icons rather than trusting each caller.

## What is sent is one text, yours once you touch it (2026-11-15)

Make moves built each clip's prompt out of sight (a prefix, the row's line, four ticks). The
make from canvas (3A, 3B) shows it instead of adding fields: a row unfolds to `SentText`, the
whole text as one `TextArea`, put together from the parts while nobody has changed it. A change
makes it the person's (*yours*, an info border) and the parts stop rewriting it, because a text
that a tick could silently overwrite is not one a person will trust to edit; *back to the parts*
is the way out, not an undo. The character's words default to *none*, so a dialog nobody
touches sends what it sent before. A field for the negative prompt is drawn only when the
pipeline's graph has one: a field that does nothing is worse than none.

## 2026-11-10 · Deselect, an arrow in the words, a red yes only when it destroys

The review of 2026-11-10 found one action under five words (*clear selection*, *clear*, *none*,
*drop the selection*, *deselect*); *deselect* was already the keymaps' and the edit HUD's, and
Czech said *zrušit výběr* for all of them, so it is the one word (the board chat's *none* is a
filter of its own and stays). A label that goes elsewhere writes its `→` in the sentence, so a
translation can place it and the arrow is one size everywhere. `ConfirmDialog`'s yes was always
red; a reset of keys or prompts is not a loss worth the alarm, so red is the caller's `danger`,
set where something is destroyed (an animation off the sheet, a catalog cell's saved files).
The shared `WaitBand` is `.wait-band`, its margin the place's.

## 2026-11-08 · A recipe's steps are the stepper, and a run that waits is one band

The recipes place (recipes canvas, V2) draws a plan's steps with the shared `Stepper`, the
same strip the project's halves use, rather than a lane of its own: a step's label, a tick when
it answered, `!` where the run waits. A run waiting for the person is one component, `WaitBand`
(`shared/run_ask.tsx`, the `.replace-ask` look), under the place's steps and at the head of
assets alike; the planner band reuses the board chat's classes (`.bd-chat-*`) and its words
for a refused or stopped call (`agent_words.py`), so the two conversations read the same.

## 2026-11-07 · The board's chat rises from the foot, not the side
The chat's right drawer sat where the activity rail slides in: one covered the other. The chat
is a sheet now, 420 × 720 at the left of the canvas' foot, so the rail, the minimap and the
hand-off stay clear of it, and the dock rises above it while it shows. Unlike the page's sheet
it survives a press on the canvas (`pressAway={false}`), since selecting things there is how
the model is pointed at them. Pinned, it is a band under the canvas, the list whole beside
it. The dock's *fit* became an icon like its zoom buttons.

## 2026-11-07 · Every drawer slides, and the board's chat is pinnable
The slide was the scrim's: a drawer without one (the catalog's, the board's chat) appeared and
vanished at once, which read as the chat not being a Drawer at all. Now every drawer slides in
from the right and away when it closes, scrim or not; `still` keeps the catalog's drawer in
place when it follows the next tile. The chat left the dock (a panel that stays is not an
add) for a button in the board's head and alt+2, and took the activity rail's pin: pinned, it
is a `docked` Drawer, remembered (a band under the canvas since the entry above). `PinButton` is the shared part.

## 2026-11-06 · Chip tones are one rule, and the chat drawer keeps one filled button
A design system check found `.chip.ok` / `.warn` / `.info` written again by levels, the board
and the story, each a little different: some with a border, some without a tint. They are now one
rule beside `.chip.danger`: the accent as text and border on its tint, the same everywhere.
Where a place's chip was a button (what a board thing was made into) it is a `Chip` (`.fchip.ok`)
instead, since a `.chip` is a status, never an action.

The board's chat drawer had two filled buttons on screen while a proposal waited (*apply N
changes* and *send*). While one waits, apply is the drawer's one filled button and send steps
down to tonal; with nothing waiting, send is filled again.

`Dialog`'s `wide` is gone (every caller says `size="medium"`), and `Thumb` gained `draggable` so
the build steps' frame strips draw their stills with it instead of a bare `<img>`.

## 2026-11-04 · A menu closes on the person's scroll, not the page settling
`ContextMenu` closed on any scroll, and the lists' highlighted row was kept in view with
`scrollIntoView`, which scrolls every scrolling box round it: a menu opened low on a scrolled page
moved the page, heard that scroll and closed before it was seen (animate's strip menu, now and
then). A list now scrolls only itself, and a context menu ignores its own list's scroll and any
scroll in its first two frames; a wheel or touch drag outside it closes it at once, and a scroll
of the page after that still does. (2026-11-19: two frames were too few on a busy page; a scroll
now closes it only when it moves what was pressed more than 4 px from under it, however late.)

## 2026-11-03 · One play control, one way to reorder, and the open set moves
The sheet canvas (https://claude.ai/artifact/3PjAwHLG25CyARCxCUSrWx) found the sheet page playing
its pictures four ways: icon buttons in the play view, a text *play* in animate's and compose's
heads, the frame set viewer's own loop. P2 made `Transport` the only one: it sits under the
picture it plays, greys out (`disabled`) rather than vanishing when there is nothing to play, and
takes the counter as children so each place keeps its own words (`frame 3 / 8`). Its loop,
`usePlayer`, moved to `lib/player.ts`, so a shared module plays the same way a stage does. The
picks tray's tile keeps its play over the picture: a tile has no room under it.

O1 made reordering one component, `ReorderList` over `useReorder`, instead of a third hand-wired
drag: the row drags only from its grip, so a click, a field or a menu on the row keeps working,
and alt+arrow does the same for the keyboard (scope `lists`, so the keys are rebindable once). A
drop line, not a moving gap, shows where it lands: rows stay still under the pointer. The board
drags a joined set above the open set, so the open set's row moves too; the atlas marks it
(`own`) instead of every reader assuming it comes first, and an older atlas with no mark is read
as before.

## 2026-11-02 · The page moves to TypeScript, compiled one file at a time
The page was `.js` with JSDoc and no build step, so that nothing but a browser was needed to
change it. At some three hundred modules that stopped paying: nothing inside an `html` template
was checked (a misspelt prop passed), JSDoc props were long and drifted from the code, and every
module opted in to checking by hand. The user overturned the rule: new and touched modules are
`.ts` / `.tsx`, props a `type NameProps` and `function Name(props: NameProps): JSX.Element`,
markup TSX, all strict. It costs node at development time only, not for the install: esbuild
compiles each file alone into `ui/compiled/` (no bundle, so imports keep their `.js` URLs and the
untouched `.js` keep working through the migration), the server compiles on start when a source
changed, and the installer compiles before it packs. Per file rather than a bundle so the module
graph, the import map sprite-workbench's pages lean on and the layer test stay as they are.

## 2026-11-01 · The board's list is the layers strip, in reading order
The board had no way to find a thing but panning. The board sidebar canvas
(https://claude.ai/artifact/1AsAPmgESDQhoEN41u75Yk) drew edit's strip (A), a Figma-dense outline
(B), a tabbed side panel (C) and a floating list (D); A was picked, with B's find field. So the
strip left the build stages for `shared/layers_strip.tsx` and its look `build.css` for `style.css`,
and learned two things a board needs: a row standing under another (`.depth-1`) and a row that
folds (`.layer-fold`, a blank on the rest so names line up). Its rows are in reading order (F2),
not drawing order: on an ideas board what is in front rarely matters, and a list that matches
what the eye reads and the markdown export beats one that looks shuffled; *bring to front* and
*send to back* stay in the menu. No eye (G2): hiding would be a state save, export and make… all
have to know, and *remove* (undone) or *move to board…* already put a thing out of the way.

## 2026-11-01 · One layers strip for edit and compose; a row may carry a lock
Compose's layer list was a column of cards with a checkbox while edit had a strip with eyes,
names typed over and rows that drag. Canvas 5B (https://claude.ai/artifact/1XifN6anxgxS2YauT41kdS)
draws compose in edit's markup, so the strip became one `LayersStrip` (`stages/build/layers_strip.tsx`)
that takes rows, not a stage's model: edit gives it its paint layers and the source as a `fixed`
row, compose its layers and the base as a row that moves like the others. The lock is a new
state of a row, not a separate control: a `.layers-icon.lock` before the eye, dim while open
(so the row still reads as a list of names) and lit in the accent when locked, the eye's
`.on`. A stage without locks draws none, and one with them keeps an empty slot on a row that
cannot lock (the base), so the eyes stay in one column.

## 2026-11-01 · Every row of an action menu has an icon; "rotate" is "change view"
Some menus had icons on a row or two (remove…) and none on the rest, so a row without one read as
less. An item menu (⋯), a selection bar's *more* and a right-click menu now give every row an `md`
icon, the same icon for the same action wherever it is offered (`foundations/icons.md`). Tick menus
and the keyboard menus of tabs and the board, whose right edge holds a key, stay without. The
model-made other side of a picture was *rotate…*, which read as edit's pixel rotate and flip; it is
*change view…*, drawn with a new compass (`IconCompass`), the dialog's own compass of sides. The code
keeps `rotate` (ids, prefs, the tag on its renders).

## 2026-10-31 · The assets search is one text; every control writes terms into it
The assets canvas (U4, https://claude.ai/artifact/Yb8yx3ZZhxehEorkVy9zib) puts the gallery's filter bar and the
library's search into one box of chips. The pipeline `SelectBox`, the *filters* drawer and *saved* all read and
write terms of the search text rather than keeping state of their own, so a link, a saved search and a search
typed by hand are the same thing and the server is the only parser. The review state and the kind stay outside
the box (a `Segmented` and a `ChipGroup`), since one of each is always in force. A minus term is drawn on the
danger tint, the one chip that takes away; a render to review wears a dot rather than a badge, so the tile's
corners stay for the kind and pipeline badges.

## 2026-10-31 · Several values from a list are one SelectBox, `multiple`
The gallery's pipelines were a `Chip` each, which ran off the filter bar once a project had
used a handful. They are now one chip trigger that opens a list to tick, `SelectBox multiple`,
rather than a component of its own: it is the same list, keys and placement, only the pick
toggles and the list stays open. Its chip wrapper is `.dd-chip`: it was `.dd.chip`, and the
prompt rows' short `.chip` tag (see 2026-10-05) drew a raised square round every idle trigger.

## 2026-10-30 · A context menu may open a submenu, one level deep
Edit's transform put seven related items in the frame's menu. Rather than lengthen a menu that is
already long, `ContextMenu` grew a submenu: an item with `items` shows a chevron (`.ctx-more`) where a
key would be and opens its list (`.ctx-sub`) beside the row on hover, → or Enter; ← or Esc closes it.
One level only: a menu inside a submenu is a sign the items want a dialog. The free turn's dashed box
and handle (`.transform-box`) stay edit's own overlay, like the anchors' marks, not a shared part.

## 2026-10-29 · Drawing on the board is a thing, and the dock becomes the pen's bar
Draw does not open a panel or a second toolbar: the dock at the canvas' foot turns into the pen's
bar where it stands (pen, marker, highlighter, eraser; size; a `ColorBox`; done), so nothing on the
page moves. Strokes drawn in one go are one drawing, a board kind of its own (`ink`) kept in its own
box, so it moves, groups, relates and scales like any other thing. The plane's cursor says the tool.
The bar is centred by its margins, not a transform, so its `ColorBox` list is placed from the page.

## 2026-10-29 · A character's animations stand on one floor
(The reel's strips gave way to tiles and a stage on 2026-12-22, below; the sides and the line-up stand.)

The reel puts every animation of a direction side by side on one floor strip at one zoom, each
standing by its lowest opaque pixel, its height and fps under it, a dashed warn line at the set
standing height, so a figure off by a tenth is seen, not read. A missing side shows its opposite
mirrored at half opacity; a type not made is an empty slot. The sides page stands one animation
from every direction where the game's camera sees it: one floor for a side view, a square from
above for top-down, a diamond for isometric. The line-up gives the floor the room and stands the
ruler's heights in a gutter clear of the sprites; its table keeps a reading width of 440px.

## 2026-10-29 · Drawers slide alike
The activity rail, the log dock and the sheets each had their own layer, scrim and leaving timer.
They are one `Drawer` now (`open`, `scrimCloses`, `escape`, `autoFocus`, and `useExit` for what is
not a drawer), so every one slides away however it is closed, keeps Escape while it leaves and
fades under reduced motion. The board page's sheet is centred at min(820px), like the swatch's.

## 2026-10-28 · A press on the board closes its sheet
A bottom sheet is for the one thing it opened on; a press on its page outside it closes it, sliding
away as from Escape, and still reaches the page. Its own menus and pickers are drawn inside it so
pressing them does not close it. A side drawer stays and follows the tile picked. The rules for
Escape, × and a press outside are in [`foundations/interaction.md`](foundations/interaction.md#closing-what-is-open).

## 2026-10-28 · Every setting is described once
The server's settings are listed once, in `settings_registry.py` (name, hint, kind, where kept),
and the page draws their rows from that list with the same `SettingRow` it uses for the rows only
it keeps, so a setting added on the server shows in the dialog and its search without page code,
and looks like the rest.

## 2026-10-27 · A board page is written in a sheet, over a layer of its own marks
A page first opened in a wide drawer over the board's right (`size="wide"`). It now rises as a
sheet from the board's foot (`Drawer side="bottom"`, the lower 68%, at most 760px), its text
centred, and opens on write every time.

The text is a transparent `<textarea>` over a layer drawing the same text with its marks toned down.
The layer changes colour only, never size or weight, so both wrap alike and the browser keeps its
own caret, selection, undo and spelling. The well, not a focus ring, says the text has the focus
(no blue box round the text). The title field is the drawer's head, and the views are icons beside
close (`Drawer actions`, a `Segmented` of icons named by their titles). There is no foot and no
second close, since the page saves as it is typed.

A colour from the picker goes in quietly while it is being picked, then once more as typed when the
text has the focus back, so one undo takes it out.

## 2026-10-27 · The make dialogs take a width of their own
Start from a sentence…, prompts… and character in the catalog… asked their body for 520px inside
the 480px small dialog, so the sentence field ran out of its right edge. They are `.bd-make-dialog` at min(560px, 92vw), next to ctrl+K (620) and the pipeline dialog
(600), the only other dialogs that set a width (since 2026-12-20 they are `rows` of the one set,
and only ctrl+K keeps a width of its own). A sentence's notes land on the board only once the
filled yes is pressed, and that yes counts what lands ("add 3 notes and the palette").

## 2026-10-27 · Every key in one keymap, every number a knob
Keys were written in each place's handler, so a hint, a menu's `kbd` and the palette could each say
something different, and none could be changed. Now a place declares its actions once
(`defineKeys`), answers actions, not keys, and every hint reads the key as bound now.
- **Fixed keys** (Escape, Enter choosing, a list's arrows, a held space or alt, a part's in-place
  keys) are listed so they can be seen, but never rebound.
- **Chords** are written "ctrl+shift+z": meta counts as ctrl, and shift is kept only for a letter
  or digit.
- **A clash** is said on the row ("f is also …"), not prevented.
- **The tool in hand** hears a key first, after undo, Escape and the held keys.

The numbers places behaved by (a zoom step, a nudge, a seek, the board's double-click, new note
sizes) became knobs the same way (`defineKnobs`): declared by the place that reads them, listed in
settings › behaviour, and back to the default when a value falls out of range. For both, only what
differs from a default is stored.

## 2026-10-26 · Settings as a side list with a search
Settings had been four tabs, then more. Its sections are a side list under two heads, *services* and
*workbench*, each with a status dot. One search finds any setting by its name or hint. Every
setting is one `SettingRow` (name and hint at the left, the control at the right, saved ✓, the
server's reason), so a knob, a key and a folder read alike.

## 2026-10-25 · The system codified as it runs
The README had grown into one page that was both the rules and a token table, copied by hand from
sprite-workbench's stylesheet, which stopped being the reference when sprite-workbench became a
library of stages. Ten tokens the app had added (the `-bg` tints, warn, the kinds, `--bg-log`,
`--rail-scrim`, the identity colours) were in no table, and the two reference pages drew stale
copies of the tokens.

The folder is now foundations (colour, typography, layout, icons, interaction, voice), components,
patterns, drift and decisions, with asset-workbench's stylesheet as the source. `tokens.json` is
generated from the stylesheets (`scripts/design-tokens.py`), and `tests/ui/test_design_system.py`
fails when it is stale, when colour.md misses a token or when a font size is used that
typography.md does not list. One `reference.html` loads the live stylesheet, so it cannot drift;
the two hand-copied pages are gone.

Nothing in the page changed. Where the stylesheet breaks the rules the break is counted in
`drift.md`, not fixed: each is a small change of look to make on purpose. The spacing scale is
the 2px grid the stylesheet uses (6 and 10 are as common as 8 and 12), not the 4px one the old
README claimed and the stylesheet never kept.

## 2026-10-24 · A project is a game, and keeps its own catalog
The catalog had been one for the whole workbench (2026-10-14). A project became a game: its footage folders are its
sources, and the library, saved prompts, catalog, levels and item history moved into the game's own
`<game>/.asset-workbench/catalog.sqlite3` (`GameDatabase` picks the open game's file per call). The
home keeps a file for what spans every game, the activity log. Every rail place shows the open game
only, and another game's library or prompts are copied in, not shared.

## 2026-10-24 · One remove question, `RemoveDialog`
A remove had been a `ConfirmDialog` worded by each caller. It is now `RemoveDialog`: "remove <name>?",
what goes with it, what stays, and a red "remove <kind>". `ConfirmDialog` is for every other
question. This refines the 2026-10-05 remove rule below.

## 2026-10-23 · The open-in menu opens, it does not configure
The open-in menus ended with "manage programs in settings…". A menu on every tile is for opening
the picture; which programs it offers is a setting, kept in settings › programs only. It
replaces the menus' old "editors in settings…" row.

## 2026-10-19 · Stop, pause and resume a render, on a line kept by the server

A render could only be asked to "stop after this image", and its line lived in the page: a
reload lost it (a copy in `waiting.json` was offered back), a dropped request left the page
guessing, and a busy project refused with a 409. Picked from a Claude Design canvas
(*Run stop / pause / resume*, option 1A of two):

- **The line is the server's.** `services/render_queue.py` (now `features/make/render_queue.py`) runs a project's renders one at a
  time on a thread of its own and writes them to `render_queue.json`; the page asks and
  watches (`/renders`). That is what makes the controls reliable: they act on the server's
  render, not on a request a page holds open.
- **Stop means stop now.** "Completely stop" was the request, so the main **stop** interrupts
  the image ComfyUI is on (only when it is this render's, never another client's). The old
  soft stop is kept behind the caret as **stop after this image**, with **stop and clear
  waiting renders** when something waits. A split button, not three buttons, so stop now is
  not one pixel from pause (option 1B, an icon trio, was turned down for that).
- **Pause holds after the image.** ComfyUI cannot freeze an image half-sampled; interrupting
  and redoing it on resume would waste the work. So pause lets the image finish and holds,
  the clock stops, and resume goes on with the next seed.
- **A prompt can be paused or stopped alone.** A paused prompt is passed over and the render
  goes on with the others; a stopped one renders nothing more. Amber (`--accent-warn`) is
  paused or held everywhere: the panel's border, the chip, the tiles, the strip.
- **Interrupted is not failed.** An interrupted image is striped grey and counted apart;
  red stays for what went wrong. A stopped run lists what it did not make, with **render the
  other N**, which uses the seeds those images would have had.
- **A restart pauses the line.** A render cut off by the server stopping comes back as
  *interrupted* with what it made; the line opens paused and says what is left, so the GPU
  does not start by itself. Resume puts the interrupted render first, as exactly the images
  it had left.

## 2026-10-15 · A character's portrait is a picture, with its star
The portrait field showed the library entry's id, the picker listed 40px thumbnails, and nothing said
whether a picture was starred. Redrawn on real screenshots (boards 9 to 13) and built.

**The tile.** A 240px tile beside the form, so the form never shifts, with a "starred" badge (the brand
orange, the colour that already means a star) or "not starred", and a corner button for full size. A
broken link and an empty one have their own tile. The list's round mark becomes the portrait, with a
small star.

**The picker.** Large pictures instead of lines, starred first under their own heading, a "starred only"
filter, and a choice that is made before it is committed: a click selects, "use as portrait" links. The
viewer opens from the corner button or Space; it is the gallery's own viewer with a use button and the
star toggle, and Escape closes only the viewer. Frame sets show their first frame and have no star.

## 2026-10-14 · The project tabs span the window, above the rail
The tabs sat in the column beside the places rail and vanished outside Projects. They now run the full
width under the title bar, in every place, with the rail and the page below them, the way an editor's file
tabs sit over its side bar (ComfyUI's workflow tabs were the reference). Outside Projects no tab is lit;
choosing one goes back to that project's steps. The title bar is unchanged.
*Overturned 2026-12-20: a window per game and no game tabs; the game's name and menu sit in the
title bar's middle ([ADR 0009](../adr/0009-a-window-per-game.md)).*

## 2026-10-14 · The catalog redesigned: one row, one grid

The first catalog had visual bugs, so it was redrawn on real
screenshots in Claude Design and rebuilt.

**One row height, one control height.** Every matrix row is 68px and every cell 48px, with its direction
squares always drawn, so a boss with one direction lines up with a player with eight. Every form control is
36px with its label above, on two or three columns. The shipped page mixed heights and put some labels beside
their boxes.

**Calmer colour.** A status is a mark and a word, and a cell is neutral with a coloured edge. A tint was drawn
for missing must-haves but dropped: every required slot defaults to must, so it painted the whole matrix red
again.

**Compass order.** Directions are listed clockwise from up everywhere (the gap list, the hand-off, the cell),
not alphabetically, and the drawer lays them out as a compass.

**Grouped gaps, rings, round marks.** The gap list is grouped by who it is for, with a ring and a fold; a
character, area or asset has a round mark (initials on one of six colours, until a portrait is linked).

The sample world in placeholders, examples and tests is the Fox Girl one (Fox Girl, Fox Girl - Ember, Moss Imp,
Old Tinker, Stag King; Whispering Woods; Lantern), matching the character in the tools' examples.

## 2026-10-05 · Consistency pass

An audit of every stage in both themes, against the CSS. What was inconsistent,
what was done, and what was left alone on purpose.

**Fixed**

| what                              | was                                                                                  | now                                                                                                                            | why                                                                                                                                                                              |
| --------------------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Focus ring on the custom controls | a soft glow (`box-shadow`)                                                           | the app's solid 2px `--accent-info` outline, 1px offset                                                                        | Plain inputs, switches and rail items already use that ring. Two focus languages on one page reads as a bug. Error focus uses `--accent-danger` in the same shape.               |
| Field caption size                | 11px in a `.fields` row, 12px above a stacked `.field`                               | 12px both                                                                                                                      | The prompts stage showed both in one form.                                                                                                                                       |
| Type sizes                        | 10, 10.5, 11, 11.5, 12, 12.5, 12.75, 13, 13.5, 14, 15, 16, 17                        | 10.5, 11, 12, 12.5, 13, 14, 16 (see [Typography](foundations/typography.md))                                                   | Half-pixel sizes were drift, not decisions.                                                                                                                                      |
| Pill radius                       | `20px` on `.keep` and `.pcount`, `999px` elsewhere                                   | `999px` for every pill                                                                                                         | Same shape, one value.                                                                                                                                                           |
| Gallery tile caption              | an unkept tile read "keep" in green                                                  | tertiary grey until kept, then green "✓ kept"                                                                                  | Green means done everywhere else (the stepper tick, the prompts' kept pill). A green word on an unkept tile read as already kept, under a header saying "0 kept".                |
| Gallery tile selection            | a corner checkbox, plus a blue border, a 1px shadow and a keyboard ring that stacked | no checkbox: a click selects; one inset blue edge and a 16% wash; the keyboard cursor is a faint grey ring, blue once selected | The click already selected, so the checkbox only repeated it, and three blue outlines on one tile read as noise. The library panel keeps its checkbox because its click focuses. |
| Settings: target model            | a free-text box asking for "qwen / h3"                                               | the same `Select` the prompts stage uses, from one shared `TARGET_MODELS` list                                                 | The only setting with a fixed set of values was the only one typed by hand.                                                                                                      |
| Settings: label case              | "Workflow folder", "Library folder"                                                  | "workflow folder", "library folder"                                                                                            | The rest of the UI is lowercase prose. Names that are proper nouns or acronyms keep their case: "ComfyUI host", "LLM provider".                                                  |

**Not done** (then; done 2026-10-25)

- The two `reference-*.html` pages did not draw the asset-workbench-only controls.
  They were replaced by one `reference.html` that loads the live stylesheet.

**Left alone, deliberately**

- **Hard-coded colours that are constants, not theme values:** the ComfyUI blue on
  `.btn.comfy` (their brand, so the button reads as theirs), the white on the
  danger snackbar and the switch thumb, the fixed light text on the gallery's
  kind badge (it sits on an arbitrary image), and the logo gradient.
- **Short generic class names** (`.keep`, `.chip`, `.cap`) stay; new component
  classes take a prefix instead; see [Class names](components.md#class-names).
- **Gallery "keep" versus the prompts "✓ keep" pill.** They are different things
  (an action on a tile, a toggle on a row) and keep their own shapes. Only the
  colour meaning was wrong, and that is fixed.

## 2026-10-05 · Custom select, combo box and number input

Designed in Claude Design first (a specimen of every state in both themes, and a
working playground), then built into `components.js`. The decision to build them
rather than keep the native elements:

- The native `<select>` list can't be themed the same on every OS (it stays light
  in dark mode), can't show a description beside an option, and the native number
  spinner is a few pixels tall.
- There is no native control for "pick a suggestion or type your own"
  (`<datalist>` differs in every browser). The model name, the render size and the
  sampler list are exactly that.

Behaviour decisions:

- **Same props and the same event shape** as the elements they replace
  (`onChange` / `onInput` get `e.currentTarget.value`), so a stage reads the value
  exactly as before and sprite-workbench could adopt them without touching callers.
- **A combo's text is its value.** There is no separate "committed" state, so a
  name that is not on the list is accepted as typed and tagged `custom`. That
  matches how the old text box behaved.
- **Number clamping happens on blur, not while typing**, so a half-typed `1` on the
  way to `150` is not rewritten under the cursor. Out-of-range text shows its limit
  meanwhile, in an absolutely positioned line so the row does not jump.
- **− and + are dimmed at a limit, not hidden**, so the box does not change width.
- **A seed is typed, not stepped** (`stepper={false}`): stepping a 10-digit number
  by one is never what anyone wants.
- **Typing in a select jumps to a match**, like the native one.
- **One highlighted row.** The pointer moves the same highlight the keyboard uses
  (`.dd-hi`), and the list has no `:hover` rule. The first version used the class
  `.hi` for the keyboard row, which collided with the activity rail's `.hi`: it
  inherited the rail's grid layout and hover colour, so a hovered row broke and two
  rows lit up. The fix was the rename plus the single-highlight rule.
- **The list is as wide as its widest option** (up to 420px) rather than the
  box, so "increment — seed + 1 per image" is not truncated in a narrow column.

Not built: hold-to-repeat on the steppers, a mobile bottom-sheet list, and model
suggestions per provider (the provider registry only carries one default model; since built:
settings › models lists each provider's models).

## 2026-10-05 · Live progress for the two long steps

Designed in Claude Design first (the prompts stage writing and failing, the
generate stage rendering with a failure, and the compact strip), then built.

The problem: one thin bar fixed to the bottom of the window, fed by `done / total`.
Writing prompts was a single blocking call (always an indeterminate bar), and
rendering moved one notch per finished image, so on a slow model it sat still.

- **Show the work, not a number.** Writing prompts streams the reply, so each
  prompt appears the moment it is complete, under a phase line (connecting,
  waiting for the model, writing, parsing) and a timer. Rendering shows every
  image as a tile from queued, through the running node and sampler step
  (`step 14 / 30`), to the thumbnail, one row per prompt.
- **Colour carries one meaning per job state.** Brand orange is the thing running,
  `--accent-ok` is done, `--accent-danger` is failed, `--accent-info` is the
  current phase, grey is waiting. The same mapping is used in the segment bars, the
  tiles, the prompt chips and the strip.
- **A failure keeps what finished.** One failed image no longer discards the rest;
  it shows its error on its own tile and the others stay. The one exception is a
  failure before anything has succeeded, which stops the run with that error: it is
  nearly always the setup (ComfyUI down, a workflow it rejects) and would repeat on
  every tile.
- **A stopped or cut-off prompt run keeps the prompts that arrived** and says so in
  a banner with "start over" and "keep these N".
- **The stage that started a job shows it in full; elsewhere the title bar's jobs pill
  does** (canvas https://claude.ai/artifact/HgppAxDjc6D1BtUgLLUATV, 1C). It is an item of the bar's row, so it never covers a
  page, the log or the activity button; the strip along the bottom that did is gone. A
  job that ended with a problem keeps the pill red until it is dismissed or its stage is
  opened, so a failure cannot vanish while you are looking at another page.
- **Messages are toasts under the title bar** (same canvas, 7): news leaves by itself,
  an error stays until closed, the same message counts up, and at most three show.
- **Remove is in one place** (same canvas, 4A): the last red line of a thing's ⋯ menu,
  the last red button of a selection bar, red text at the start of a drawer's foot.
  Always "remove…", always asked (since 2026-10-24 with `RemoveDialog`). Opening in a program only opens.
- **Dialogs have three sizes** (same canvas, 5A): small 480 × auto, medium 880 and large
  1120, both one height on every tab, so clicking through tabs moves nothing. (Since 2026-12-20
  the one set's four sizes, below.)
- **The log is an inset terminal** (same canvas, 2B): its own darker `--bg-log` surface in
  a bordered, rounded, shadowed panel, so it is clear where it begins.
- **Stop means stop after the current item**, not abort mid-generation, and
  everything already produced is kept.
- **Motion respects `prefers-reduced-motion`:** spinner, pulse, caret, shimmer and
  the striped step bar all stop.
- **No ETA on the jobs pill**, only on the render panel, where it is an average of the
  images finished so far and says "about".

Not built from the mockup: "write the remaining N" after a cut-off run (it needs a
continuation prompt), and Retry on a failed tile (it needs a single-image render
endpoint). Failures are listed as text. (Since built: a run's result renders its failed or
unfinished images again, from its head.)

## 2026-10-05 · Connection-test errors

The settings dialog's connection test reports a headline and a hint per failure
kind (host unreachable, timeout, rejected key, unknown model, rate limit, other
server error), instead of the SDK's raw text. The headline says what was tried and
what happened; the hint, on a dimmer second line, says what to check. A missing key
is caught before any network call, and the test gives up after 20 seconds with no
retries.

## The story place grows the system by named parts

The story canvas of 2026-10-29 was the first drawn under the rule that a board names the parts the
system lacks (AGENTS.md › Design). The picks (1D + 1E, 2D with 2B) brought in an owed chip and strip
(warn-toned, a tick at zero, shared by rows, cards and nodes), step pips (StagePips' shape with a
half state), a quest node, a map lane and its data edge (info-coloured, read from the flags, beside
the board's hand edge), and a node popover. No token was added: owed is warn, a data edge is info, a
flag nobody gives is danger, a lane's rule is border-strong.

Row 3 (3E with 3F beside it, built 2026-10-30) added the script rows (a column of lines drawn by
their kind, a row turning into its text on a click: the one place the page edits structured text
row by row rather than in fields or a textarea), the dialog block node with its jump and missing
stubs (a block is a run of lines, so a straight dialog is one node), the choice / next / jump edge
tones with a condition under the label, and the plane hook the map and the flow share. The choice
marker is ‣, since ▸ is a fold's glyph. Still no token: a choice edge is info, a fall-through is
text-tertiary, a missing stub is danger, the start's rule is brand.

## Generate and compose ideas (2026-10-30)

The picks G2, G3 and C2 brought two parts. The sheet's sets wear a tint each (`pack-set-tint`,
`pack-region`), taken from the identity colours rather than new tokens; by place on the sheet
they go `--id-0`, `--id-3`, `--id-2`, `--id-4`, `--id-5`, `--id-1`, since `--id-0` and `--id-1`
are both warm and two sets side by side must read apart. A prompt matrix past 64 prompts is
asked for with a tick inside the composer (*yes, all N*), not a `ConfirmDialog`: that dialog's
red yes is for what cannot be undone, and added prompts can be removed. Edit with a pipeline on
renders is the frame set's edit sheet again (`fedit-`), its instruction a plain text area, as the
catalog lists for any text longer than a line.

C5, C6 and C7 brought three more. A layer's *add* is the browser's `plus-lighter`, not
`screen`: it is the blend a save can match pixel for pixel, and it is what "adds its light"
means. The shadow is plain black at 50 % before its own opacity, no token: it is the picture's
ink, not the page's, and must read the same in every theme. A flip has no timing of its own; the
board's *unless changed here* would let it drift from its source, which is what a flip is for
not doing. The clip lane's steps wear the job states' colours (`--accent-info` running,
`--accent-ok` done, `--accent-warn` stopped), as the jobs pill does, so a stop reads as
"needs you", not as a failure.

Edit's panel stopped being an accordion (2026-10-31, canvas 9B/9C). The 2026-10-15 rule, one
fold open at a time so the panel never scrolls, cost a click every time two parts were wanted
together (background and size, selection and anchors); the user overturned it. The panel is
`PanelTabs`: docks of tabs, each dock one tab, the layout the person's and remembered globally, so
the panel may hold more than fits and each dock's body scrolls on its own. A tab's dot uses the
job colours' meaning: `--accent-info` for something held (a selection), `--accent-warn` for
something owed (a frame with no anchors). A drag is never the only way: the tab's menu moves it,
from the keyboard too. The scope row is one `Segmented` with the same words wherever a tab acts on
frames, and drives the state that was already there (the batch, the anchors' *apply to*) rather
than a new one. Method tiles are a `Segmented` option style, not a component: a picture over a
name is still one choice of a few.

The render step went to one column (2026-10-31, canvas D3 A2), and the fold-to-a-line that edit's
panel dropped came back as a shared `FoldSection`, not the panel's old local `Section`. Its
summary turns `--accent-info` when the fold is away from its default, the colour that already
means "something is held here" on a `PanelTabs` dot, so a folded palette or sweep that changes the
render is seen without opening it; a default line stays secondary. It is not an accordion:
any number may be open, which edit's panel taught. Open is remembered as well as pinned (a global
pref, `generate.folds`), so the pin's meaning is only that the head will not fold it, guarding a
section someone always wants against a stray click. The render bar's blocker became a warn pill
(`--accent-warn` on `--accent-warn-bg`, the slot it points at drawn the same amber) and, when what
blocks is on the page, a button with ↑ that moves the focus there: a blocker that names a thing
should also lead to it.

## The review stage (assets canvas, 2026-10-31)

Review (U2) is a part of its own, `ReviewStage`, not the lightbox with keep added: the lightbox
shows one item and its tabs, while review is about the queue, so its strip at the foot is the
part that matters (what is kept, dropped, skipped, still to do). It fills the window as compare
does (`.review-shell` copies `.cmp-shell`) and colours the strip with the state tokens already
there (`--accent-ok` kept, dimmed dropped), so it adds no token. Its keys are their own scope,
`review` (→ skips and ← goes back there, where they move the grid's cursor); keep, drop and star
are the grid's keys (`k`, `d`, `s`). Drop was `x` at first, the grid's select: changed 2026-11-16.

## What a place shows (assets canvas, 2026-10-31)

*show…* is a `MenuButton` whose items tick (`check`), not a popover of `Check`s: it opens, keys
and closes like every other menu, and a tick row only differs in leaving the list open, so a few
parts change in one go. Its box is drawn in the menu (`.dd-tick`) because a native checkbox inside a
`menuitemcheckbox` would be a second control for assistive technology. The settings' grid is a
real table of `Check`s instead, since there each cell is a field kept as it changes, and a new
row kind (`check grid`) in the registry rather than a page row, so the server describes and
checks it like any other setting.

## The prompts step as a table (prompts canvas, 2026-10-31)

The write button is a `SplitButton`, not a `Segmented` of modes beside a button: the button
always says what pressing it does (*add 8*, *refill 2 culled*, *replace all 8*), so the mode is
read once, where it is used, and the rare *replace all* sits a click away instead of beside the
common one. The menu only switches the way; it never writes, since *replace all* throws work
away. The table's selection bar is the assets' kind, a `SelectionBar` docked in the `KeyHints`
and ending in *remove N…* that asks first, rather than the board's bar drawn under the list's
head; and the table's head is `.game-table`'s, so the step adds no new head style. The batch is
saved as it is edited (`POST /prompts/edit` writes the tab's prompts.json), which retires
*apply edits* and *save prompts*: one honest *saved as you edit* instead of two buttons whose
difference the person had to know. *+ my own* reads what is typed instead of asking: braces are
a matrix, a pasted list splits, anything else is one prompt; the *one / several* switch and the
paste dialog's separator choice went.

## A tick box is drawn, not the OS's

`Check` and the notes' todos were native checkboxes tinted with `accent-color`, so the OS drew
them: a light box on every dark theme, beside the menus' drawn `.dd-tick`. Every
`input[type="checkbox"]` outside a `Switch` is now `appearance: none` and drawn as that box:
14px, 3px corners, `--bg-input` under a `--border-strong` edge, filled `--accent-info` with a
`--bg-app` tick once on. It stays the native input (found, focused, ticked and labelled like
one), so no markup changed. The edit frames tab's box was brand orange and is info now: a
check is a choice, and brand marks where you are.

Over a picture (a frame set card's `.sel-box`, a film tile's `.tile-check`) it is the same box with
one change: off, it sits on `--on-media-bg` under an `--on-media-text` ring, the same in every theme,
since the theme's input ground can match the picture and vanish (a white render in light). On, it is
the field's. The box is 14px inside a 20px button, so the card's target stays the size it was.

## A run on the strip is the clip player's range

The sheet grid + section loops canvas (https://claude.ai/artifact/4pNxDTSCjZM4gXMEUR5n9z) first drew a run as a bracket over the sheet
strip with its own small steppers, and a looping part as a start / loop / end band. Neither was
anything the page had, and the user sent them back. The page already marks a stretch of frames in
one place, the clip player's range, so a run borrows it: an outline round the tiles badged with
the tile's own `.times` (`3 – 6 ×3`), the clip player's two drag ends (`.clip-end`, now one rule
with `.strip-run-end`), and a row under the strip laid out as `.clip-range` (one rule with
`.strip-run-row`), holding shared controls only (`Segmented`, `btn tonal small`, `btn text small`).
A run is made from the strip's `ContextMenu`, the way edit's layers are acted on. The rule:
before drawing a new part, look for the nearest thing the page already does and wear its parts.

A loop until the game says is saved as three real animations (`<name>_start`, `_loop`, `_end`,
each with `part_of`), not one animation the engine writers split, so Godot, Aseprite and Unity
read them as they read any other and sprite-packer knows nothing new; the page lists them as one.

## What plays, a picture on the sheet, cells moved (2026-11-03)

The sheet canvas (https://claude.ai/artifact/3PjAwHLG25CyARCxCUSrWx) drew *what plays* five
ways (S3 to S7); S7 was picked and the others were not built. It is one panel under the player
and `Transport`, a `Segmented` between a timeline (segments as wide as they last, so a slow frame
reads slow) and the pictures grouped by pass, drawn from the plan the server answers rather than
worked out again on the page. Its runs wear the strip's colours (`--accent-info`, the chosen one
outlined) and its playhead the warning hue, so it does not read as a second selection. A click on
a run chooses it only on *runs*, as on the strip; on *frames* it moves the playhead.

A single picture on the sheet (M3) is copied into the project, under
`<output>/pack/<set>-pictures/<name>.png` beside compose's `<set>-images`, instead of named where
it was: a render, a library entry or a dropped file may be gone by the next save, and a sheet
packed again must find the same picture. The copy is a PNG; the same bytes kept twice are one
file. It is a member of the sheet's sets (`picture:<name>`), so its span, its animation and its
place on the list are a frame set's, and no new list or row kind was needed. The canvas drew a
drag picture for a file over the list; the OS draws a file drag, so it was left out.

Cells moved on the preview (F2a) mean *put it before this one*, which holds in a strip, a grid or
a packed sheet alike. The order is kept in the pack settings and the atlas's `sets` spans by file
name; the files are never renamed, since other tools and the game folder know them by name. A
cell moves only within its own set, so a set stays one span, and every saved animation's frames
follow their files by name when a sheet is packed again in another order.

## Features turned off are not there (2026-11-03)

A place can be turned off (settings › features: the catalog, the levels and the story; the
others are locked on). Off, it is not hidden behind a guard: it does not exist for the page. The
router's tables are built from the places turned on, so a link to it is an unknown address and
falls back as any other does, with no redirect and no toast; its keys and behaviour rows go too.
A guard that redirects would have to know every way in (a link, Back, the palette, an open-in
button, resuming); a list that never held the place needs no such knowledge.

The flags are applied where a registry is read, never asked by a component: an entry is tagged
`feature: "<id>"` in data (nav.json, a palette command, a keymap scope, a server `Setting`) and
the registry's accessor answers the list filtered (`lib/flags.ts`, `FeatureState.filter`). An
edit tool or a pipeline kind becomes switchable the same way, a tag and a `Feature` row, with no
component changed. A run whose first place is off hands its heading to the next place of the run
shown; the foot takes none. A change of the switches reloads the page, as a change of language
does, since the page reads what is on once, before it reads the address. The library is
`workbench-flags` so it does not clash with the backend's `features/<area>/` folders; the page's
word is "features".

## A locked switch is drawn, not left out (2026-11-03)

Settings › features lists every place of the rail, in its order, the fixed ones too (canvas
"Features on and off", F1, over F2's three switches and a line): the section then also says
which places cannot be turned off and why, and the list reads as the rail does. A fixed place's
switch is drawn on and locked (`Switch locked`: disabled, its track at .45, a lock and *always
on*) rather than missing, so every row has the same parts. Every row also says the version it
came in (`.set-added`, quiet mono), even while all say 1.0.0, so a later feature's row needs no
new part. *experimental* reuses the warn badge, not a new one.

## Experimental is warn, in one mark (2026-11-04)

An experimental place says so wherever it is met (experimental tag canvas, 1A + 2C + 3A on 4A):
the rail's corner, its page head, its palette row, its settings row (and, on the board, the
dock's chat button and the chat's *web* chip, with the rail's flask), all one part,
`ExperimentalMark`, in three sizes. It stays in warn rather than a neutral tone (4B): settings
already said it with `badge warn`, so nothing shipped changes, and "experimental" means held
back, near warn's paused and held, not a fault. The rail's flask is a warn circle, never blue
and never a number, so it is not read as the compose count; a place with both keeps the count
in the corner. The head's badge is a button that explains itself rather than a strip on every
visit. The mark is read off the item (`experimental`, `added_in`, joined on by `navItems()`),
so no component asks a flag.

## A change from elsewhere is info, ringed, one step (2026-11-04)

Board sync canvas (https://claude.ai/artifact/3Pv6EEjVKsXXTS4uk6U8D5), picked 1B + 2B + 3A + 4A.
A change another window, a script or an agent made to the board shown lands in place with the
shared Toaster's **info** toast (*3 things changed elsewhere* · undo), not done: green says the
person did it, and they did not. The things it touched wear the hover's `--accent-info` ring for
two seconds (`.bd-item.changed`), so the eye finds them without a new colour. A burst (changes
within two seconds, nothing done here between) is one keyed toast whose count rises and one undo
step, so an agent filling the board is taken off at once. While the server does not answer the
head says *offline · kept, retrying* in warn (held, not failed) and, after three seconds, one
keyed warn toast offers *retry now*; a refused change is the error toast with *reload the
board*. A board removed in another window gives way to the active one with a warn toast that
brings it back.

## Usage split by place, three hues and grey (2026-11-07)

The dock's usage splits tokens by provider or use on the activity's `KindBar`, whose colours are
event kinds (`.ak-rendered`, …). Providers and uses are not kinds, and their names are open, so
the bar takes them by place (`indexed`): `--id-0`, `--id-4`, `--id-2`, then `--border-strong` for
the rest as *other*. The three were checked for colour-blind separation on dusk; `--id-3` read too
grey there, and a fourth hue failed the check, so a fourth group folds into *other* rather than
taking one. No token was added; the order is the bar's, not the sheet's (`--id-0`, `--id-3`, …).
The dock's tabs are the shared `Tabs`, small (`.dock-tabs`), not `TabStrip`: they are views of the
dock, not things a person opens and closes.

## Runs are tabs, their state said once (2026-11-10)

The recipes place showed a run through a select in its head (*run 2 · running*), a hint beside
it (*running*) and the step's note (*running*): three words for one state, and a run of
another recipe was not to be seen at all. Recipe runs are tabs now, as generate's runs are
(`TabStrip`): the tab says the run's state (a ring, *2/5*, *waits for you* in warn, those
first), the step says its own, the head says neither. *All runs* is a fixed first tab listing
every run as `ListRow`s, so no run hides behind its recipe (recipes canvas 2026-11-10, 4A3 over
4A2's menu: a page has room for what a run made and why it failed).

## One view row under every player (2026-11-13)

The lightbox's player had a row of view tools (zoom, onion skin, pixel grid, behind), the
catalog's reels a bar with speed, and the sheet's and the scene's editors only `Transport`. They
are one `ViewBar` now: `Transport`, speed ½× 1× 2×, zoom, onion skin, pixel grid, behind, and the
caller's parts last (the lightbox's *there and back*, compose's *move | turn*). A row, not a
*view…* menu, so each tool is one click and its state shows (canvas MLVWGWDS26dGAm4NevsYAT, V1
over V2's menu; the row wraps where it must). Speed only plays faster or slower here; it never
changes the timing a file keeps. Over an `<img>` the pixel grid is a CSS layer from 3×, since
the editors' zooms stop at 4×; the canvas players keep drawing theirs from 6×.

## Recolour is groups in a tab, shown before it is done (2026-11-14)

Recolouring a set is a tab of edit's panel, not a tool and not a dialog: the set's colours as
rows (a *colour group row*: the shades as a strip, the name, what it becomes, its share), the
picked group's knobs under them, and the canvas showing the look while nothing is changed yet
(canvas SxSWPBxrcXxXhZDgDjfxLG, F1 over a wizard). What is only a preview says so twice: an
info dot on the tab and a brand-ringed chip in the HUD, which is also its switch. A look is a
*look chip* in the tab (its moved colours as dots before its name) and a *look tile* in the
dialog (the frame in its colours), since there the choice is between whole pictures. The
preview dims what is outside a hovered group rather than outlining the group: an outline on
pixel art hides the pixels it is about.

## One list of what a picture can become (2026-11-15)

Assets' tile menu, its selection bar, the catalog's make menu, the board's menus and the set
bar each kept their own list, so one action had three names and a board picture had none of
them. The make from canvas (1A to 1C, 1F) makes it one list, `MAKE_LIST`, drawn by every
surface in one order with one set of words; a place adds context (the character, why nothing
runs here), never rows. An entry that cannot run is shown disabled with the reason rather than
hidden: the same picture must not offer four things in one place and five in the next. On the
board the list is also under *make ▾* on the picture's bar, each entry saying what it makes,
because a right-click is not found by looking; the menu keeps the plain rows.

## A render's dialog does not hold the window (2026-11-15)

The four make dialogs were modal for as long as their renders ran, and where one had got to
lived in the page's memory. The make from canvas (4A) keeps the dialog's state as a session
with the project and lets the dialog close at once: the jobs bar's strip and a toast open it
again where it was. The alternative, a docked panel per dialog, would have been a fifth kind
of surface; a dialog that can be left and come back to is still a dialog.

## A result tile shows what it holds; its tick picks it (2026-11-15)

A maker's results were still thumbnails captioned *image 1*, and a click picked one: a clip
could not be played, enlarged or compared before choosing it. The todo canvas (3A) makes the
tile do what an assets tile does: the tick in its corner picks (one per column), a click
enlarges, *compare N…* sits in the column's head, and a clip plays in place while pointed
at. Hover play is one part (`useClipHover`) for every tile that holds a clip, assets' own
included; the `<video>` is made on hover and dropped on leave, so a grid of clips loads
nothing, and reduced motion gets a play mark. Rejected: a player under each column (a
second place to look), and picking from the viewer (the pick would hide behind it).

## A character's story is the story's own rows (2026-11-15)

The first take of a character's story view (6A) drew its own summary cards. The pick (6B)
shows the quest's steps table and the script's rows as the story place draws them
(`shared/story_rows.tsx`), with the steps the character is not in dimmed and only its own
lines listed: every row is the real thing, one click from its place, and nothing has to be
learned twice. Counts ride on top as chips; what a line owes rides on the line.

## One colour panel, in a tab and in a dialog (2026-11-15)

*recolour…* on a single picture (make from canvas, 5A) is a dialog, because there is no canvas
to show the look on where a picture is only listed: the picture takes the dialog's width and
the colour work sits beside it in a column as wide as edit's panel, so the rows, the knobs and
the look chips are the same part at the same size in both places (`ColourPanel`), not a
second drawing of them. The dialog has no pipette button: the picture is right there, so a
click on it picks the group. In edit the same panel is long, so the colours tab is a *solo*
tab: it takes the whole column rather than half of it (5B), and the way back is a text button
on the strip that says what it brings back (*back to two docks*), not an icon.

## A drop on a place dims the place (2026-11-15)

Files dropped on the assets place are imported, and the place had to say so while they are
dragged. A dashed outline around the place (what `.source-drop.over` does to a row) is lost
at the window's edge and says nothing of what a drop does; a box of its own at the top of
the place moves everything under it as the drag enters. So the place is dimmed (`--bg-app`
at 80%, the tiles still seen under it) and the picker's from-disk box, the one drop box the
page already has, stands in the middle of what is in view with one sentence and one line of
facts (`DropVeil`). It never covers the rail or the title bar: the drop is the place's. A
file that is listed before it is taken is a `FileRow`, the picker's tile being too large for
a list read by name. Chips in a setting's row (`import takes`) are the filter chips, any
number on; the last one on does not switch off, and says why in its title, since a setting
with nothing on would refuse every file.

## A remove says who still uses the thing, and lets it go (2026-11-15)

`RemoveDialog` has a second table, `used`: what stays and is left without the thing (the catalog
entries linking to a frame set, where an asset is shown, the story steps a character is in),
under a line in `--accent-warn`. It warns and does not refuse: a set, an asset, a character can
always be removed, since only the person knows whether the link still matters. The counts are
the server's, never worked out in the page, so two places that remove the same thing (an area,
from the catalog and from levels) show one table. While they are asked the yes waits, Enter too.

## A dialog follows the window, up to a ceiling (2026-11-15)

The three sizes (2026-10-23, 5A) were fixed boxes: medium and large 640px tall whatever the
window, so on a large screen a picker showed two rows of pictures in the middle of an empty
window. They keep their names and the rule that a dialog has one height on every tab and step;
that height now follows the window, 86% of it, up to 820px (medium) and 1000px (large). The
width follows only where it helps: a form or a table reads worse on a longer line, so 880 and
1120 stay, and a dialog whose body is a grid of pictures or clips says so with `wide` and goes
up to min(1600px, 94vw). One prop rather than a fourth size, since it is the same dialog with
more columns. The one-off sizes went with it: the exports are large, add to the catalog lost
its own height, a past batch is medium. What still sets a width is listed in
[patterns](patterns.md#a-dialog) and held by a test, which fails on a new one. The board's
character dialog stays 720 wide and as tall as its tiles (H1b, 2026-11-14): tall and mostly
empty is what that pick left behind. *Since 2026-12-20 the sizes are the one set's four, below;
`wide` stays, on a chooser or a tool.*

## Settings is a dialog again, large (2026-11-15)

On 2026-11-14 settings became a whole-window page with an address. The page solved two real
problems, a card fourteen sections had outgrown and nothing to link to, and brought one of its
own: opening settings took the game away. The tabs, the rail and the place went blank under
it, the title bar dropped the game's name and the log, and a person who opened it to change
one host lost sight of what they were doing; a way back that had to name the place it
returned to was the sign. What made the card too small was its size, not its being a dialog,
and a dialog now follows the window (the entry above). So settings is a large `Dialog`, 1120
wide and up to 1000px tall, the place still in view behind the scrim, and it keeps everything
the page gained: the address `#/settings/<section>` and its one history entry, the palette's
command per section, the links that open a section, opening with no game, Escape from a
field. The section stays one 760px column and the side list is the make dialog's again, each
scrolling on its own. *The same for every game* moved from a title to the header's quiet
line, which is where a dialog says what it is about. The gear is under the scrim while it is
open: a press there closes it, as a press on the scrim anywhere does. *It has since grown to
`Dialog size="page"`, min(1440px, 96vw) by 92vh ([patterns](patterns.md#settings)).*

## History holds what ended, jobs what runs (2026-11-15)

The title bar's rail was *activity* and mixed two times: the past events and, pinned on top, a
card for the job running now, with a dot on its button. Running work was also in the pill, in
generate's tab rings and in each place's own panel, and some of it nowhere. The rail is now
*history* and holds only what has ended (TODO canvas 2026-11-15, 4B). The word was picked knowing
the viewer's tab, the editor's undo list and the catalog cell's drawer say *history* too: each is
the history of one thing, this one the game's. Only the page's word changed; `activity` stays in
the code, the preferences and the events, so nothing kept is renamed.

## Jobs are a rail, and the pill is its button (2026-11-15)

Running work showed in five places (the pill's popover, a dot on *activity*, the rail's live
card, generate's tab rings, each place's own panel) and some of it in none: a recipe run, make
moves' sheet build, an import, and any job of the place on screen. Picked 4B over 4A (the same
groups in the pill's popover): a *jobs* bar, a second rail beside history, since a list that
can hold a dozen rows with buttons wants the height of the window and a pin, not a popover that
closes on a click away. The pill stays as its button and is always there with a game open,
reading *jobs* and the counts, so the bar has one fixed way in. One strip (`JobStrip`) draws
every row, and a job is listed nowhere else: the popover and the live card are gone, not
restyled. Two rails share one edge, so only one is pinned; the other still opens over the page.
The groups are by what the person can do, not by where the work runs: *running*, *here, on this
page* (it ends with the page), *waiting on the line* (take it off), *waits for you* (press the
one button). Work with no job on the server reports through `state/page_work.ts` instead of a
dialog task, since an import has no dialog session to hang one on. `Rail` (`ui/rail.tsx`) is
the new part: the frame both rails are drawn in.

## A clip's seek bar is a plain bar; pointing shows the frame (2026-11-16)

The clip viewer's seek bar was a strip of ten frame thumbnails with the range and playhead on
top. It looked odd for video: ten stills read as a filmstrip to pick from, not a place in time,
and they said little about a clip of a hundred frames. Picked SA over SB (SA plus a *show
frames* switch bringing the strip back for setting a range) on the TODO canvas 2026-11-16: a
plain bar, the part played in `--accent-info`, the range's shading and drag ends as before, and
the frame pointed at shown above the pointer with its number and time, as video players do
(YouTube's hover frame). One seek bar look, not two: the plain bar a library clip had is the
same `ClipSeekBar`, its preview saying only the time. The preview asks for a frame only when
the one pointed at changes, one request at a time, and keeps the picture before while the next
loads, so a sweep along the bar does not queue a hundred requests.

## Saved palettes are offered by every colour box (2026-11-16)

Canvas QekFutkr, LA. A palette kept for every game is offered wherever a colour is picked, so
the `ColorBox` itself reads them (`lib/saved_palettes.ts`) and lists them under the recent
colours, each name over its chips; a place passes nothing for it. Saving and importing are
the places' own (generate's fold menu, the board's make menu); renaming and removing live in
one place, settings › palettes (its icon the pipette, since appearance has the palette).

## Make moves asks in two steps, the picture's canvas first (2026-11-16)

Make moves sent the picture as it was, so a character cropped to its body had no room to reach,
jump or step in its clips. Picked P2 and W1 on the TODO canvas 2026-11-16: the dialog becomes
two steps, using the header's existing step line (`Dialog`'s `step`). The first, *the picture*,
draws the clip's canvas large, at the clip's size scaled to fit, with the picture at its own
size inside it (never scaled against the canvas, its old frame dashed), and beside it the canvas
(*as the picture*, *square*, *16:9*, *own*; width and height never under the picture's; where
the character sits; the fill) over what every move shares. The second, *the moves*, is the
moves form full width, the first step summed up in one line with *← change*. A canvas is set
once per game more than once per move, so it lives with the shared settings and in the game's
moves setup, and every open starts on the picture (W1) so it is seen before a render. Where the
character sits is the existing `AnchorGrid` with all nine cells offered, no new part. The
picture is placed on the server, so the clip's render size follows the canvas and the results
still name the picture.

## A look's tags are struck, not removed (2026-11-16)

Canvas K4dmxgN4, GB (picked over GA's dialog). The tags the writer picked for a look stand in
the look's head, not in a dialog after describing: always there to change later. A tag said no
to stays as a struck chip (`KeptTagChip`, `.tag-chip.struck`: the live chip's size, dashed,
quiet and drawn through, a ✓ to keep it again) instead of going the way `TagChip`'s ✕ sends it,
because a strike is a judgement on what the writer read and is worth seeing, and taking it back
should not mean remembering how it was spelt. A chip added here and struck again is simply gone,
since nothing read it. The changes wait in the head, counted (*2 changes not applied*), and go to
the pictures on *apply to N*, so a look of 60 pictures is re-tagged once, not on every click.

## A setting's help is a ?, and the guide is in the app (2026-11-16)

TODO canvas 2026-11-16 (2), row T: TA + TC picked, TB (a dotted label explaining itself on hover)
not. A ? is found by touch and by the keyboard, and has room for a link; a hover tooltip has
neither. Its popover is the lists' `.dd-list` surface, not a new one, and its "read more" opens
the guide drawer, so the words in the app stay short and the long ones live once, in the site's
docs. The drawer shows the served page in an iframe rather than its HTML fetched and drawn in the
app: the docs keep their stylesheet, anchors, links and the guide's clips, and nothing of theirs
reaches the app's styles or keys; same origin, it is dressed with the app's tokens (the site
uses the same names). It sits over the dialogs (z 26), since settings is a dialog and its ?s
open it. The guide's search and F1 for the place you are in (TC) are not built.

## The viewer offers one way to change a picture, and remembers it (2026-11-16)

The viewer's details tab had every make entry as its own button and the ⋯ menu repeated them:
too many buttons for a picture someone mostly turns, varies or recolours the same way each
time. Now *edit…* is the one filled button (the edit page of one picture), and beside it a
`SplitButton` repeats the entry used last, with every entry under its caret grouped by what it
does to the picture (*change it*, *make from it*, *send to*). The last used is remembered for
the person (a global pref), not per picture: it is a habit, not a property of the picture. The
⋯ menu keeps only what is about the file (open full file, drop, remove).

Turning, flipping and cropping is a strip on the picture itself (`TurnStrip`), previewed in
place, because a turn wants to be seen before it is kept. A replace asks with a plain
`ConfirmDialog`, not the red remove ask: the old picture is kept, dropped, so nothing is lost.

## Ties between characters: one graph, rows that are ListRows (2026-11-17)

The relations tab and a character's relations view (TODO canvas 2026-11-17, R1 + R2) draw one
component, `RelationGraph`, on the story's plane (`shared/plane.ts`, `.story-plane`), so the map
pans, zooms and drags like the story's map and a dialog's flow. A tie's kind is its line, not
its colour: family solid, friend dotted, rival and enemy dashed, mentor and serves with an arrow.
Colour is kept for the picked tie (`--accent-info`), so the lines read the same in every theme
and to a person who does not tell hues apart. Both ways is said on the chip (⇄), not by two
arrows. The canvas named a `RelationRow`; a tie in the character's list is a `ListRow` (the
other end's portrait as `lead`, the label as `kind`, the tie in words as `line`, *open →* and a
⋯ menu as its buttons), so no new part was made. Where a card was dragged on the whole map is
the game's pref (`catalog.relations.places`), not a column: it is a view of the catalog, not
part of it. The picked tie writes each change as it is made, as a character's template does.

## A character's family: a strip of chips, and "the base's" said once (2026-11-17)

A variation (variations canvas 2026-11-17, S1 + S2, C1-C3) is a character of its own, so the
page opens it the way it opens any character: from the list, where it sits indented under its
base, or from the strip of `VariationChip`s under the name, which is where the family is worked
in (one click, portraits). A chip is a `.fchip`, not a new control: a portrait and two lines
(its name, what it owns) make it read as *who*, where a plain chip reads as a filter. What a
variation plays of its base is said one way everywhere, `FollowsMark` (a link icon and *the
base's* in secondary text), and the card or cell around it is dashed and faded: the same marks
in the sheets view, the family grid and the coverage matrix, so a borrowed animation never looks
like work of its own and never counts. The views moved to a line of their own under the name
(patterns.md, A place) for every character, since ten views beside a long name wrapped it a word
a line.

## Picking from a clip is the pick step, with a line on top (2026-11-22)

*Pick frames…* on a clip once opened the pick page inside a dialog, with a naming row and a foot
of its own under the page's own tray: two foot bars, and a pick without the likeness check or
normalise on save. It now makes the set and opens the real pick step (pick from a clip canvas,
P1). What the dialog said is one line under the set bar, `ClipPickBand`, a new part: in the info
colour, since it is news about what was just made, not a question (`.replace-ask`) and not a
service (`ServiceNotice`); its ways back are the clip's player (to change the range) and the
assets (to remove the set). The name is a free one; renaming is the set bar's.

## Before / after is one part, and a result's click looks (2026-11-30)

Canvas Fn4GGNfo, S1 and S2. Edit's background preview had the only split over a picture; the
viewer and edit with a pipeline's results now need the same, so the two pictures, their chips and
the `SplitHandle` became one part, `BeforeAfter` (`ui/before_after.tsx`), with *side by side* and
*flicker* beside the split (compare's overlay keeps its own, older, slider). Laid over each other
both pictures fill the box, so a source at another size still lines up; side by side they keep one
scale, so a small source looks small. The chips use the `--on-media-*` wash the background
preview's labels do. In the viewer the switch joins the quick turn's strip rather than the panel,
since it changes what the stage shows. In the results step a click on a result looks at it in the
pane instead of enlarging it: the comparison is what the step is for, and the enlarge button in
the tile's corner still opens the viewer. The looked-at result is bordered in `--accent-info`; the
ticked one keeps the full ring, so the two can differ.

## Jobs as a page: off the rail, picked by its title (2026-11-30)

The jobs bar is 340px, too narrow to show a render in full. The jobs page (J1) shows the same
strips the full width, at `#/jobs`, but is no place of the rail: it is a view of what the pill
counts, reached from the bar, Shift+J and the palette, and left the way it came (*← generate*,
Escape, the pill), so the rail does not grow a place that is only ever a detour. A strip is
picked by its title, a button stretched over the strip under the strip's own buttons, so the
strip stays one `JobStrip` with its buttons working, not a `ListRow` or a second card; the
picked one takes the info accent on its border, the colour a selection has elsewhere. On the
right a running render is `RenderJob`, the panel generate shows, never a third drawing of it.

## The jobs page is a table and the bar is gone (2026-12-18)

The jobs bar and the jobs page listed the same rows twice, the bar too narrow and the page's two
columns showing one job at a time. The long-work canvas's J2 is picked: one `DataTable` the full
width, grouped as the bar was, a row's buttons always shown (work is stopped from here, not
hovered for), the kinds as chips only while there is more than one. The pill opens the page
directly; a working toast's *jobs →* opens it on its row (`?job=<id>`, lit as the cursor's row is).
The render in full left with the right column: *open in generate →* on a render's row goes where
it is drawn already. Leaving the place for the page loses nothing: tracked jobs are the server's,
and the page's own work outlives the place that began it. *The kinds' chips have since become
five state tiles that filter (`StatTiles`), the table grouped by line, with the picked job's pane
beside it.*

## Could not load is its own kind, tinted danger (2026-12-04)

Desktop look canvas 2026-12-04, A4. A place whose first read failed used to say it four ways: a
toast over a `Loading` that never ended (levels, story, catalog, frame sets), a grey hint line (the
board, the log's sessions), a red `note-error` (settings › features) or a warn-tinted `EmptyState
needs` (settings › models, game › licences), which the needs rule (*never a red error*) meant for
something else. `CouldNotLoad` is the seventh kind of `ui/empty.tsx`: the same look as an empty
state, page or inline, with the alert icon and the danger tint where needs has warn, because this
is a failure, not a step the person still has to take. It sits where the answer would have been,
says what could not be read and why, and offers *try again*, so a passing fault does not need a
reload. A toast alone is wrong there: it leaves and the place stays blank. Once the place shows
something, a failed read again is still a toast, so what is on the screen is not taken away.

## A picture is opened in the window, not over it (2026-12-16)

In the window canvas, row p. The viewer dimmed the whole app to show one picture, and each thing to
make of it (edit, sides, moves, colours) opened a dialog over that, which hid the picture it was about. In a
desktop window that reads as a web page's pop-up. The picture is now a page on the place's column
(`ViewerPage`): the rail and the status bar stay live, its sides, moves and colours are views beside the
picture, words go in the bar at the foot, and results land where they were asked for. The pane stays
at the right as in the assets' details pane, so the eye does not move when Enter opens what it was on.
`Lightbox` keeps its scrim where a picture is only looked at from a picker, a run or a dialog.

**By hand or with AI is a switch, not a tool** (2026-12-17)

In the editor, redrawing frames with a model is the other side of one switch, first in the options bar,
and not a tool on the rail or a tab of the panel. A brush changes the pixels under it at once and
undo takes it back; a model is asked in words, takes time, and redraws the whole frame. Side by side
the two read as one, and people could not tell which of them a button meant. So with AI the rail, the
layers and the panels are gone, and the bar carries the same mark as the switch. The new frames stand
in their frames' places, marked *new*, and are saved only when used. The bar sits under the frame
rather than over it, since the frame's feet are what is being compared.

**Words get a line of their own** (2026-12-17)

The ask bar was one line of 1000px, and the box for the words had what the controls left. Anything the bar
had to say came out of that box: with ComfyUI down it was 130px and its own placeholder wrapped. A bar that
takes words is now two rows, 760px wide: the words, then everything else. The whole prompt had that
shape already, so the switch no longer reshapes the bar. Why nothing renders stands where the chip was,
since there is nothing to set for a render that cannot be asked. The one-line option (B) hid the pipeline
behind the chip. Bars with no words stay a single line.

**Every row of the assets' menu wears an icon** (2026-12-19)

TODO canvas 2026-12-19, item 8. This reverses the assets menu canvas of 2026-12-16 (1B), where only
an action the page shows as an icon (keep, the star, remove, the dice of *again*) wore one and the
other rows kept an empty icon's room. Read on the page, the half-empty column looked like icons that
had failed to load, and the menu was the one exception to "all rows or none" in the page. Now every
row has its icon, the make list's (edit, recolour) as everywhere else, and the selection bar's make
words wear the same ones, so the bar and the menu read alike. The board's right-click menus stay
words only; a kind's own lines stand apart from its add entries, which wear icons, and the menu
check (`tests/ui/test_menu_icons.py`) lets no module off any more. In the same pass *colours* reads
*recolour* in the menu, the bar and the viewer's tab, the verb the make list already uses; edit's
own panel keeps its *colours* tab, which is a place and not an action.

**One volume for every player; a player as wide as what it plays** (2026-12-19)

TODO canvas 2026-12-19, item 12 (boards t12a-t12c). Clips and tracks share one volume and one mute
(`lib/sound.ts`), set by the shared `VolumeControl` in either player or in settings › playback (then *sound*), and
followed by a track's tile, the board's sound note and the catalog's sounds too: two volumes were
weighed, for music that is louder than clip sound, and turned down as one more thing to set. The
clip player is as wide as the clip is shown, at least 640, centred under it, rather than one fixed
width: the seek bar's frames stay under the picture they belong to. Zoom and full screen moved
onto the clip's top-right corner so the controls keep to one line under a portrait clip. The track
player and the song share one 720 reading width. With *a clip opens muted* on, unmuting holds for
that clip alone; a hover preview with sound stays silent while anything else is heard.

## Every dialog on the one set's four sizes; Enter has one rule (2026-12-20)

The one set (approved 2026-12-19) was half adopted: ten sizes in two systems, and some 36 feet
written by hand. Every dialog now takes `question`, `rows`, `chooser` or `tool` by its job, and its
foot is `DialogFoot`; `small`, `form` and `medium` are gone, and `large` too once the picker
moved onto `tool` (the same day). Where the old size was medium, a form became `rows` (as tall as it needs) and a list or a
dialog with tabs a `chooser` (one height, so nothing jumps); a large one became a `tool`, 240px
lower at most, its body scrolling. `ConfirmDialog` and `NameDialog` are questions (440, not 480 and
400), which moves every rename, new tag, save-a-search and are-you-sure at once. Enter has one rule,
`Dialog`'s: a question focuses its yes as it opens and has no key handler of its own. No key hints
in a dialog, the palette, compare and review included (the user's word of 2026-12-19).

## An icon alone on a button is IconButton; its label is its tooltip (2026-12-20)

Some 75 icon buttons each wrote `type="button" class="icon-btn" title={x} aria-label={y}` by hand,
and the tooltip and the spoken label had begun to drift apart (several had no tooltip at all).
`IconButton` takes the icon as a component and one `label`, said and shown; a `hint` only where
the tooltip should say more (a key, what a press keeps). Its `size` is the icon's (xs, sm, md), not
the box's: an icon button stays 4px of padding round its icon, so a bar of them keeps its rhythm.
`pressed` is a toggle (`aria-pressed`, drawn `.on`); `tone="danger"` a stop. `test_no_hand_rolled.py`
refuses an `icon-btn` written anywhere else; `MenuButton` keeps its own, since it is an icon or a
button by its `look`. The review strip's thumbnails were `.icon-btn`s too; a picture is not an
icon, so they are `.review-cell-pick`. The dock's overflow (`» n`) and the split's grip (`⇔`) were
glyphs; they are `IconChevronsRight` with the count and `IconChevronsLeftRight`.

## Two control heights, md and sm, as tokens (2026-12-20)

A select had five heights (26 to 36px) and a button five more, each set by its place, so a select
beside a button matched only by luck (review 2026-12-20, P-6). There are now two: `--control-md`
(34px, the default, what `.dd-box` already was) and `--control-sm` (28px, the old `.btn.small`).
`.btn` takes its height as a minimum, so wrapped words still grow it. The place rules are gone: the
set bar's selects (30), the refine rounds (30), the render count (28) and a colour's number (26)
are `size="sm"`; the assets sort (32), the catalog's selects (36) and its head buttons (34) are md;
the selection bar's buttons and tag box (30) are sm. Each moved by 2px at most. A `TextField`'s
input (`input.select`) is md too, so a field lines up with the select beside it. What sits inside
another control (the tag box's add, the dock's overflow, the status row's *more*) is a part of it,
not a control, and says `min-height: 0`.

## Layout is .row, .stack and a gap, not a rule per place (2026-12-20)

About 75 rules in `style.css` said only "a column, N apart" or "a wrapping row, N apart", and the
gap drifted by 2px from place to place (review 2026-12-20, P-13). There are now five helpers:
`.row` (it was already there, 12 apart), `.stack`, `.gap-2` to `.gap-10` on the spacing scale,
`.one-line` and `.fit-contain`. Each rule that was exactly one of them is gone, and its class gains
the helper in the markup; the place's class stays, as the hook its tests and its other rules use.
Only rules whose class is written as a literal in the markup moved, and none that another rule
also lays out (a media query, a modifier), so nothing moves on screen. The helpers sit last in the
sheet so they win over a rule of the same weight, as the place's rule did. The build pages'
`build.css` rules are left: that sheet is scoped to its pages. New code lays out with the helpers;
the rules not moved (a gap of 14 or 18, a grid) are a place's own.

## Not found here is a warn edge, never a failure (2026-12-20)

A listed game or a footage folder whose folder is not found here (moved, another drive, made on
another system) is drawn, not refused: its card or row keeps its place with a 2px warn edge
(`inset 2px 0 0 var(--accent-warn)`), a warn line saying *not found*, and one tonal button that
says where it is now. Not danger: nothing is lost, it waits to be found. Not a toast on open: the
landing page knows before anyone clicks (canvas "A game made elsewhere", A). The same two parts,
`.proj-card.missing` and `.list-row.missing`, serve any later thing that can go missing.

## A dialog fills a field, a shelf fills a canvas (2026-12-21)

The board opened three dialogs (a picture, a sound, a character) and a level a dialog and a drawer, each
covering what it was filling and closing after one thing, so ten pictures were ten trips. Both now
have one `Shelf`: a docked column of what is kept that stays open while things are clicked or dragged onto
the canvas (canvas "Board dialogs", B). It is drawn from what was there (`Drawer`, `Tabs`, the shared
picker in a narrow shape), so a tile, a search and a filter are the same as in every picker. Dialogs
stay where one field is filled, replacing a prop's picture among them: there the choice ends the
task. In edit's layers the list of layers is itself the panel, so it has no shelf.

## The page's start continues the window's splash (2026-12-22)

Until app.js and its modules had loaded and the shell had read what it opens on, the window showed
a blank page after the desktop window's splash. Now index.html draws a cover over it (`.boot`,
TODO 2026-12-22, 1): the app's ground and the mark, the splash's look carried on so the
start reads as one. No words, since nothing is translated yet; the theme's tokens, since the inline
script has already set the theme. It is not a component: one page has it, once. It never takes the
pointer, the shell fades it out once it knows whether a game is open (`lib/boot.ts`), and an error
before then takes it away at once, so a failed start is never hidden behind it.
(Since 2026-12-29 it has words: *One wait, one loading sign*.)

## Wherever a place opens things, a tab row holds them (2026-12-22)

Edit, sheet and layers chose what they worked on through a select in the set bar, while generate and
the board held theirs as tabs. All three now take the `TabStrip` (editor tabs canvas, the base and
Q4 B): sets on edit and layers, sheets on the sheet place, the bar under it the open one's. Unlike
generate's tabs, the last one closes too (`closeLast`): a frame place can have nothing open, and
then says what was open lately as `ListRows` under its `EmptyState`, the way the games page lists
the games opened lately (Q2 B), rather than a start page of doors. Pick is not a tab of its own: it
is the set's tab's other mode, a `Segmented` *pick | edit* first in its bar (Q3 B), so one set
never takes two tabs.

## A connection that does not answer is not a toast (2026-12-22)

ComfyUI or the LLM not answering came up as a toast on every load, over the tabs and the tools, also
on places that need neither. It is a state, not the result of something the person did: the status
bar holds it, and a `ServiceNotice` says it where the work needs it (canvas *Notices, canvas fit and
"saved"*, A2's service board). The app's own server not answering stays a toast, as nothing works
without it. Where toasts sit is not decided yet.

## The start and a place reading strike the anvil (2026-12-22)

The start's three dots said nothing of the app, and the splash and the start each had dots of their
own. Both now show the logo's anvil struck by a hammer (canvas *Anvil loading animation*, 1A), and so
does `Loading` on a whole place, at 48px. It is one sheet of the logo's own pixels stepped by CSS
(`.anvil`, `ui/static/anvil.png`), not a clip: a clip would blur the 16 x 16 grid and need cutting out
for each theme. Its colours are the mark's, so no theme changes them. Inline, in a slot and on a
button the ring stays: under 24px a hammer is a smudge. Reduced motion shows the logo, still. Not
picked: 1B, a sword forged in three blows, since a start is often over before the sword.

Since 2026-12-31 hammer, gem and anvil stand on one line, the middle of the frame. The hammer used to
turn about the hand that held it, so for most of each second it hung right of the gem, and the anvil's
horn made its top half a pixel longer on the left. Now it goes straight up and down and only tilts,
and the anvil's top is as long on both sides. The logo keeps its horn: alone, nothing falls on it.

## A sheet card fits its character to the picture (2026-12-22)

A slot's picture on a sheet card was 72px with the whole frame, or the whole sheet, shrunk into it:
too small to tell a walk from a run. The card's picture is now 132px high and plays, cut to what is
opaque in the animation and scaled until that fills it (sheet cards canvas, S2). So two cards' sizes do not
compare, on purpose: comparing heights is the reel's work, at one zoom on one floor. A card has no
buttons (the same day it still had *edit* and ⋯): everything is the right-click's menu (`useSlotMenu`),
not a button per way, as the games page's cards keep only a click and a right-click too. Files' names went to the tooltip, as the picture says which animation it is.

## The reel is tiles and a stage (2026-12-22)

One floor strip held every animation at one zoom, so a dozen of them ran off the page and none was
big enough to judge. The reel is a column of tiles to choose from and one stage (canvas *Reel, sheet
cards and strays*, R2). What the strip was for, seeing a figure that grew, the stage does with the idle
faint behind the chosen one and the difference in words. The fit zoom is taken from every animation
of the direction, not from the chosen one, so choosing another never changes the scale. A zoom too
big for the stage scrolls inside it.

## The background colour is an argument, not words (2026-12-23)

The presets used to say *plain white background*, so white was baked into the prompts, was hard to key
from pale sprites, and changing it meant editing words. It is now a control beside the seeds (canvas
*Background colour control*), a swatch and a list and nothing newly drawn, the same in settings, generate, the
bar and the dialogs. The words are added as the prompt is sent, so the prompt a person reads stays theirs;
one that names a background wins, and the control says so instead of arguing with it. Magenta is the
default: of the key colours, the fewest sprites wear it. Clips show the picture's own and cannot change it,
since a first frame on white and words asking for magenta would make the clip drift between the two.

## The quiet grey can be read, and orange text has its own token (2026-12-25)

`--text-tertiary` had 2.2 to 3.7:1, so every hint was hard to read. Two ways were drawn on the page's own
screens (canvas *Hint contrast and catalogue tables*): A, hints alone take `--text-secondary`; B, the grey
itself is lifted. B, since paths, legends and placeholders had the same fault and a hint stays a step
quieter than its label. It reaches 4.5:1 on a panel and no further: at 4.5:1 on a raised surface too, dark
and light would lose the step. Orange as text had 2.6 to 3.0:1 in light, where the fill's orange has to
stay bright under dark words, so text and icons take `--accent-brand-ink`. A star over a picture keeps
`--accent-brand`: what is under it is not the theme's.

## Lines are table rows, and stale is hollow amber (2026-12-27)

The voices place was drawn three ways; A was picked: a place of its own, every line of the game in the one
table with one pane beside it, instead of a studio per character or voices kept inside the catalog. So a line
is a `DataTable` row and its takes are in the pane, not cards. The picked row's look moves from the jobs table
into `DataTable`, since both now pair a table with a pane. A take whose words, direction or voice changed is
*stale*: it was ready, so neither red (nothing failed) nor grey (there is something to hear), and hollow so it
is not read as *to pick*, which is amber and filled. The head of a character's lines holds buttons, so only
its chevron folds it.

## Voices and effects are one place, two sides (2026-12-28)

Sound effects could have been a place of their own, a tab of the catalog or a dialog. The voices place
became *sound* instead, with a switch first in its head: a line and an effect are the same work (write,
make a few, hear, pick), waited for on the same line and made by the same server. So the effects are
drawn with the voices' own table, pane, takes and bars, moved up a folder to be shared, and nothing new
was designed for them but the switch. They are not one list: a line has a voice, a direction and
a language, an effect a length and an animation, so neither side's columns would fit the other. There is
no dialog for making one: what is asked for stays beside what came of it, in the pane. From the catalog
one goes there and comes back with *← its name*, instead of a second editor in the drawer.

## A short track says tenths of a second (2026-12-28)

A step or a blow lasts well under a second, and a clock said 0:00 of it, so two takes could not be told apart by
length. Under ten seconds a track's length is now *0.4 s*, from there *0:12* as before: a song needs no tenths.
It is the player's own, so voices, the catalog's sounds and a board's sound card read alike, and a place in a
short track is said the same way as its length. Clips keep the clock, with hundredths where a frame is meant.

## How loud a sound is stands beside how long (2026-12-29)

What is done to a sound once it is made (its level, a loop, fades, the silence cut off) was drawn three ways: how
loud beside how long and the rest under *more*; one line over the takes; all of it folded there. The first was
picked: how loud is changed for nearly every sound and the rest for few, and all of it belongs to the sound, not to
a take. It is not an option of *make* either, since the takes there are done anew at once and nothing goes stale. An
empty field says how loud the sound was made instead of a made-up default, and a step starts there, so − is always
quieter than what was just heard. A take that cannot be as loud as asked is not a failure: the sound stays *ready*
and the pane says where it stops. One sound is changed back in its pane; several get a toast with *undo*, as their
levels differed before.

## The game export has a tab per kind, and sounds go by default (2026-12-29)

Sounds in the export were drawn as tabs beside the sheets (A) and as one long list with the sheets (B). A was
picked: a sheet is judged by its frames and a sound by when it plays, so one table would leave half its columns
empty on every row, and the sheets' list is as it was for a game with no sounds. The tabs are the kinds first and
the two list files after them, in the same order.

They go unless the game says no: a sound is in the list only once a take was picked for it, and that pick is the
decision; asking again would let games ship silent without a word. The sync to Godot keeps the same choice, as two
switches of one meaning would disagree. In the lists a line is its words, not its id, which is a number of the
script's. The sound place opens the same dialog on its sounds instead of having an export of its own.

## One wait, one loading sign (2026-12-29)

Opening a game was a toast, a blank page and then a small anvil high on the page, and the frame places
struck the anvil while a toast at the top counted the same frames. Two signs for one wait read as two
things going on. Now what is on screen decides (canvas *One loading sign*, A, C and D). A game opening
replaces everything, so the start's cover comes back and says it: the anvil in the exact middle of the
window, by the owner's choice, with the words, the bar and the count hung under it so it never moves
from the splash to the place. A place with nothing to show yet says it under its own anvil, in the
middle of its room. With something still on screen a toast does, one from the click to the end, since
an anvil would cover what can still be read. The cover's words come from what the last page kept, as
nothing is translated yet when it shows. It gives way after ten seconds with nothing new: a sign that
covers the window must not outlive its news.

## Levels leave for an app of their own (2026-12-31)

The levels place, its editor, play mode and level export are gone: laying out a level is an editor's work and gets
its own app ([ADR 0016](../adr/0016-levels-in-an-app-of-their-own.md)), while areas, their backgrounds and the
tilesets for Tiled stay here. What the story owes an area is now made in the catalog, on that area.

## Where the mockups live

The progress and form-control designs were drawn as Claude Design canvases (private
artifacts, so the links are not recorded here). They were proposals; the shipped
UI in `apps/asset-workbench/src/asset_workbench/ui/static/` is the truth where the two
differ, and the differences are listed above under "Not built" and "Fixed".
