# Board (the place)

## Purpose
The game's idea boards, the first stage. A game has one or more boards (an *ideas* board, *the
world*, a dropped *pixel look*), each a free canvas (PureRef-like) of reference pictures, notes
written in markdown, colour swatches, freehand drawings and groups, with named relations drawn between things ("Fox
Girl → favourite weapon → Lantern blade"). It is where a game starts before anything is generated;
what is on it is meant to be handed on to generate (step 2 of the canvas, *make…*, turns things on
it into characters, prompts and palettes).

## What the person sees
- A **place**, first on the rail (an item in `lib/nav.json`, route `#/board`, under the game's
  `/games/<id>/`). The places of nav.json's group `flow`, board to layers, read as one flow (a
  small ▾ under each but the last); the shelves follow.
  An existing game opens where it left off; only a game opened *by idea* with nothing made yet lands
  on the board (`app/dialogs.tsx`, the open dialog's `onOpened`).
- **Board tabs** at the place's head, generate's strip (`ui/tab_strip.tsx` `TabStrip`;
  `panels/board/boards.tsx` `BoardTabs`): a tab per board with how many things it holds, the one
  shown underlined in `--accent-brand`. A double-click on a tab, or *rename…* on its right-click
  menu, renames it (a name dialog; refused for a name another board has); the right-click menu also
  has *duplicate*, *export…* (the export dialog for that tab's board, see *Export*) and
  *remove…*. × on a tab (none when there is one board) removes it after a
  `RemoveDialog` (its things and relations go, its pictures stay on disk until the disk place prunes
  them, what was made from it stays; "It can be brought back from the + new board menu.").
  **+ new board ▾**: *blank*,
  *duplicate <name>* (its things, named `<name> copy`), *from a board file…* (a `.smidjaboard` or board zip chosen, brought
  back as a new board), and *bring back <name>* for each removed board.
- A `PageHead` on one line: *board* with its count, and at its right (`aside`) *export…* (a
  text button: the export dialog for the board shown, see *Export*) before *saved* / *saving…* /
  *not saved*. The chat's button is in the dock (below), since 2026-11-08. While the board
  holds something that plays (a moving picture, below), a `Switch` *animate* stands before
  *saved* (`LiveSwitch`, `panels/board/live.tsx`): on, everything live on the board plays; off,
  each shows its first frame. It is on at first (off for a person whose system asks for less
  motion, `prefers-reduced-motion`) and remembered for every game (pref `board.animate`).
- **The dock** at the canvas' foot (`panels/board/dock.tsx`, `BoardDock`), centred between the
  relations panel and the minimap: each kind's adds (`adds` in `board/kinds.tsx`, each with its icon:
  note, page, add…, colours, draw; *add…* stands for the kinds chosen from what is kept, `DOCK_ADDS`, and
  opens the shelf, below; pressed while it is open, it closes it), put in free space near the middle of the view (below);
  right after them the chat's
  button with its label, *talk to the board…* (`bd-chat-btn`, its entry `chat_entry.ts`, there only
  while the chat is on; since 2026-11-10, before that an icon after the zoom): pressed while the
  chat shows, it opens or closes the chat's sheet and undocks a pinned one; alt+2 does the same;
  then, after a rule, the zoom: zoom out / percent / zoom in (magnifier icons, so no + reads as an
  add) and fit (an icon too, Lucide maximize-2; *fit the board (F)* in its title, F being the key as bound).
  The empty board's buttons are the same adds (`AddButtons`) and *talk to the board…*, the one
  filled button. The chat itself is not in the dock: it is a sheet at the foot (below).
- **Where an added thing lands.** One given a point stays there: a double-click, a drop, the
  board menu's *… here*. One given none (the dock, the empty board's buttons, N, the palette's
  *a note* / *a page*, a paste) goes in the free spot nearest the middle of the view
  (`freeSpot` in `panels/board/model.ts`): its frame centred there, moved in steps of 40 px
  to the nearest place 20 px clear of every thing. A group's frame counts as a thing, so it
  lands in no group, even when the view's middle is inside one; drag it in, or *move into* from
  the list, to make it a member. The view moves just enough to show it (`reveal` in
  `board_view.ts`), clear of the holder's sides, of the dock at its foot and of the selection's
  bar at its head: the thing comes selected, and its own bar must not cover it (68 px are kept
  at the top). The rule is the one the agent tools place by
  (`features/core/board_tools/place.py`: the same 40 px, `beside` stepping until nothing is
  overlapped, a thing placed with no `group` landing in none); with no room within 1600 px it
  goes under everything, as `below` does. Since 2026-11-12; before, it landed in the middle
  of the view, over whatever was there and into the group there.
  A thing an agent tool puts beside a member joins that group, whose frame grows to take it; when
  another group then takes the thing (`add_group` holding it, `move_into_group`), the first frame is
  fitted round what it still holds (`place.given_away`), so the two never stay over each other.
  A group left holding nothing keeps its frame. Since 2026-11-12.
  A thing an agent tool puts into a group (`group`) goes under what the group holds, reckoned by
  the frames (the things whose centre it holds, as `groupAt`), not by their `group` fields, and
  steps down past anything lying over the group's frame already. When the frame grows to take it
  (into the group, or beside a member), nothing is left under it (`place.pushed`): each group, with
  what it holds, and each thing in no group that the grown frame comes over, and the old frame did
  not, moves clear by 40 px, to the right when it lay wholly right of the old frame, else down; what
  a moved one then comes over moves the same way, in turn. What lay over the frame already stays.
  So the new thing stays in its group, no smaller group holds its centre, and the next one goes
  under it. Since 2026-12-22; before, the grown frame reached over the group below, the new thing
  fell into that one, and the next one added landed on the same spot.
- **Move / copy to board…** on a thing's and a selection's right-click menu: a `rows` dialog lists the
  other boards (a click on one sends there) and a row *a new board* for a name, which the foot's
  filled *move to a new board* / *copy to a new board* sends to (Enter too); the foot's left says
  what happens to the relations. What goes is the selection with what its groups hold;
  it takes the relations among itself, and a relation to a thing left behind stays behind (moved:
  it goes). It lands to the right of what the board holds, under new ids. A toast says
  "moved 2 things to the world" with *undo* (takes them off there and, moved, puts them back).
- **The canvas** (`panels/board/canvas.tsx`), a dotted plane drawn at the view's zoom (10%–400%):
  - the wheel zooms at the pointer; space held or the middle button pans;
  - a press on the plane draws a box that selects; shift adds; a drag moves the selection and what
    selected groups hold; a group is dragged by its title;
  - the corner square resizes (a picture keeps its shape unless shift is held); the round dot on the
    right edge is dragged onto another thing to relate the two;
  - **pictures** (a library entry, a render, or a file dropped or pasted) with their name under them.
    A still picture whose file no longer answers (its asset removed for good and its file
    deleted) keeps its place as a dashed frame with the warn chip *its picture is gone*
    (`StillPicture`, `.bd-picture-gone`), as a character card whose character went does. A
    sound whose file is gone still draws its card with an empty line and does not say so yet.
    A picture that points at a library **animation** (a gif, apng or webp the sheet step saved)
    or **sheet** moves (`MovingPicture`, `live.tsx`; since 2026-11-14): it is drawn as the shared
    `Sprite` (`shared/anim_play.tsx`) filling its frame, pixels kept crisp, its name still under
    it. An animation plays its file; a sheet plays one of its named animations (`source.anim`,
    else its first; every frame in order for a sheet that names none), cut from the sheet's
    picture as the server reads it now (`GET /catalog/played`), so a sheet saved again plays as
    it is the next time the board is opened. Every moving picture of a board plays on one clock
    (`usePlayback("board.play")`), so they stay in step, and the head's *animate* stops them all
    on their first frame. One plays only while it is in the window and its long side is at
    least 24 screen px: until it has been both, nothing of it is read and its thumbnail is
    drawn, as a still picture's is; panned out, it stops. It moves, resizes (keeping its
    shape), groups, relates, copies and undoes as any picture does;
  - **sounds** (`sound`, `panels/board/sound.tsx`; since 2026-11-14): a track kept in the assets,
    pointed at and never copied, drawn as a small card (`.bd-sound`): its name over the shared
    `TrackLine` (`shared/track_player.tsx`): a play button, its waveform with the part heard
    lit, its length. A sound never starts by itself and the head's *animate* does not drive it
    (a board of sounds alone has no switch); one thing is heard at a time, page-wide: a sound
    started pauses any other track or clip with its sound on ([assets](assets.md),
    `lib/now_playing.ts`). A press on play is the button's alone: it neither selects the card nor
    drags it; the card is taken anywhere else. It moves, resizes, groups, relates, copies and
    undoes as any thing does. Its bar says *sound · 1.5 s* (its length, once read) and holds its
    name field; the list names it with a speaker icon and *sound*. Make… reads nothing of it;
  - **characters** (`character`, `panels/board/character.tsx` and `cast.ts`; since 2026-11-14):
    a catalog character's card. Nothing of the character is copied: the board keeps its catalog
    id and its name as last seen, and the card is drawn from the catalog as it is now (the board
    reads `GET /catalog.json` and `GET /catalog/coverage.json` once it holds a card). Its head
    is a 44 px portrait (a person icon in a dashed box when it has none), the name, and a hint
    of what the catalog knows: its role, its standing height and how many of its animations
    are made (*player · 40 px · 2 of 3 made*; with none made, *player · nothing made yet*).
    The card shows what the character has and nothing else. Under the head is a reel of its
    made animations, in the catalog's order of animation types: each as the shared `Sprite`
    on the board's clock with its name under it (the first of its directions that plays; the
    head's *animate* stops them, and a board with a card has the switch), in as many rows as
    the card's width takes. An animation required and not made is not in the reel: what is
    owed is one warn mark on the card's bar, by *make…* (*owed: run*; several by name, past
    three *owed: run, attack, hurt +2*). Under the reel are its sounds, each a `TrackLine`
    with the action or the name it is for. With nothing made and no sound the card is
    its head. A press on a play button is the button's; anywhere else the card is taken.
    **The card is as tall as its content.** Its height is not the person's: the kind says how
    high a card is (`tall` in `kinds.tsx`, `cardHeight` in `cast.ts`: worked out from the
    catalog and the card's width with the measures the stylesheet draws by, not measured off
    the page), the place keeps the card's `h` at that without a step of undo
    (`useContentHeights`, `board_state.ts`), so the selection's outline, relations, a group
    round it, the minimap and an export see the card as it is drawn; and the resize handle
    changes its width only. A card lands 300 px wide. Its name is the catalog's: it has no name field, no *name it…* and F2 does
    nothing on it (`nameFixed`), though `[[its name]]` finds it; renamed in the catalog, the
    board's copy of the name follows without a step of undo. Its bar says *character · name*
    and holds *open in the catalog →* (the character's drawer), *make…* (the make entries for
    it: make… reads its portrait and references as pictures and its name and description as
    words, `readsAs`), *lay out its parts* (its portrait, references and the sheets its
    animations are packed in, each kept in the library, put on as board pictures in a row
    beside the card, in a new group named after it; one step of undo) and *take off the
    board* (the card goes, the character stays). **A character the catalog no longer has** is
    a dashed card (`.bd-char-card.gone`) with its last name and a warn `Chip` *no longer in
    the catalog*; its bar says so and offers only *take off the board*. **The catalog links
    back**: while a card is on a board the character is linked to that board in the catalog
    by the card's id (`character_boards`, the character drawer's *from the board*),
    and unlinked when the last card goes. The page
    keeps this true (`useCastLinks`) against the cards on the board, whenever the board or the
    catalog it read changes: a linked card no longer on the board is unlinked however it went
    (taken off before the catalog was read, in another window, by an undo or a redo).
    **The catalog's ties** (TODO canvas 2026-11-17, R3; `catalog_ties.tsx`): when two cards of
    characters the catalog ties (`character_relations`, see [catalog](catalog.md)) are on one
    board, the tie is drawn between them, under the things, as the catalog draws it
    (`shared/relation_kinds.ts`: family, mentor, serves and other solid, friend and ally dotted,
    rival and enemy dashed; an arrow only on a one-way mentor or serves), with a chip at its middle
    marked with a link and *kept in the catalog* on hover, its label (else its kind) and ⇄ when it
    is both ways. It is read-only and is **never written into the board's document**: it is a layer
    of its own, read from the catalog the board already reads for its cards (`useBoardCast`,
    again when the window is shown again), so the board stays the server's, changed by operations
    ([sync](../sync.md)), and a tie changes only in the catalog (catalog › relations). A tie whose
    two cards the board also relates itself stands 14 px aside, so both show;
  - **notes** drawn as markdown (`lib/markdown.tsx`: headings, lists, to-dos that tick in place,
    quotes, code, a rule, bold, italic, struck, links, `#hex` shown with its colour, and `[[name]]`
    that selects and shows the thing of that name, dim when nothing has it). A note is a sticky,
    a thought or a comment in a few lines, written in place: double-click or Enter writes, Escape
    stops. It never scrolls: text past its frame fades out at the foot (`.bd-note-read.more`) with
    how many words are left (`.bd-note-more`, *38 more words*: a block wholly under the foot counts
    whole, the one it cuts by the part hidden), and the wheel over it zooms the board; a long
    text is what a page is for (the bar's *page*). The textarea it is written in scrolls. A **page** (`panels/board/page.tsx`)
    is a document card: a head (page icon, its title, that is its first heading, else *untitled
    page*; its words), the rendered text fading out at the foot, a foot of counts (*1 / 3 to-dos*,
    *2 links*, *double-click to open*); empty, an `EmptySlot` says *nothing written yet*; below 45%
    zoom only its title. A page is written in its **drawer** (`PageEditor`, the shared `Drawer` at
    `side="bottom"`: a sheet over the board's foot, 68% of it, centred and min(820px) wide as the
    swatch's sheet is, rising from below, with a scrim the
    board above still takes clicks through; a press on the board closes it, as Escape does). Its head is the
    title, a bare field that rewrites the first heading (`withTitle`), with *board · words · to-dos
    · saved* under it and *write | side by side | preview* as icons beside × (`Segmented` in the
    drawer's `actions`; it always opens on *write*, centred in the well, and the view chosen lasts
    while it is open). Under it a row puts markdown
    in at the caret or around the selection: heading (`## `), bold, italic, list, to-do and quote
    (on the selected lines, off again when all have it), *link a thing…* (a `MenuButton` of the
    board's named things, `[[name]]`), a `ColorBox` (`` `#hex` ``, replaced while the picker is
    open; its side chips are the board's colours) and *what the page takes* (the marks, each put
    in when picked); ctrl+B and ctrl+I are the
    `board.page` scope. The text is written in a darker well (`--bg-log`) without its leading
    heading, which is the title: a layer behind a transparent textarea draws the same lines with
    the marks toned down (colour only, so it wraps alike; a `` `#hex` `` is underlined in its
    colour, drawn behind the text). Enter on a list's, to-do's, numbered or quoted line starts the
    next one (the number one up, the box empty) and on a line that is only its mark ends the list;
    Tab indents a list's selected lines by two spaces, shift+Tab takes them back (both fixed keys
    of `board.page`; off a list they are the browser's). A heading typed at the top of a page
    without a title stays in the text until a title is typed. The preview has its to-dos and
    `[[links]]` live (a link shows the thing on the board beside the drawer). The text is written
    into the board as typed (one undo step at opening; the browser's own undo inside the text,
    which takes the row's marks back too; a colour from the picker goes in quietly while it is
    picked and is put in again as typed once the text has the focus back, so one undo takes it). A
    `#` typed at a word's start lists the board's colours under the caret (each swatch's, once,
    with the first name it was given; at most eight), narrowed by the hex or a name's word typed
    after it; ↑ ↓ choose, Enter, Tab or a click put `` `#hex` `` in for what was typed, Escape
    closes the list and leaves the text (the textarea is the list's `combobox`). Double-click, Enter, the bar's *open ⏎*, the menu's
    *open* and the dock's *page* open it; Escape and × close it; while it is open the board's keys
    and paste are off.
    "make it a note" closes it;
  - **swatches**: a row of colours, each optionally named (coat, outline: its title on the board).
    A double-click, Enter, the bar's *colours… ⏎* or the menu's *colours…* open them in a sheet over
    the board's foot (`SwatchSheet`, `Drawer side="bottom"`, min(560px) wide, centred, as tall as its
    colours up to min(60%, 520px); the board pans the swatch above it): a row per colour, one under the other: a grip (drag it, or alt+↑ ↓
    on the row), its `ColorBox` (the swatch's other colours beside the picker), its hex (taken once
    it is six digits), a name (40 characters) and × ; the head has *copy hexes*. + *add a colour ▾*
    (a `MenuButton`, also the bar's +) holds *a new colour…* (a shade lighter than the last, its
    picker opened), *the colours of* each picture on the board (up to eight; what it has not got
    already) and *shades of colour n* (a darker and a lighter either side of the chosen row). 16
    colours at most. The sheet is one undo step, as a page is; Escape closes a picker, then it, and a press on the board closes it;
  - **drawings** (`ink`, `panels/board/ink.tsx`): *draw* in the dock (or P, the board menu's
    *draw here*, the palette's *draw*) picks the pen up: the dock becomes the pen's bar (`PenBar`,
    centred by its margins, not a transform, so its `ColorBox` list is placed from the page): a
    `Segmented` of pen / marker / highlighter / eraser (icons, P M H E), a `ColorBox` (the swatches'
    colours and those drawn with, under *on this board*), a `Segmented` of three widths (each pen
    its own three, `SIZES`; [ and ] step them) and *done* (Escape). The pen's tool, colour and width
    are a pref (`board.pen`). While it is held the selection bar, the relations panel, the handles,
    the menus and the double-click are off and the hints are the `board.pen` scope's (drag draw,
    shift drag a straight line, alt drag the eraser cuts, space pan, undo, esc done); a press
    anywhere, a thing included, draws (crosshair; the eraser a ring as wide as its reach); space and the middle button
    still pan, the wheel still zooms. A stroke is drawn as it goes (`bd-wet`), thinned when let go
    (Ramer-Douglas-Peucker at 0.6 screen px, to a tenth; a pen tablet's varying pressure keeps
    every point and its pressure instead) and put by `putStroke`: into the drawing the pen is
    drawing into when it lands within 160 board units of it (its box grows, the strokes shifted
    when it grows up or left), else a new drawing, which the next strokes go into. A stroke past
    4000 numbers is cut in overlapping pieces; a drawing of 500 strokes is followed by another; past
    the board's 400 000 numbers of ink a warning says so and nothing is drawn. Each stroke is one
    undo step. The eraser (8 screen px, sampled along the drag) takes a stroke off whole, or with alt
    only what of it is in reach (a line is split where the eraser enters and leaves it), leaving pieces; a drawing with none left goes, with its relations; one
    sweep is one undo step. Putting the pen down leaves the drawing last drawn into selected.
    A drawing is drawn as an SVG of its strokes in `vw` × `vh` stretched to its frame (smoothed
    through midpoints; a highlighter at 35%, butt ends, under the rest; with pressure a segment per
    step at its width), keeps its shape on a resize unless shift is held, and is selected by its
    box. Its bar: *drawing · 3 strokes*, *draw into ⏎* (also Enter, a double-click and its menu's
    *draw into*: the pen into it, however far a stroke lands), a `ColorBox` that recolours every
    stroke (one picker drag is one undo step), a `Segmented` width for all (each stroke its pen's
    size) and *remove*. make… reads nothing of it;
  - **groups**: a named frame; a double-click on the frame, clear of the things it holds,
    selects the group (its hairline is hard to hit; the title drags it); a thing belongs to
    the smallest group holding its centre;
  - **relations**: arrows with a label chip; a *loose* one is dashed. A relation may carry a **note**
    (markdown, up to 4000 characters: why the two are related); its chip then shows a note icon (a
    relation with a note and no label shows *note*). While the relation is selected the note is drawn
    under its chip, over the things beside it; a click there writes it (a textarea; Escape or leaving it stops), as *note* on
    the bar and *write a note…* / *edit the note…* on its menu do.
- **Selection bar** over the canvas, what is selected decides it: a relation has its label (a
  `ComboBox` of suggestions: favourite weapon, lives in, rides, enemy of …), a `Switch` *loose*,
  *note*, reverse and remove, and between two character cards *save to the catalog as ▾*
  (`board_catalog_save.tsx`, a `MenuButton`: under *<from> is <to>'s…* the kinds of tie, each
  saving the relation's name as the tie's label from its *from* card's character to its *to*
  card's, a friend, an ally, a rival or an enemy both ways; then *just this label, as written*, a
  tie of kind `other`). The relation stays on the board; the catalog's tie shows beside it, and a
  pair the catalog ties already is said (`relation.exists`); several things have group / relate / remove; a group or picture its name
  (`TextField`); a picture also *its colours* (a swatch of its main colours) and, a still one, *make ▾*
  (the make list under its head, each entry with what it makes on a second line); a note a `Segmented`
  note/page and *write* (a page: *open*); a swatch its count, *colours…* and + (the sheet's add menu).
  A moving picture's bar (`MovingBar`, `live.tsx`) says what it is in place of *picture*
  (*animation · 8 frames*, *sheet · 4 frames*: the frames it plays), and holds, after the name:
  for a sheet with named animations a `SelectBox` *which of the sheet's animations it shows*
  (each with its frames; choosing one sets `source.anim`, one undo step), *its colours* (from
  its thumbnail), and a text button *open on its sheet →* (an animation: *open in sheet →*)
  that opens the frame set it was saved from on the sheet step's animations (the shell's
  `openFrameSet(…, "animate")`, as the catalog's *open its animations* does). The button is
  there only when the entry says which set and project it was saved from.
- **The list** (`panels/board/list.tsx`, `BoardList`; board sidebar canvas 2026-11-01): the shared
  `LayersStrip` (`shared/layers_strip.tsx`, edit's and compose's) at the board's left, headed
  *on the board*, shown even on an empty board (*nothing on the board yet*) so nothing jumps when
  the first thing lands. Its rows are in reading order, as the markdown export reads: the groups
  top to bottom, then left to right, each with its things under it (`.depth-1`), then the things in
  no group. A row is the thing's thumbnail (a picture's; a swatch's colours; else its kind's icon),
  its name (`nameOf`) and a line (`line` in `KINDS`: a note's or page's words, a page's to-dos, a
  swatch's colour names or first hexes, a drawing's strokes, a group's count; a moving picture's
  *animation*, or *sheet · idle* with the animation it shows), then *· n relations*. A moving
  picture's thumbnail is its file's (a sheet's whole picture, an animation's first frame).
  The name and the line end in an ellipsis where the strip is too narrow (the list never scrolls
  sideways); the row's tooltip holds both in full.
  No eye: nothing on a board is hidden. A group with things folds (its chevron); one holding
  something selected stays open. *find on the board* (a search field over the rows; Escape clears
  it) keeps what its name or words match, with its group's row; *nothing here is called that*.
  - one selection with the board: a click selects (shift, ctrl or ⌘ add or take off) and, when the
    thing is off screen, centres it at the same zoom; selected on the board, its row is lit; the
    pointer over a row rings the thing in `--accent-info` (`hover`);
    while the pen is held the rows wait (dimmed, no pointer);
  - a double-click on a picture or a group types its name over (the strip's field, 120
    characters), F2 does it for the one selected (the bar's name field when the list is folded);
    on anything else it frames the thing (a group with what it holds);
  - right-click is the thing's own menu, with *show on the board* first and, for any thing, *send
    to back* beside *bring to front* and *take out of <group>* when it is in one;
  - dragging a row onto a group's row, or onto a row inside a group, puts the thing in that group:
    it moves into the frame under what the group holds and the group grows to take it; onto a row
    in no group, out of its group, to the right of everything at the same height (one undo step);
  - the selected thing's relations (`Relations`, `inline`) are the strip's foot; the corner panel
    is drawn only while the list is folded;
  - its chevron folds it to a 26px tab (*show the list of what is on the board*), as alt+1 does;
    folded or not is the pref `board.list` (open at first);
  - how wide: at first it follows the screen, 16% of the window between 248 and 400px
    (`clamp(248px, 16vw, 400px)`). Its right edge is a `PanelGrip` (`ui/panel_grip.tsx`): dragged,
    the width is the person's own, 200 to 480px, the same on every board and every game (the
    global pref `board.list.width`; absent or null, it follows the screen); the width shows in a
    mono chip while dragged; a double-click on the edge lets it follow the screen again. The edge
    takes the focus (`role=separator`), ← and → change the width by 16px; its tooltip says *drag
    to set the list's width · double-click: follow the screen again*. Folded, there is no edge.
- **Relations** panel at bottom-left while one thing is selected and the list is folded: its
  relations both ways; a row selects that relation.
- **Minimap** at bottom-right (click to move there), and above it the dashed **hand-off**
  (`.bd-handoff`, `BoardHandoff` in `panels/board/handoff.tsx`): the way on to generate, carrying
  the board with it. It is one of three, by the selection and by what the board has made
  (`handoffOf`):
  - with things selected, **make from the selection… →** over *reads 2 pictures · 1 note* (what
    the make would read, `readsSummary`); a press opens the make entries for the selection
    (the same `makeItems` a thing's menu and a character's bar offer, as a `MenuButton`'s list: a
    second press closes it),
    and a pick does what it does there (`makeOf` in `board_actions.ts`: the prompts dialog, the
    catalog's, the palette handed over, the pictures described);
  - with nothing selected and no prompts made by this board, **make from the board… →** over
    *reads 5 pictures · 6 notes*: the same, for everything on the board (its groups and the
    things in no group; a group stands for what it holds, as a selected one does), so what is
    made is kept on each of those as a chip, as a selection's make is;
  - with nothing selected and prompts made by this board, **N prompts wait in generate →** over
    *from 2 groups* (or *from 3 things*): a press goes to generate. The count is the board's
    own `made` links of kind `prompts` (`waitingOf` in `board_model.ts`); a make kept on
    several things is counted once.
  A selection nothing can be made of (a drawing, a sound) shows the waiting prompts if there
  are any, else no button. An empty board, or one nothing can be made of, has no button. The
  button never counts generate's own prompts.
- Right-click menus (`ContextMenu`) on the plane, a thing, a selection and a relation; the empty
  board asks *what is the game about?* with the dock's adds (`AddButtons`: note, page, add…,
  colours) and, while the chat is on, **talk to the board…** as the one filled button, with a hint
  of what it does for a board that holds nothing (`chat_entry.ts`, so nothing is
  offered while the feature is off). The empty board's words take no press (`.bd-empty`,
  `pointer-events: none`, since 2026-11-14): a double-click on them writes a note and the pen
  draws through them, as anywhere on the plane; only its buttons are pressed, and they wrap
  when the plane is narrow. `KeyHints` at the foot.
- **Make from this picture** (make from canvas 2026-11-15, 1C): one picture's right-click menu
  opens with the make list (`shared/make_list.tsx`, the entries a tile's menu has in assets:
  *edit…*, *recolour…*) under its head, above the picture's other lines. *change view…* and
  *make moves…* are not listed (`plain`, sides and moves belong to a character 2026-12-18): a
  picture is made a character first (*add to the catalog…*, which says so), and a character
  card's menu has *sides…* and *moves…*, which open its page in the catalog on that view
  (`onCatalog(kind, id, view)`, `showCharacter(id, view)`). A picture that moves (an animation,
  a sheet) keeps the entries, disabled, with the why.
  A picture from assets starts as its entry there; the board's own (pasted, dropped, from the
  web) is kept in assets first (`POST /library/keep`, `board_pictures`), then the dialog opens on
  that entry. Several things selected do not offer it.
  *recolour…* (5A, see [assets](assets.md)) puts the picture it makes on the board, to the right
  of the one it was made from, with a *recolour of* relation from the new to the old (one of the
  suggested relation names), as one step of undo; the new picture is selected.
- **Make…** (canvas M, `panels/board/board_making.ts`, `make.tsx`, `prompts_dialog.tsx`): a thing's or a selection's menu then has what can
  be made of it. Its *scope* is a group's things (with the things of the groups inside it), or the
  things selected (a selected group counts as its things); what is made is kept on the group, or on
  each thing selected, as `made`, drawn as green chips (→ character Ember, → 6 prompts · tab 2,
  → palette · tab 1) that open it: the catalog on what was made, generate's prompts step on the tab.
  - *add to the catalog…* (needs a picture): the gallery's dialog (`shared/make_dialog.tsx`), a
    character, an asset or a background, its name the group's and its look (or notes) started from
    the notes. Closed before it is made, the form stays with those pictures, and an answer describe
    gives meanwhile is in it when it is opened again. The pictures are kept in the library on the way; the chip says what was made
    (→ character Ember, → asset Lantern) and opens it in the catalog. A character remembers the board
    and the group or things it was made of; its *open on the board →* comes back here with them
    selected.
  - *prompts…*: what the writer reads (the pictures, described first by the describe pipeline; the
    notes; the swatches' colours as the palette; the firm relations, `A — label → B` and their note
    after a colon, a loose one left out; for a group, the board's notes in no group too), how many, and into *a new tab* (for a
    pipeline chosen there) or an open tab (after its own prompts). The target model follows the
    pipeline's kind. A `rows` dialog: *the writer reads* (the ticks), *how many*, *into*, *for*, a
    closing note. *write, stay here* (tonal) or the filled *write, open in generate →*; the prompts are saved in the
    tab. The hand-off then says *N prompts wait in generate →*, *from M groups*.
    The dialog does not hold the window: closed while the writer works (*close*), it goes on, the
    jobs pill holds it (*see the prompts…*) and a toast says when it is ready. The link lands on
    the group either way, also when the board was left meanwhile (`changeKept` in `board_doc.ts`); the tab is opened only when the dialog was still open, and opened again
    it says what was written (*close*, *open in generate →*). Closed while nothing runs, it is forgotten.
  - *palette for generate*: the swatches' colours (else up to four pictures' main colours) become
    the active tab's palette, switched on; its other choices (in the words, as a picture, snapped)
    stay as they were.
  - *save as palette…* (only where there are swatches; canvas 2026-11-16, LA): the swatches'
    colours, each once and with the name a swatch gave it, named (`SavePaletteDialog`, the
    group's or the thing's name to start from) and kept as a saved palette for every game
    (`POST /palettes/save`, made from `board swatches`). The board document is not changed and
    no link is kept: the palette lives in the home, offered by generate's palette fold and every
    `ColorBox` (the swatch's own, the pen's).
  - *describe the pictures*: what the describe pipeline sees in each picture, as a note under it.
- **The shelf** (`panels/board/shelf.tsx`, its state `use_board_shelf.ts`; board dialogs canvas
  2026-12-21, B): the shared `Shelf` ([pickers](pickers.md#the-shelf)) at the right of the canvas,
  *add to the board*, with four tabs: *pictures*, *animations* (kept animations and sheets), *sounds*
  and *characters*. The dock's *add…* opens it on the tab last open, the board menu's *pictures
  here…*, *sound here…* and *character here…* on theirs. A click adds in free space near the middle
  of the view; the first after a *… here* goes at the point the menu was opened at; one dragged
  goes where it is let go. It stays open for the next. What this board already points at is marked
  *on this board* and, but for a character, can be added again. The minimap is folded away while it
  is open, and the board's keys work beside it.
  - A **picture** goes through `POST /board/picture`, as a dropped file does.
  - A sheet or an **animation** lands as a moving picture: the route
    answers its `source` with `media` and the size of one frame (not the whole sheet's), and a
    frame under 96 px on its long side is grown by a whole number until it is (`frameOf`,
    `model.ts`; the agent tools' `add_picture` does the same, `board_tools/media.py`), so pixel
    art lands big enough to see and its pixels stay square. A sheet with no atlas to cut frames
    from lands as a still picture of itself.
  - A **sound** is asked of the same route, which answers a track as a sound (`kind: "sound"`, its
    card's size), and the page puts a `sound` on the board (`pickedItem`, `kinds.tsx`).
  - A **character** (`CastShelf`, `panels/board/character_pick.tsx`): the catalog's characters as
    tiles, two to a row (`.bd-cast-tile`). A tile shows what the card will: the portrait, the name,
    *role · 2 of 3 made* (or *role · nothing made yet*) and the made animations small, standing still and
    playing while the tile is hovered or focused (*nothing made yet* with none). A search filters by
    name or role; Enter in it puts on the only one it leaves. A character with a card on this board
    is marked *on this board* and cannot be put on twice. Under the tiles, how many the catalog holds
    and *open the catalog*.
- **Keys**: the `board` scope of the keymap (`lib/keymap.ts`, declared in `board_keys.ts`;
  rebound in settings › keys), defaults: ctrl+Z / ctrl+shift+Z (ctrl+Y), ctrl+G group,
  ctrl+shift+G ungroup, ctrl+A, Delete, F fit, L relate the two selected, N a note; fixed: Escape,
  Enter (write a note, open a page), space held (pan, the canvas's own layer). The hints under the
  board, the bar's and menus' kbd read the scope. Paste: files become pictures, text a note. The
  palette offers *a note*, *a page*, *talk to the board…* and *fit the board* under *on the
  board*, with their keys. P picks the pen up (`draw`); the pen's own keys are the `board.pen` scope
  (P pen, M marker, H highlighter, E eraser, [ thinner, ] thicker), heard only while it is held.
  The list's: alt+1 shows or folds it (`list`), F2 names the picture or group selected (`rename`).
  The chat's: alt+2 shows or hides it (`chat`), heard while typing in its box too, so it closes
  what it opened.

- **The board's chat** (the dock's button, alt+2, the palette's *talk to the board…* and the
  empty board's filled button; the experimental feature `board-chat`, settings › features › parts
  of a place; board chat placement canvas 2026-11-07, A1 + B1, then the from-the-bottom canvas
  https://claude.ai/artifact/3MoJX78Hkb1xvJeU7BR3uk, C2 + D2): a sheet (`Drawer side="bottom"`,
  720 px wide) centred over the canvas' foot with the board live beside it. Since the board
  canvas of 2026-11-14 (https://claude.ai/artifact/SxSWPBxrcXxXhZDgDjfxLG, G1) the dock stays at
  the canvas' foot and the sheet stands above it, reaching up to the canvas' head, so a long
  conversation has the height the window has; its top edge is a grip (`chat_height.tsx`,
  `ChatGrip`: drag to make it shorter, double-click for the full height again; the pref
  `board.chat.height`, every game; never under 260 px). `.bd-chat-up` on the holder still says
  the chat is open. The dock keeps 480 px of the canvas' width free (600 before), so its adds
  stay in one row at 1456 px. A
  press on the canvas does not close it (`pressAway={false}`): what is selected there is what
  the model reads. Pinned by the pin in its head (`PinButton`), it is a band under the canvas
  (`Drawer docked` in `.bd-main`, 260 px at once, fading in: the head one row, the log at the left, the
  compose row at the right, the list keeping its height). The pin is kept for every game (pref
  `board.chat.pinned`); the sheet is closed on each visit, as the history rail's drawer is. ×
  closes the sheet and unpins the band. The sheet opens upwards from its own foot, a short rise and a fade (`chat-rise`; `chat-sink` going), never over the dock. Opening the sheet puts the focus in its line. The chat is
  read each time it shows; closed mid-turn and opened again it still takes the turn's answer, also
  when another board or another place was opened meanwhile (its calls and its stop are there again), and
  the unsent line and its *web* chip are kept through a close or a pin. The person writes a line
  (Enter sends, shift+Enter a new line); the writer's model (settings › LLM) reads the
  board and changes it with the agent tools (`docs/spec/agent-tools.md`), a row per call as it is
  made (a tick, a spinner while it runs, an eye for a read such as looking at a picture,
  reading its colours or listing the game's pictures, red with the why when the tool
  refused, which the model reads too); each change lands ringed, one undo. Pointing at a row rings
  its thing, as moving the focus onto it does. What is selected is what the model reads as "this" (chips over the line, *none*).
  The model finds the game's renders and kept pictures itself (`list_pictures`: ids, names,
  kept or not, the start of each prompt), so *put her kept render beside her notes* needs no id from the person.
  It finds the catalog's characters the same way (`list_characters`: each one's portrait, references and
  sheets by library id), so *put Fox's references on the board* needs none either.
  The model's words are drawn as markdown (`lib/markdown.tsx`), the person's as typed.
  *stop after this change* ends a turn; a turn makes at most 12 calls, 24 with the web. A page that closes (or
  reloads) mid-turn cancels it, the model's request too: what it did is kept, marked stopped. The head holds *ask first*
  (kept per board) and *clear…*, which asks first (a `RemoveDialog`: the messages go, the board
  stays). While a turn runs or a change of the chat is on its way (ask first, the model, clear,
  apply, discard) those controls wait. A line refused before its turn began (no search key, no
  usable model) goes back into the field. The model and *ask first* changed while a proposal waits
  leave its ticks as they are. With *ask first* on, a turn proposes: its changes are drawn on the
  canvas faint and dashed (`.proposed`, not to be touched) and listed as ticked rows; unticking
  one unticks those that need it, *apply N changes* sends the ticked ones, each its own undo,
  *discard* none; a new turn discards a proposal still waiting. A change the board refuses stops
  the apply there: what was sent before it stays applied (out of the list, in `applied`), the rest
  waits, and the chat is read again under the error. While one waits, *apply* is the
  drawer's filled button and *send* drops to tonal. While a turn runs, nothing else changes the
  chat: *clear*, *ask first*, the model, *apply* and *discard* are refused with `board.chat.busy`
  (the turn writes back the chat it started from). An empty chat offers a few lines to
  start from (one that ends in … fills the line for the person to finish: *a few notes and a
  palette for a game about …*); a model that cannot call tools writes its calls
  as JSON instead (`docs/spec/agent-tools.md`), and its turn says so in a hint under it. An unpinned
  chat hides while a page's or a swatch's sheet is open and comes back after; a pinned band stays.
  The compose row's chip (`chat_model.tsx`, a `SelectBox` chip) picks the model this chat asks,
  kept per board: *the settings' model* first, then the models of each provider that works
  and answers, grouped by provider (`GET /llm/models` asks only the working ones: the
  settings' provider or one with a stored key, whose connection test in settings › LLM passed
  at the URL it is asked at now, `llm_tested`: their listing, what settings.json knows, the
  settings' model; one whose listing failed is left out, not greyed), each saying whether it
  *calls tools* or *writes its calls*; the last row asks the providers again. With one model in all the chip
  is not drawn; with no provider tested it is, saying so in one row that cannot be picked. A
  turn answered by another model than the chat's now names it under it.
  Beside it, while the experimental feature `web-search` is on (off by default; settings ›
  features, under the chat), the *web* chip (`chat_web.tsx`, a `Chip` with a globe, and the
  experimental flask in its corner as the dock's chat button has, its tip ending *· experimental*; whether it is
  offered is `chat_reach.ts`'s registry; it stays on until it is turned off, send after send, and
  is remembered for every game, pref `board.chat.web`): a line sent while it is on may search the web (`web_search`) and
  read a page found or named in the line (`web_read`), through the provider chosen in settings
  (`search_provider`: Tavily, or a smidja-search service). Such a turn is proposed whatever *ask first* says; its
  search is a row (*search the web for "…"*, its small line *N results · tavily*), the pages it
  found are links under the model's words (`.bd-chat-sources`, title and host, opening in a new
  tab), and once applied or discarded its foot says *searched the web, so its changes were
  proposed*. Without a key for a provider that cannot be asked without one (Tavily's, *Tavily
  key* in settings › web search; smidja-search takes its key only when the service asks for one)
  the line is refused (`board.chat.no_search_key`, naming the
  provider), as it is without smidja-search's address (`board.chat.no_search_address`); a search
  or read that fails is a red row the model reads (`web.search_*`, `web.read_failed`,
  `web.page_not_read`).
- **Could not read**: when the game's boards, or the board opened, cannot be read, the place is a
  `CouldNotLoad` (*the boards could not be read* / *the board could not be read*, the reason and
  *try again*, which asks again) (desktop look canvas 2026-12-04, A4).

## State
- `boards.json` (`projectdir.STATE["boards"]`, `board.Boards`): `boards` (`{id, name}` in order),
  `active` and `removed` (`{id, name, removed_at}`, newest first, at most 8; an older one's file is
  deleted). Board `1` (named *ideas*) is `board.json` at the top of the state folder, as before there
  were several, so an old game opens on it unchanged; any other is `boards/<id>.json`. Ids are never
  handed out twice. A board is opened afresh when switched to: its own undo and its own view (the
  first board's pref `board.view`, another's `board.view.<id>`).
- **Chats** (`features/core/board_chat.py`, `Chats`): `.asset-workbench/chats/<board id>.json`,
  `{ask_first, model?, messages}` (`model`: `{provider, id}`, none for the settings' model), the last 200 messages. A message is the person's (`role: you`, `text`,
  `reads`, `at`) or the model's (`role: model`, `model?` (the chat's choice that answered), `text`, `calls`: `{id, tool, args, status:
  done|refused, result?, error?}`, `stopped?`, `limited?`, `error?`, `web?` (the line could search), `proposal?`: `{state:
  waiting|applied|discarded, changes: [{call, board, ops, needs}], applied, skipped, ignored}`; a
  waiting one's `applied` names what a failed apply had sent). Only the
  server writes it, one turn at a time per board, and nothing else while a turn runs. The model reads the last 40 messages' words.
- **What a model does** (`services/model_service.py`): settings.json's `llm_models`
  (`{provider: {model: {label?, tools?}}}`). A model that refused tools is written there as
  `tools: "no"`, so its next turn writes its calls at once, without a refused request; a person
  may set `"yes"` or `"no"` by hand, and a call never overwrites it.
- **Which providers work** (`services/model_service.py`, `is_working`): settings.json's
  `llm_tested` (`{connection id: {ok, at, model, base_url}}`, a provider's record its saved
  connection's: the one in use when it is that provider's, else the first), written by settings › LLM's *test*
  after an attempt (`services/llm_service.py`); a provider is offered to the chat when it is
  configured and its last test passed at the URL it is asked at now. Removing its key forgets it.
- **The chat's pin** (pref `board.chat.pinned`, every game): whether the chat is a band under
  the canvas; whether its sheet is open is not kept.
- **Animate** (pref `board.animate`, every game): whether what is live on a board plays.
- **Knobs** (settings › behaviour, `lib/knobs.ts`, the `board` scope declared in
  `board_keys.ts`): what a double-click on the plane adds (a note, a page or nothing), a new note's
  and a new page's size, and the pause before the board is written; the zoom buttons' step is
  the `canvas` scope's.
- Each board (`board.Board`): `items`
  (`picture`, `note`, `swatch`, `ink`, `group`; position and size in board units, `group` the id of the
  group holding it) and `edges` (`from`, `to`, `label`, `loose`, `note`; a blank note is left out). The server cleans what it is given
  (`board.clean`): unknown kinds, a group that does not exist, relations to nothing, to themselves or
  repeated in one direction are dropped; colours are lowercased hex. A swatch's `names` (40
  characters each) stand at their colours' places and go with them when a colour is dropped; they
  are kept only when one is named. A drawing (`ink`) keeps `vw`, `vh` (the box its points are in,
  an SVG viewBox; a resize changes `w`, `h` only) and `vector`, the ref of its strokes.
- **Drawings' strokes** are vector files of their own (`vectors.py`,
  `.asset-workbench/vectors/<16 hex>.json`): `{format: "smidja vector", version: 1, vw, vh,
  strokes}`, each stroke `{pen: pen|marker|highlighter, colour, size (1-64), points: [x, y, …] to a
  tenth, pressure?}`. The ref is the first 16 hex of the sha256 of the canonical JSON, so the same
  drawing is one file and a file never changes: a changed drawing is a new one, which an undo
  step's, a copy's or a removed board's ref still loads. The cleaner drops a stroke with an
  unknown pen, a bad colour, an odd count or more than 4000 numbers, keeps `pressure` only with one
  value per point and keeps 500 strokes; a vector with no stroke or past 400 000 numbers is
  refused (`vector.invalid`). The page (`lib/vectors.ts`; `readBoard` / `saveBoard` in `ink_model.ts`)
  loads every drawing's vector before it shows a board (a board whose vector will not load is not
  shown, so never saved without it) and, saving, stores only strokes it has not stored, so a board
  rewritten after each change carries refs, not points. Strokes sent inline (an older page, a board
  zip, a board.json from before) are stored when the board is written or read, past the board's
  400 000 inline numbers (`MAX_INK_NUMBERS`) a drawing left out; a drawing whose vector is gone is
  left out with its relations. A vector no board, removed or not, names waits for the disk place's
  `board-vectors` rule (way-back). Any item may carry `made`
  (at most 12, newest last): `{kind: character|prompts|palette, label, ref?, tab?}`; the board does
  not check that what a link points at is still there.
- Pictures: a library entry is referenced (`source: {kind: "library", ref}`), never copied; a render
  or an upload is copied into `.asset-workbench/board/<12 hex>.<ext>` (`source.kind: "board"`). A
  library source that moves carries two more fields, kept for `kind: "library"` only: `media`
  (`"animation"` for an animation file, `"sheet"` for a sheet) and, for a sheet, `anim` (the name
  of the one of its animations it shows, at most 64 characters; left out, its first). The
  cleaner (`board.py`, `_moving`) keeps them when they are those and drops anything else (another
  `media`, an `anim` without `media: "sheet"`, a longer or empty name), so a picture with no
  `media` is as it always was. The board does not check that the entry is a sheet or an
  animation, nor that the sheet has the animation: a link is never checked, and the page draws
  a still picture when the entry plays nothing. A model reads what it is in the picture's line
  (`picture p3: "Ember idle" (animation)`, `(sheet)`, `(sheet, animation idle)`). In a board
  zip a moving picture is its file (the sheet's picture, the gif), and comes back a still one.
  A sound is `{kind: "sound", source: {kind: "library", ref}, name}`: the cleaner keeps a
  library ref (64 characters) and the name, and drops a sound whose source is anything else (a
  sound is never a file of the board's own). The track is not checked; one gone from the
  library is a card that plays nothing. A library entry a sound points at counts as on a board
  (`Boards.library_refs`), as a picture's does. A model reads `sound s2: "footsteps on leaves"`.
  A character's card is `{kind: "character", ref, name}`: `ref` the catalog character's id (64
  characters) and `name` its name as the page last saw it (120). The board is base code and
  knows no catalog: the cleaner keeps the two and checks neither, so a card whose character is
  gone stays, and the page says so. A model reads `character c3: "Ember" (catalog 12)`. A
  picture keeps the file name it came with as `file` (`fox girl.PNG`: its last part, without what no
  file name may hold; a pasted screenshot's is the browser's, `image.png`), apart from its `name`,
  which the board renames; one put on the board before there was `file` has none. A
  picture taken off a board stays on disk, so undo brings it back (the folder is shared by the
  boards; a picture is unused only when no board, removed or not, names it); the disk place's
  `board-pictures` rule (way-back) offers it ([disk](disk.md)). A board picture made into a
  character is copied into the project's `references/` first and kept in the library from there,
  so the board's pruning never takes a library picture away.
- Only the server writes a board's file (`docs/spec/sync.md`). The page sends what it changed as
  operations (`PATCH /board/boards/{id}.json`: `set`, `put`, `drop`, `order`), a moment after the
  last change (the `save_after` knob) and on leaving; the file holds `rev`, which rises with each
  change. Another window, a script or an agent changes a board the same way, and the page hears it
  on `/sync/stream`: it lands as one undo step, its things ringed a moment (`.bd-item.changed`),
  with a keyed info toast *N things changed elsewhere* · *undo*, whose count rises while a burst
  goes on (2 s). What this page puts on a board it does not show (a send, a late describe) is heard the
  same way by the board opened again meanwhile. While the server does not answer, the head says *offline · kept, retrying*
  (`.bd-saved.offline`), a warn toast offers *retry now* after 3 s, and every change not
  sent yet is kept in localStorage for a reload. After a change the server refused, an export says it
  was not exported and why. A board removed in another window gives way to the active one with a
  warn toast *bring it back*; a tab added or renamed there shows here. Undo is the page's own (100
  steps, not kept across reloads); a name or a relation's words typed in one go are one step. The view (offset and zoom) is a preference per board, `board.view` for the first and
  `board.view.<id>` for another.

## Export
A board leaves as one zip, downloaded (`exports/board/`, `GET /board/boards/{id}/export?format=`;
packed by `workbench_export.zip_files`), in one of the formats below, each a module of its own.
**The export dialog** (*export the board*, `BoardExportDialog` in
`panels/board/export_dialog.tsx`) is opened by the head's *export…* for the board shown and by
a tab's menu for that tab's board. It says what leaves before anything is written: the board's
name and, for the board shown, how many things, groups, relations and pictures it holds
(`leavesLine`, `board_model.ts`); of another tab's board the page knows only how many things.
Under it the format is chosen as chips (`ChipGroup`, captioned *format* as every export dialog's
engine or format is), with one hint for the chosen one on what the file holds (desktop look canvas
2026-12-04, G): *a board file* (`.smidjaboard`, chosen at first), *a board zip* (`.zip`),
*markdown* (`.zip`); the extension shows in the file's name in the foot. A `rows` dialog: the row
*board* (its name and what leaves), the row *format* (the chips, the hint under its word). The footer has the file's name at its left
(`exportFile`: the board's name with anything but letters, digits, `.`, `-` and `_` made `_`,
then the format's ending), *cancel* and the filled *export*, which closes the dialog, keeps
this board's unsent change first, downloads the file and says so in a toast (*exported ideas
as ideas-markdown.zip*). The dialog exports one whole board: not a selection, not every board
at once, not a picture of it.
- **smidjaboard** (`<name>.smidjaboard`, *a board file*) and **board** (`<name>.zip`): the
  same zip under two names, the board file being the one a person keeps. `board.json` (`format:
  "asset-workbench board"`, `version: 1`, its name, items and edges as kept) and `pictures/`, each
  picture's source pointing at its file there (`{kind: "file", ref: "pictures/fox girl.png"}`). A
  picture is named by its `file`'s stem (else its name, slugged) with the extension of the file
  kept, which is what its bytes are; names alike but for case get ` (2)`, ` (3)`. Library pictures
  are copied in too, so the zip stands on its own. `file` is an added field, so `version` stays 1
  and an older workbench reads the zip, leaving it out. *from a board file…* brings either back (`POST /board/boards/import`): a new board, made the
  active one, named as it was (`ideas 2` when taken); its pictures become board pictures; a picture
  not in the zip, outside `pictures/` or no picture is left out; anything else goes through
  `board.clean`. The file is checked as `uploads.BOARD_FILES` takes it (ADR 0002): a zip, whatever
  its name says, up to 200 MB, and by what it says it unpacks to: 400 MB in all, 32 MB of
  `board.json` (`board.import.too_large`). A picture many items show is kept once, the items past
  what a board holds are left, and a game with no room for a board refuses it before a picture is
  kept (`board.limit_reached`). Anything else is refused
  (`board.import.not_zip`), and so is a zip with no `board.json` of this format
  (`board.import.no_board`).
  A sound stays what it is in `board.json`, a pointer at its library track: no audio is put in
  the zip, so brought back beside the same library it plays, and elsewhere it is a card that
  plays nothing. In the markdown it is a line, `Sound: <name>`.
  A character's card stays its pointer too (`ref`, `name`): nothing of the character is in the
  zip; in the markdown it is a line, `Character: <name>`.
- **markdown** (`<name>-markdown.zip`): `board.md`, to read anywhere: the title, the things in no
  group in reading order (top to bottom, then left to right), then a `##` section per group, then
  `## Relations` (`- A — label → B`, *(loose)*, the note quoted under it). Notes as written,
  pictures as `![name](pictures/…)`, swatches as `` Colours: `#hex` name, `#hex` ``, a drawing as
  `![drawing](pictures/ink-<id>.svg)`, written there as polylines at its board size (`ink_svg`,
  highlighters under, at 35%). And `pictures/`.
- A picture whose file is gone is left out of both. SVG was not built: it would draw markdown and
  the layout a second time on the server, for little over these two.
- **A new format** (PureRef, JSON Canvas, an engine's resource…) is a module in `exports/board/`
  with one function marked `@board_format("name", suffix=…, extension=…)` (`formats.py`) that takes the board,
  its name and `picture_of` and answers a `workbench_export.FileSet` (`formats.pictures` gathers
  the pictures and what is held back); `exports/board/__init__.py` imports it, and its name goes in
  the route's `format` enum (`test_board_export.py` fails until they agree). The page's export
  dialog lists each format by hand (`FORMATS` in `export_dialog.tsx`, the file's ending in
  `FILE_OF`, `board_others.ts`).

## Routes
Each is asked under the game's prefix, `/games/<id>/…` (ADR 0009, [shell](shell.md)); there
`/sync/stream` tells that game's events only ([sync](../sync.md)).
`features/core/routes/board.py`: `GET /board/boards` (`{active, boards: [{id, name, things}], removed}`),
`POST /board/boards` (`{name?, copy_of?}`), `PUT /board/boards/active`, `PATCH` / `DELETE
/board/boards/{id}`, `POST /board/boards/{id}/bring-back`, `POST /board/boards/import` (`{name, data}`, a board file or zip as base64)
(each answers the list), `GET /board/boards/{id}/export?format=smidjaboard|board|markdown` (a zip), `GET` / `PUT
/board/boards/{id}.json` (one board with its `rev`, `epoch`, `scope`; `PUT` replaces it whole, for
imports), `PATCH /board/boards/{id}.json` (`{v, client, seq, ops}` → the board kept, `rev`,
`ignored`, `repeated`; `sync.*` codes), `GET /sync/stream` (`features/core/routes/sync.py`, server-sent
events: `hello`, `reset`, `doc`, `list`), `GET` / `PUT /board/board.json`
(the active board), `POST /board/picture` (`{source, w, h, name, file}` for one of `render_id`,
`library_id`, `upload`), `GET /board/picture/{name}`, `POST /vectors` (`{vw, vh, strokes}` → `{ref}`),
`GET /vectors/{ref}` (`features/core/routes/vectors.py`, cached for good), `GET` / `POST` / `DELETE
/board/boards/{id}/chat` (the chat; a turn `{text, reads, web?}`, watched through `X-Progress-Id`, its calls the job's
items; clear), `PUT …/chat/ask-first` (`{on}`), `PUT …/chat/model` (`{model: {provider, id} | null}`,
`board.chat.provider_unknown`), `GET /llm/models` (working providers only, set up and tested; `?refresh=true` asks again;
`llm.models_unlisted` per provider),  `POST …/chat/apply` (`{keep}`), `DELETE …/chat/proposal`
(`board.chat.busy`, `board.chat.no_proposal`, `board.chat.needs`, `board.chat.no_search_key`; a kept model message says `written` when its calls were written). Making uses routes that were there:
`POST /prompts/describe` (`board`: a board picture's file name), `POST /catalog/characters/from-images`
(`board_pictures`), `POST /generate/tabs`, `PUT /generate/tabs/active`, `POST /prompts/generate`,
`POST /prompts/save`. A moving picture asks the catalog's `GET /catalog/played?entry_id=&animation=`
(`features/catalog/played.py`; [catalog](catalog.md)) what its library entry plays: `{kind, frames,
animations, animation, draw, made_on?}`, a sheet's `draw` the frames of the animation asked for
(its first when that one is not named or is gone), `made_on` the frame set and project it was
saved from. Contract: `schemas/workbench-api/schema/` (`paths/board@*.yaml`,
`components/schemas/board.yaml`).

## Code map
- `board.py` (clean, `Board` over `docsync.STORE` with its `Shape`, the `@kind` records),
  `docsync.py` (the process's `DocStore` and `ChangeBus`; `libs/workbench-sync`), `vectors.py` (`Vectors`: put, get, unused;
  the stroke cleaner), `exports/board/` (`formats.py`: the
  `@board_format` registry; `board_zip.py`: `board`, `read_board_zip`; `markdown.py`: `to_markdown`), `studio.py` (`studio.boards`, `studio.vectors`), `features/core/prune.py` (`board-pictures`, `board-vectors`),
  `features/core/board_chat.py` (the chat:
  `Chats`, a turn's rows, the proposal; its words `model_prompts/board/board.chat.*`; the turn, the
  registry and the log are `libs/workbench-agent`'s; `Speaker`, the model a turn asks),
  `services/model_service.py` (each provider's models over `libs/workbench-llm`'s `ModelRegistry`),
  `features/core/board_tools/`
  (the agent tools, `docs/spec/agent-tools.md`), `services/saves.py` (`library_files`).
- `static/panels/board/` (TypeScript; the rest of the page imports only `board.js`, compiled from
  `board.tsx`): `board.tsx` (`BoardPlace` holds the list and shows the active board in a
  `BoardEditor` keyed by its id, which wires the hooks below to the parts), `board_parts.tsx` (the
  head, the empty board, the key hints, the menus and dialogs), `board_state.ts` (`useBoardState`,
  everything the editor holds), `board_doc.ts` (the document and its undo; the selection), `board_sync.ts`
  (`useBoardSync` over `lib/sync/`'s `SyncedDoc`: the outside change's ring and toast, the offline
  toast; `useFollowedList`, the list as other windows change it), `board_view.ts`
  (the view, fit, zoom), `board_edits.ts` (add, upload, group, relate, remove, move into),
  `board_pen.ts` (the pen held), `board_making.ts` (make…), `board_others.ts`
  (the other boards: tabs' doings, move / copy and its undo, export, bring back),
  `export_dialog.tsx` (`BoardExportDialog`: what leaves and the format),
  `board_menus.ts` (the right-click menus' entries), `board_actions.ts` (what the bar, the menus and
  the list's rows do), `board_keys.ts` (the knobs, the `board` and `board.pen` keys, the palette's
  commands, paste), `board_model.ts` (pure changes to a board: regroup, patch, front / back, what
  leaves with an export, the prompts that wait), `handoff.tsx` (`BoardHandoff`, the dashed button
  at the foot, and `handoffOf`, which of its three it is), `selection_bar.tsx` (`SelectionBar`, the bar over the selection; `Relations`, the
  corner list), `ink.tsx` (`Ink`, `PenBar`) with `ink_model.ts` (`readBoard`, `changeBoard`, `boardWire`, `BOARD_SHAPE`,
  `putStroke`, `erase`, `thin`), `shelf.tsx` (`BoardShelf`, what is kept, put on by a click or a drag) with
  `use_board_shelf.ts`, `page.tsx`
  (`PageCard`, `PageEditor`) with `page_text.ts` (the markdown edits), `page_tone.tsx` (the toned
  layer) and `page_tools.tsx` (the markdown row), `swatch.tsx` (`SwatchSheet`) with
  `swatch_model.ts` (the add menu, `boardColours`), `dock.tsx` (`BoardDock`, `AddButtons`),
  `live.tsx` (what is live on a board: `useBoardLive`, the one clock and its switch `LiveSwitch`,
  `LiveProvider`; `MovingPicture` and `MovingBar`, a picture that moves; `usePlayed`, what its
  entry plays; `useSeen`, whether a thing is in the window),
  `sound.tsx` (a sound's card and bar, over the shared `TrackLine`),
  `character.tsx` (a character's card and its bar; `CastProvider`), `character_pick.tsx`
  (`CastShelf`, the shelf's characters) with
  `cast.ts` (the catalog as the board reads it: `useBoardCast`, the names and the links kept
  true, `useCastNames` and `useCastLinks`, `reelOf`, `partRefs` and `laidOut`, `readingsOf`;
  what a slot plays is `shared/catalog_slots.ts`, shared with the catalog),
  `list.tsx` (`BoardList`, the list of what the board holds), `boards.tsx` (`BoardTabs`,
  `SendDialog`, `carried`, `parcel`), `canvas.tsx` (`BoardCanvas`) with `canvas_pointer.ts` (presses,
  drags, lets-go), `canvas_edges.tsx` (the relations drawn), `catalog_ties.tsx` (the catalog's
  ties between cards, a read-only layer: `useCatalogTies`, `CatalogTieLines`, `CatalogTieLabels`),
  `board_catalog_save.tsx` (`CatalogSave`, a relation's *save to the catalog as ▾*; the kinds and
  their lines are `shared/relation_kinds.ts`); the minimap, the relate dot, its ghost line and the
  selecting box are drawn by shared parts the catalog's relations map draws too
  (`shared/minimap.tsx` `Minimap`, `shared/plane_parts.tsx` `RelateDot`, `GhostLine`, `DragBox`;
  the box's and a hit's arithmetic `shared/plane_geometry.ts`),
  `kinds.tsx` (`KINDS`: what each kind is, see *Kinds*) with `kind_parts.tsx` (each kind's body,
  bar and thumb), `model.ts` (the board's types, geometry, relation suggestions, colours of a
  picture), `making.ts` (scope, what the writer reads), `make.tsx` (`CatalogDialog`, the palette
  hand-over, describe), `prompts_dialog.tsx` (`PromptsDialog`),
  `chat.tsx` (`ChatPanel`) with `use_board_chat.ts` (`useBoardChat`, `proposedOf`, the
  ticks), `chat_words.ts` (a call's row words, from its tool's `says` through `lib/agent_tools.ts`;
  a search's count and the pages found), `chat_web.tsx` (the *web* chip, the sources) and
  `chat_reach.ts` (what a line may reach, filtered by feature), `chat_entry.ts` (the chat's entry, filtered by feature),
  `lib/markdown.tsx`, `lib/view.ts` (`useWheelZoom`, the wheel at the pointer).
- Tests: `tests/core/test_board.py`, `tests/core/test_board_chat.py`, `tests/core/test_web_search.py`,
  `tests/core/test_board_tools.py`, `tests/export/test_board_export.py`,
  `tests/e2e/core/test_board_place.py`, `tests/e2e/core/test_board_drawing.py`,
  `tests/e2e/core/test_board_live.py` (moving pictures, the switch, the dialog, the bar),
  `tests/e2e/core/test_board_sound.py` (a sound put on, named and played; the shelf's pictures offer no track),
  `tests/e2e/core/test_board_character.py` (a card put on from the shelf's tiles, its reel playing, its parts laid out; the catalog's link kept; a renamed and a gone character; the shelf's search and its mark of who is on the board),
  `tests/e2e/core/test_board_catalog_ties.py` (the catalog's tie between two cards, kept out of the board; a relation saved to the catalog; none offered off two cards),
  `tests/e2e/core/test_board_sync.py` (changes from elsewhere, offline), `tests/ui/unit/{sync_ops,synced_doc,ink_model}.test.ts` (parity, what is sent and when, strokes thinned and erased) (the list: `test_the_list_beside_the_board_holds_everything_on_it` in `test_board_place.py`) (`BOARD_SHOTS=<folder>`
  writes screenshots).

## Kinds
An item's kind is one entry in `KINDS` (`panels/board/kinds.tsx`) and one `@kind` record in
`board.py`: what it keeps (the cleaner), `name_of` (as the page's `nameOf` says it), its `line` for
a model (the board chat and the agent tools), its `markdown` block, and whether it is `pictured` (a
file the zip and the exports carry) or a `container`. Outside these two, only code about one
kind alone (a drawing's strokes, a character's card, a swatch's colours) asks what kind a thing is; `tests/core/test_board_kinds.py` holds that both know the same kinds. The entry holds what the place
needs of it: its flags (`container`: holds things and is drawn behind them, a group; `named`;
`nameFixed`, its name is not the board's to change, a character's card; `plays(item)`, whether it plays on the board's clock, so the head's *animate* is drawn;
`writes`; `opens`, changed in a sheet of its own, a swatch; `draws`, drawn into with the pen, a drawing; `keepsShape`; `tall(item)`, how high it is when its height is its content's, a character's card: its `h` follows and its handle changes its width only; `reads`, what make… takes from it; `readsAs(item)`, the things make… reads in its place, a character's card), `create`, `nameOf`, the `Body` drawn in
its frame, its `bar`, its own `menu` entries and `act`, and its `adds` (in the dock, the empty board
and the board's menu, each with its `icon`). The board's own verbs (move, copy, group, relate, remove, bring to front) are the same for
every kind. Relations are not kinds: a relation is `{from, to, label, loose}` between any two
items. `test_board.py` fails when the server's kinds, the page's and the schema's enum disagree.

## Decisions and open

- Its words are in the page's language (`lib/locales/cs/board.js`). What a thing made keeps the
  label it was given (`10 prompts · tab 2`, `character Ember`): it is saved in the board and read
  back for its count, so it stays English; so do the relation suggestions, which become the
  board's own words once picked.
- 2026-10-25, idea board canvas (https://claude.ai/artifact/8JrGvQe8wsNAQjRyfEwaoS): R2 (board first
  on the rail, the flow marked) + A (free canvas) + N (markdown notes and pages) + E (relations) + M
  (make…) + V (vary) picked. Built in steps:
  1. the board itself — built;
  2. M, *make…*: a character, prompts into a generate tab, a palette for generate, describe the
     pictures, made-from chips, "start from a sentence" — built. Left out of M as drawn: *recipe
     batch…*, *music prompt…* (prompts… into a tab on a music pipeline writes those) and *level
     from this…*; *mix* is canvas X, not picked;
  3. V, vary: drafts around a picture, keep, promote — open.
- A generate tab has no name, so a made link says its number (tab 2), not the group's name.
- 2026-10-26, multiple boards canvas (https://claude.ai/artifact/XbwTasQDdPNQ722rTsFULE): separate
  boards (not nested boards, not one board with a group navigator); B (the switcher after the title)
  over A (a tab strip) and C (a boards column), with D (move / copy), E (new, from a sentence,
  duplicate, bring back) and F (remove, brought back) — built. Each board is self-contained:
  relations, `[[links]]` and `made` never cross boards. The hand-off speaks for the board shown.
  The toast after a move has *undo* only (a toast holds one action), not the drawn *open it*.
- 2026-10-26, later: A (tabs) replaces B, so the board reads like generate. The strip is one
  `TabStrip` for both; a board tab, unlike a generate tab, is named by hand, and its × removes
  (asked first) rather than closes.
- 2026-10-26, board add canvas (https://claude.ai/artifact/8p5cy2sfLuNGoKjdeqoWbc): *+ add* sat
  alone on a second head line and was drawn unlike *+ new board ▾* above it. D (a dock at the
  canvas' foot, the zoom in it) picked over A (a tool rail on the left edge), B (*+ add ▾* on the
  title line) and C (a split *+ note | ▾*). A click puts a thing in the middle of the view; dragging
  from the dock to a point is not built.
- Kept per game in JSON files, not the catalog: a board is a sketch, its pictures are references,
  and it needs no migration. `[[links]]` name things on the board only; linking to catalog things
  is open.
- 2026-10-26: the four kinds became one registry (`board/kinds.js`, `@kind`), so a new kind (vary's
  drafts, a character card) is one entry rather than a branch in every file. Nothing the person
  sees changed, nor did `board.json` or the schema.
- 2026-11-07, generic architecture canvas (https://claude.ai/artifact/5xShYXhp7TXuAKN13ffuLB), D3A:
  the server's `@kind` cleaner grew into a record (name, model line, markdown, pictured), so the
  board chat, the markdown export and the zip stopped testing kinds. A model now reads a thing by
  the page's name for it (a swatch is "2 colours", an unnamed picture "picture").
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): the empty board is the shared `EmptyState` (its icon, the question, the two
  lines, the adds), no dashed box of its own; it waits with *reading the boards…* and *reading the
  board…*.
- 2026-10-27, board page canvas (https://claude.ai/artifact/KSRZqhnn3v2a1uiAkQsjWF): a page added
  from the dock was a 520×420 card with an empty mono textarea beside an empty preview. P1 (a
  document card: head, fading excerpt, counts) picked over P2 (the whole page readable, a new head);
  E1 (a wide drawer, hints only) over E1 with a toolbar, E2 (a large dialog) and E3 (a page view
  with an outline), so the board stays beside the page and `[[links]]` can be followed. The same
  commit fixed the double-click: the stage captures the pointer at a press, so the browser aimed
  every double-click at the stage and a double-click on a thing added a note instead of opening it;
  the stage now looks up what is under the pointer (`elementFromPoint`) and dispatches from one
  place.
- 2026-10-27, page editor canvas (https://claude.ai/artifact/2BKdNkRvQ7ZVWji5Mz68L5): E1 as built
  read cheap (a dashed title field and the title typed again as `# …`, a band for the views, a
  clipped blue box round the textarea, a mono foot of syntax and a second close, raw marks as heavy
  as the words). A (the same drawer cleaned: title as head, icon views, a row of marks, a toned
  well) picked over B (one live page, rendered but for the caret's line; a new editor) and C (write
  or read with a margin of outline, to-dos and the things it names).
- 2026-10-27, sentence dialog canvas (https://claude.ai/artifact/4J3pTynLooEuejGunMBUvB): the
  writer's notes and palette landed all at once. B (one view: the line stays, what the writer wrote
  is listed under it, ticked) picked over A (two steps) and C (drafts on the board). Built like the
  other make dialogs: the line is the `cat-notes` textarea, the list one panel of `Check` rows, the
  foot cancel · *write again* (tonal) · the filled yes, which is *write notes* until something is
  written. Rows are not rewritten in the dialog (R2): a note is editable on the board the moment it
  lands. Each colour toggles (P2), since the palette is usually a colour or two off.
- 2026-10-27, sentence context canvas (https://claude.ai/artifact/Gq4ob6dACQZ79JcNpzSDW9): the writer read only
  the line, though the dialog is reached from a full board too. B (the selection, and pick on the board with the
  dialog folded to a bar) picked over A (a tick per kind for the whole board), C (a folded tree of the board's
  things) and D (`[[` in the line makes chips). R1 (*add to it* / *fill what is missing*) and R2 (the board's colours
  shown beside the new ones) were not taken; the writer always builds on what it reads, and the server drops the
  board's colours from its palette. Ticking uses the canvas's own selection drawing (`ticking` prop), so no second
  ring or badge is drawn; dragging is off while ticking so a click never moves what it ticks.
- 2026-10-27, the user: the page drawer should rise from the bottom, as more natural for a
  document, and open to be written rather than on the remembered view (it opened side by side). Later the
  same day: it did not slide smoothly. The textarea's focus on opening scrolled the board's
  holder to it (312px) mid-rise; it is focused with `preventScroll`, and a scrimmed `Drawer`
  slides out when it closes itself. No `will-change: transform` on the sheet: like the bar's
  transform, it would place the `ColorBox` list from the sheet.
  The bar's transform that misplaced a swatch's picker was removed at the same time.
- 2026-10-27, board palette canvas (https://claude.ai/artifact/UhfkYd4r13ewAUimLTiTCX): changing a
  swatch was one `ColorBox` per colour on the bar, + copying the last and *take the last off*. C (a
  row per colour with a name) picked, as a sheet from the bottom so it opens as a page does, over A
  (edit on the swatch), B (the bar as the editor) and E (big chips and a set-in picker in the
  sheet). A page's colour: P2 (# at the caret) over P1 (a list behind the row's colour button);
  the button stays, with the board's colours beside its picker. +: D3 (a menu: new, from a
  picture, shades) over D1 (copy the last) and D2 (new, picker open), whose new colour is D3's
  first entry. Names reach the writer (*Palette: coat #c84b2c, …*) and the markdown export;
  generate's palette stays hexes, since whether Qwen follows names is untested.
- 2026-10-29, drawer consistency: the page's sheet spanned the board's whole width, unlike the
  swatch's centred one; it is centred the same way (by its margins, no transform), min(820px,
  100% - 32px) wide, as tall as before. Opening a swatch keeps it above the most its sheet can
  take (60% of the board, at most 520px).
- 2026-10-29, board drawing canvas (https://claude.ai/artifact/4hpN6EwL2RuUgRczx4c9aG): free drawing
  with the mouse or a touchpad. Storage was settled first: a kind of its own (`ink`), one per pen
  session, its strokes as vectors inside board.json, over a PNG (never erased or recoloured
  again) or a file per drawing (undo, copy, the zip and pruning would each learn a second file;
  worth it only if the caps bite). The user was unsure a drawing board fits the board at all, so it
  is a tool, not a mode of the place: B (*draw* in the dock, the dock becoming the pen's bar)
  picked over A and C (a tool rail on the left or right edge), with D (a drawing is a thing: its
  bar, its menu, the eraser) and S (how it is saved). The canvas's quick colour chips are the
  `ColorBox`'s board colours instead; its menu's *make it a picture…* was not built (make… reads
  nothing of a drawing).
- 2026-10-30, drawings out of the board file: a board's drawings had their strokes inline, so the
  board the page rewrote after every change (a note moved) carried every point, held to a few MB
  by the caps. Every drawing's strokes became a vector file named by its content, the board
  holding its ref; always, not past a size, so each reader (undo, move / copy, export, pruning)
  knows one shape. Immutable files keep undo and copies simple, as the board's pictures do. The
  board zip and `.smidjaboard` still carry strokes inline (`read(inline=True)`), so their format
  stays version 1. The store knows nothing of boards, so other drawings can use it.
- 2026-11-01, board sidebar canvas (https://claude.ai/artifact/1AsAPmgESDQhoEN41u75Yk): a list of
  everything on the board. A (edit's layers strip on the left) picked over B (a dense outline),
  C (a tabbed side panel: things, relations, made) and D (a floating list from the dock), with
  B's find field; E (one selection), F2 (reading order) over F1 (drawing order, drag = z-order)
  and G2 (no eye) over G1 (a `hidden` field). The strip moved to `shared/` and its rules to
  `style.css`; it learned rows under a row and folds. The dock was as wide as half the board
  (an absolute box's available width) and wrapped beside the list; it is `width: max-content`
  now, kept clear of the corners by its max-width.
- 2026-11-04, board sync canvas (https://claude.ai/artifact/3Pv6EEjVKsXXTS4uk6U8D5): the board
  lived in the page's memory and was put back whole after each change, so any other writer was
  overwritten. The user chose that only the server writes the file, that changes merge per thing
  (built per field) and that an outside change is a toast with undo, one undo step. Picked: 1B
  (toast + a fading ring) over a toast alone or a count in the head; 2B (*offline · kept,
  retrying* in the head, a warn toast after 3 s); 3A (a removed board gives way to the active one,
  a warn toast brings it back); 4A (a burst is one toast with a rising count and one undo); the
  toast is info. Built generic (`libs/workbench-sync`, `lib/sync/`, `docs/spec/sync.md`) so
  dialogs, scenes and levels can follow; an MCP server for the board is parked.
- 2026-11-05, board chat canvas (https://claude.ai/artifact/DxaLvjiFaimFh66whLULgq): the sentence
  dialog grows into a chat whose model changes the board with the agent tools, the same ones
  workbench-mcp relays (`docs/spec/agent-tools.md`). Picked: 1B (a right drawer, the board live
  beside it) over a bottom sheet or a floating panel; 3A-3C (empty starts, no tools, refused
  rows); 4B (*ask first*: a turn proposes, ghosts on the board, tick and apply) over 4A (ask at
  each call). Not built: row 2's *undo this turn* (4B checks a turn first) and the canvas's *pick
  on the board…* (the board is live beside the drawer, so the selection is what the model reads).
  The model's name in the compose row was left out (since 2026-11-06 a chip there picks it). It is an experimental feature, the first
  *part* of a place in settings › features.
- 2026-11-05: the chat's parts that know no board became `libs/workbench-agent` (the registry,
  the turn, the log), so another place's chat brings only its tools and its words. A tool names
  the *part* of the workbench it acts on and a caller carries its parts, in place of one
  `caller.target`; ask first hands the board's part as the scratch copy, so a tool of another
  part cannot be proposed by mistake. A row's sentence moved from a table in `chat_words.ts`
  into the tool's description (`says`), so a new tool needs no page code.
- 2026-11-05: a model that cannot be offered tools no longer ends the chat with "choose
  another model" (3B of the canvas): it writes its calls as JSON and they are made for it
  (`workbench_agent.Written` behind a `Fallback`), so the chat works on any model the writer
  does. Less sure than real tool calls, so the turn says it was written. Only a refusal
  starts it; a backend that silently ignores tools is not detected.
- 2026-11-05: *start from a sentence…* is gone (the user's call, once the chat ran on a real
  model): the chat adds notes and a palette, reads the selection, sees pictures and, with ask
  first, lists what it would add to tick, so the dialog was a second way to do one thing. With
  it went `POST /board/from-sentence`, `board_writer.py`, the `board.writer.*` prompts, the
  codes `board.sentence.*` and `board.writer.*`, *pick on the board…* with the canvas's
  ticking mode and its key scope, and *from a sentence…* under + new board. The empty board's
  filled button is *talk to the board…*, there only while the chat is on; the chat stays an
  experimental feature. The sentence dialog's canvases (2026-10-27) are history. The story
  place's *steps from writing…* is its own writer and stays.
- 2026-11-05, note scrollbar canvas (https://claude.ai/artifact/GXL1s7EF3joYZmJaj5rDT8): a long
  sticky always showed a scrollbar, selected or not. Picked **D, a sticky never scrolls**, over
  A (clipped until selected), B (A with a fade) and C (a thin scrollbar under the pointer): a
  note is short and a page is the place for long text, so a scrolling sticky was a third thing
  between them. The wheel over a note now zooms the board. The same meaning is said to models:
  the `add_note` and `edit_note` tools, their schema and the chat's system prompt say a note is
  a short comment and long or formatted text is a page; nothing is refused for being long.
- 2026-11-05: `useBoardDoc`'s `setDoc` sets `docRef` at once, not at the next render. The sync
  sends what the page holds straight after an outside change lands, and the stale copy sent that
  change taken back (a `drop`, then the `put` again a render later); the chat's apply showed it.
- 2026-11-06, TODO canvas (M2): the chat's model is chosen in the chat, kept per board, from a
  chip in the compose row (the canvas's M2) over a head-of-drawer picker (M1) or only settings.
  What providers and models are moved into `libs/workbench-llm` (stdlib only): a
  `ProviderRegistry` of `Provider`s, each with a `ModelSource` (`OpenAICompatibleModels`, `GET
  {base_url}/models`, the default; `StaticModels`; `LayeredModels`), and a `ModelRegistry` that
  lays what the host knows and what calls showed over a cached listing. Another provider than the
  settings' is asked at its own base URL, never the saved one, so a key goes only where it went.
  A model known not to call tools skips the refused request and writes at once.
- 2026-11-06, the chip offers only providers set up and answering (user: "show only models for
  providers that are configured and confirmed as working"): configured is the settings' provider
  or one with a stored key, and the server asks no other; confirmed is its listing answering just
  now (it carries the key, so a refused key fails it too). A failing one is left out, not greyed.
- 2026-11-07, ADR 0001 phase 8 (agent sessions canvas https://claude.ai/artifact/RLCWtX1kKovY9aNJ1Z2Zys,
  4B): the chat may search the web. A chip by *send* asks one line to, rather than a switch kept
  per board, so a search is asked for each time; the turn is then proposed, since a page's text
  may carry instructions. The search is Tavily's or a smidja-search service's (settings › web
  search), whatever the LLM provider; the LLM provider's own search comes with native providers
  (phase 3). MCP agents are never offered `web_search`: they have their own.
- 2026-11-07, board chat placement canvas (https://claude.ai/artifact/AZToRScp31puazWzzQeRFQ):
  the chat left the dock (user: a panel that stays is not an add). Picked A1 (a button in the
  board's head, alt+2) over A2 (the boards' tab strip), and B1 (the drawer slides; its pin
  docks it as a column, remembered, the activity rail's pattern) over B2 (a strip folding to
  26px like the list) and B3 (always a column, no pin). Found on the way: beside a column the
  dock wrapped, since its width rule only knew the list. The same day the chip was narrowed
  from providers set up to providers set up and tested (user: "configured and tested that
  work"): the settings' test is remembered per provider in `llm_tested`.
- 2026-11-07, board chat from the bottom canvas (https://claude.ai/artifact/3MoJX78Hkb1xvJeU7BR3uk):
  the right drawer sat under the activity rail, which slides in from the right too (user). The
  chat became a sheet rising at the left of the canvas' foot: C2 (420 × 720 at the left, clear
  of the rail, the right of the canvas in view) over C1 (the canvas' whole foot) and C3
  (centred, under the rail's edge); pinned, D2 (a band under the canvas only, the list whole)
  over D1 (a band under the whole board), D3 (one compose line, the log rising when needed),
  D4 (the sheet just stays) and D5 (a tab of the left column). The dock rises above the sheet
  while it shows. The same day, asked beside it: the dock's *fit* became an icon like the zoom
  buttons (it had been a word since the board's first day), and a double-click on a group's
  frame selects the group.
- 2026-11-14, board prototyping canvas 2026-11-13/14
  (https://claude.ai/artifact/SxSWPBxrcXxXhZDgDjfxLG), M1 animations (step 1 of 3): the board
  gets live things, which point at what lives elsewhere and draw it as it is now. First, a
  picture that points at a library animation or sheet plays. It stays a picture (`source.media`,
  `source.anim`), not a kind of its own: everything a picture does (make…, its colours, the zip,
  the list, a model's `add_picture`) holds for it, and a board from before reads unchanged. What
  a sheet plays is asked of the catalog area by library id (`GET /catalog/played`, over the
  drawing a catalog slot plays by), since the board is base code and never reads an atlas; the
  one thing the board's own route reads of one is a frame's size, through `gallery.manifest_of`,
  which moved to base for it. Choices made while building, none drawn on the canvas: the switch
  is drawn only while the board holds something that plays; it is one pref for every game, not
  one per board; the clock stands still on a board with nothing live; a frame under 96 px is
  grown by a whole number when it lands; a picture under 24 screen px or out of the window is
  drawn as its thumbnail (a sheet's whole picture) until it has been seen once. Open:
  - a gif, apng or webp **dropped or pasted** onto the board stays a still picture (a board file
    is never played; only a library entry moves). Keep it in the assets first;
  - a browser that cannot decode frames (no `ImageDecoder`) plays an animation file as a plain
    `<img>`, on its own clock, which the switch does not stop; a sheet is cut on a canvas and
    plays everywhere;
  - a sheet saved again while the board is open plays as it was until the board is opened again;
  - the list's thumbnail of a sheet is the whole sheet, not one frame;
  - step 2 (a `sound` kind) and step 3 (a `character` kind, a catalog character's card, on the
    same clock and switch) are built, below;
  - not eyeballed beyond the browser test (`test_board_live.py`).
- 2026-11-14, the same canvas, M1 step 2 of 3: a **sound** is a kind of its own (`sound`), since
  nothing a picture does holds for it (no colours, no make…, no frame to keep in shape). It is
  a library track pointed at, played by the shared `TrackLine`, which the board did not change:
  the card stretches the line's waveform in CSS and stops a press on its button from reaching
  the canvas. Choices made while building: the sound dialog is the picture dialog and the
  shared `PicturePicker` with a `tracks` prop (assets tab only, tracks only), not a picker of
  its own; `POST /board/picture` answers a library track as a sound (`kind: "sound"`) rather
  than a second route, and the page makes the thing from the answer (`pickedItem`); an add
  names its own dialog (`Dialog` in `adds`), so the place no longer knows the picture dialog;
  a sound's card lands 240 × 64; the agent tools got `add_sound`, and `add_picture` refuses a
  track by naming it (`agent.picture.is_sound`) as `add_sound` refuses a picture
  (`agent.sound.not_track`); a board zip carries no audio. Open:
  - no *open in assets →* in a sound's bar (`openInAssets`, `shared/open_assets.ts`, is there to use);
  - a sound whose track is gone from the library is not marked as gone: its card draws a flat
    waveform and plays nothing;
  - a render that is a track cannot be put on before it is kept (only the assets tab is offered);
  - not eyeballed beyond the browser test (`test_board_sound.py`).
- 2026-11-14, the same canvas, E1 and M1 step 3 of 3: a **character's card** (`character`). The
  board keeps a pointer and a name and nothing else, so the card can never disagree with the
  catalog. Choices made while building:
  - the board reads the catalog itself, only while it holds a card (`useBoardCast`), rather
    than being handed the shell's catalog: the board panel stays a panel that knows no stage,
    and a board without cards asks nothing. It is read when the board opens and after each
    link written, not followed live: a character changed in the catalog shows on the board
    the next time the board is opened;
  - the link back is the existing `character_boards` row and its `item_ids` (no new table, no
    alembic revision), written by the page through `POST /catalog/characters/save`. The board's
    server code stays free of the catalog (base never imports an area), so a card an agent
    puts on is linked when a page next shows that board, and a card removed with no page open
    leaves its id in the link until then. A link made by hand to the whole board (no things)
    narrows to the card when one is put on, and goes with the last card;
  - its name is not editable on the board (`nameFixed`): the field, *name it…* and F2 are left
    out rather than renaming the character from the board;
  - make… reads a card through `readsAs` (a kind gives the things read in its place, each read
    by its own kind's `reads`): its portrait and references as library pictures, its name and
    description as a note. The swatch's *the colours of …* offers its pictures the same way;
  - the reel shows one direction per animation type (the first that plays), and *k of n made*
    counts the reel's entries: the types it has made or still owes;
  - `playsOf` (what a catalog slot plays) moved to `shared/catalog_slots.ts` so the board does
    not import a stage;
  - the character dialog is rows of its own (`.bd-cast-row`): no shared picker picks a catalog
    character (levels' picks a slot);
  - the agent tools got `add_character` (by catalog id; `agent.character.missing` for one the
    catalog has not).
  Open:
  - the catalog has no *put on a board…*: a card is put on from the board;
  - a card does not follow the catalog while the board stays open (above);
  - a card's role is shown as the catalog stores it, untranslated, as the catalog itself does;
  - not eyeballed beyond the browser test (`test_board_character.py`).
- 2026-11-14, the board fixes canvas (H1b, H2b, H3b, H4-B; four parts, a commit each):
  - H1b, **the character dialog**: a grid of character tiles in a dialog as big as what it holds,
    with a search, in place of bare rows in a `medium` dialog (640 px high whatever it held).
    The tile is a new part of the design system (`.bd-cast-tile`). The dialog reads the
    coverage too, for *k of n made* and the animations; it is handed the board's things
    (`AddDialogProps.things`) to mark who is on it. Decisions the drawing left open: Enter on
    a focused tile puts it on (space, like a click, picks it); the way to the catalog in the
    footer is the shared `GoTo`, a tonal button, where the drawing has a text link.
  - H2b, **the character's card**: only made animations in the reel, what is owed one mark on
    the bar, the card as tall as its content, a new thing landing clear of its own bar.
    - No kind kept a content-driven height before (a sticky fades its overflow out, it does
      not grow), so the mechanism is new and general: a kind's `tall(item)` in the registry,
      one hook that keeps `h` at it, and the resize asking the same function. The height is
      computed from the catalog, not measured from the DOM; the price is that the card's
      measures live twice (`cast.ts` and `.bd-char-*` in `style.css`, each pointing at the
      other), held together by the browser test (nothing cut, nothing spare).
    - A card whose character is gone is its head; before the catalog is read a card keeps the
      height it has. A card a model puts on (`add_character`, 300 × 176 on the server, which
      knows no catalog) takes its real height once a page shows it.
    - A group does not grow with a card inside it that grew.
    - The reel wraps to the card's width, where it used to be cut off at the card's side.
    - Landing: the fault was general (any thing put from the dock could be revealed under the
      bar, since the view kept only 24 px at its top), so it is fixed where the view is moved,
      for every kind.
  - H3b, **export**: *export…* in the board's head and one *export…* row in a tab's menu, both
    opening one dialog that says what leaves and asks the format; the tab menu's three rows
    are gone. Same route, same file names, same toast. The format list is the shared
    `OptionCards` (a radio list with a title and a line each), so no new part: the extension
    is set at the end of a card's title by the dialog's own rule. Not built, though drawn: the
    *what* row (this board / the selection / every board) and the picture format; the route
    takes one board and the three formats, nothing more. The line of what leaves is counted
    on the page, so for another tab's board it is only its things.
  - H4-B, **the hand-off carries the board**: the dashed button opens *make…* for the selection
    or for the whole board, and only once the board has made prompts does it go to generate.
    It used to navigate only, and its line fell back to a count of generate's own prompts
    (`handoffNote` from `place_views.tsx`, gone). Decisions the drawing left open:
    - the whole board as a make's source is its top-level things as a selection (`scopeOf`
      over the things in no group and the groups), so nothing new was written for it: one
      path, `makeOf(id, ids)`, serves the bar, the menus and the button. The made chip lands
      on every top-level thing, as it does for a selection;
    - that made the old count wrong (a make kept on n things was counted n times, as a
      multi-selection's already was), so `waitingOf` counts a label once per make;
    - the line is `readsSummary`'s (*1 note · 1 picture · 1 swatch*: notes, pages, pictures,
      swatches, in that order), the words the prompts dialog already uses, not a new count;
    - an empty board has no button, so a new game's way to generate is the rail
      (`test_journey.py`).
    Open: after a make from the whole board the button is *N prompts wait…* until something
    is selected; there is no way back to *make from the board…* but selecting everything.
- 2026-11-15, make from canvas (1C): a picture's menu opens with *make from this picture*
  (`board_menus.ts` `pictureSubject`, `board_actions.ts`). A board's own picture is kept in
  assets when an entry is picked, not before.
- 2026-11-15, make from canvas (1F): the selected picture's bar has *make ▾* beside *its
  colours* (`kind_parts.tsx` `PictureBar`, `board_menus.ts` `becomes`): the same list, told
  (`MakeContext.told`, an entry's `about`), so it is found without a right-click. The menu stays
  as it is. A moving picture has none: every entry takes a still.
- 2026-11-17, TODO canvas (https://claude.ai/artifact/SmEEXN2MouBnJ7btxh9LR5), R3 (with R1 and R2,
  see [catalog](catalog.md)): the catalog owns the ties between characters and the board shows
  them between cards. A tie is drawn from the catalog the board reads for its cards, as a layer
  apart from the board's relations, never as board operations: the board's document has one
  writer (the server, [sync](../sync.md)) and stays what the person drew; a tie copied into it
  would go stale the moment the catalog changed it. A board relation becomes a tie only when
  asked (*save to the catalog as ▾*) and stays on the board as drawn. Not built: picking a tie
  on the board (it is edited in catalog › relations), a tie with only one card on the board.
- 2026-11-22, board list width canvas (https://claude.ai/artifact/8jVWfMfNnUx5Vv5MaJbrLW): the
  list was 248px on every screen, and a swatch's colour names ran past it. The long line now ends
  in an ellipsis (on every option). W3 (grows with the screen, drag to set your own) picked over
  W1 (only a dragged edge) and W2 (only wider on bigger screens). The edge is a shared part,
  `PanelGrip`, so edit's and compose's strips may take it later; they keep their width for now.
