# Catalog (the page)

The data model, rules, storage and migrations are in [`../catalog.md`](../catalog.md); read it first.
This file is the page on top of it, and the things around it (game export, tag rules, hand-off).

## Purpose
Say what the game needs and what is done about it: characters and their animations, backgrounds
per area, props and other assets, what is still to do, and a way to hand the work on. Each game
keeps its own: `catalog.sqlite3` in the game's `.asset-workbench/` (since 2026-10-24; global in v6.0),
a place in the rail. With no game open it reads and writes the home's file.

## What the person sees
A row of tabs with counts where a project's steps would be (`row.tsx`; `CatalogTabs`), and a `to do`
chip that opens the gap list. The tab is remembered (`catalog.tab`) and is in the address
(`#/catalog/<tab>`). Tabs, in three groups with a thin rule between them (`state.ts`, `TAB_GROUPS`;
`Tabs` draws `"|"` as `.tabstrip-sep`): the things (characters, backgrounds, assets), the views
(coverage, gaps, line-up, relations), setup.

**The frame** (TODO canvas 2026-12-19, approved 13 and 14; `frame.tsx`). Every tab is one toolbar
(`.cat-tools`: search and filters on the left, one tonal action on the right, no title row and no
sentence: what a tab is for is said by the guide's ?) over what it shows (`CatFrame`,
`.cat-page.cat-frame`). A thing tab shows a 280 list beside the detail (`.cat-split`): the detail
has no box, a rule on its left (`.cat-detail`), and one head. A view tab shows its view at the full
width. Built so far: the toolbars of characters (*find a character*, the role, *+ character*),
assets (*find an asset*, *+ asset*), backgrounds (*find an area*, status, *+ area*), coverage
(first a *characters / backgrounds* switch, `coverage of`), gaps (*collapse all* and *hand-off…*,
none filled), line-up and relations. Characters: the list and the detail, its fields as `FormRows`
(`ui/form_rows.tsx`) with the portrait in a column beside them (220 to 320, `.cat-detail-cols`).
The frame takes the window's whole width (it stopped at 1600, which left a wide window a third
empty; TODO 2026-12-21); where the detail is 1240 or wider the short rows stand two to a line.
Backgrounds (`background_areas.tsx`): the areas in the list (kind, approved/total), the chosen
area's head (*+ background*, ⋯), its layers in the one table (`DataTable`, a click opens the
background's drawer) and its form as FormRows (name, kind, a layer preset, notes; *not saved*, *revert* and *save* show when
the form holds a change, kept with the area as a character's is, `areaDrafts`, its row in the list carrying the dot). An area's kind is said in the board's words wherever it shows (`areaKindLabel`,
`shared/catalog_status.tsx`; ok-a1, ok-k4): the schema's `level` / `biome` / `screen` read *level* / *area* / *menu*. The
matrix of every area against every layer is coverage's *backgrounds*; an area's name there opens it.
A new character or area is a row of its own at the top of the list (*+*, *new …*, *not added yet*),
chosen, its form in the detail with *cancel* and *add*; once added the head says *save*.
The catalog's words (TODO canvas 2026-12-19, ok-catalog-words): *+ noun* adds (*+ pictures*, *+ sound ▾*);
dots mean a dialog or picker opens (*choose a portrait…*, *assign a sheet…*, *hand-off…*), a caret a
menu; an arrow means the catalog is left, always naming the place (*open in story →*, *open on the
board →*, *open in the scene →*, *open in the editor →*); *add* while a thing is new, *save* once it
exists; *render* for what goes to ComfyUI (*render 2*, *render the 1 missing*), *make ▾* only for the
menu that creates things. A row that opens on a click has no *edit* of its own.
*remove…* lives in the head's ⋯ (`RemoveInMore`, `fields.tsx`), never beside save. Assets: *all
assets* then the types in the list (the short row, `.cat-item.small`, with each one's count), the
detail's head with ⋯ (*add a type…*, *edit this type…*), the assets in the one table (`DataTable`)
and, with none at all, the one empty state centred in the detail (`.cat-empty`, a tonal *+ asset*).
A character's sounds are the one table too, and so are gaps (each owner's head a group head
across it) and the line-up's height check; an empty gaps or line-up tab shows the one empty state
centred (`.cat-empty`). Setup: its lists in the list (`SETUP_LISTS`, each with
its count; backup last), the chosen one in the detail as the one table with small rows (`SetupTable`,
`setup_table.tsx`; ok-k6, ok-a2). Still as before inside the frame: the asset drawer, and a
character's other views.

Tabs:
- **Coverage** (`coverage.tsx`): the matrix, characters down the side and animations across the
  top. Every row is the same height and every cell the same size with its direction squares always
  drawn, so a one-direction boss lines up with an eight-direction player. A cell is the lowest status
  among that animation's directions; a row ends in a ring of how much is approved; a linked cell shows
  five stage pips (frames, picked, cutouts, sheet, animation). A click opens the cell drawer.
  A base's variations (catalog.md, Variations and items; variations canvas 2026-11-17, C3) fold
  out under its row: *variations: folded / shown* on the head (a `Segmented`, shown when any base
  has variations; pref `catalog.coverage.variations`, global, folded at first) and a chevron by a
  base's name for that family alone (not remembered). A base's row says *role · N variations*. A
  variation's row has its own portrait, its name and what it owns (*1 own · 2 follow the base*,
  *nothing own yet · all follow*, *· 1 not needed*); a type it follows is the base's cell, dashed
  and faded with a `FollowsMark` (*the base's*) and the base's direction squares, opens nothing
  and counts nowhere; one it does not need says *not needed*; its own cells are real cells (the
  cell drawer, owned by the variation) and its row ends in its own ring (*0 / 0* when it owns
  none).
- **Characters** (`characters.tsx`; the list `character_list.tsx`, the head `character_head.tsx`):
  the list holds each base with its variations under it (variations canvas 2026-11-17, S2:
  indented, each with its own portrait, what it owns and follows, and its own ring), *+ a
  variation…* under a family, and a base's row says *role · N variations*. The form's head is
  two lines for every character (S1): its portrait (56px), its name (a variation's under its
  base's, *Snow Fox Noble · Fire form*) and one line of facts (a base's role, directions, how
  much is approved and *the base of N variations*; a variation's *a variation of …* and what it
  owns), *make ▾*, ⋯ (*remove…*) and save on the first; the family strip (`family_strip.tsx`) under it
  when the character has variations or is one: a `VariationChip` for the base (its
  `variation_label`, else *the base*) and one per variation (its portrait, its name, what it owns
  and follows), then *+ a variation…*; a chip opens that character as the list does, so every
  view below shows the one picked. The views are on a line of their own under that, so a long
  name never wraps. *make ▾* offers one thing, a variation of the base (on a variation, of its base;
  TODO canvas 2026-12-19, item 10), two ways in, under the group *a variation of <base>*:
  *describe it…* and both *+ a variation…* call `onNewVariation(base)`, which opens the variation
  bar docked at the catalog's foot (below; `askVariation` on the catalog's context, the bar drawn by
  `catalog.tsx`; the variation made is chosen), and from its *other ways…* the new-variation dialog
  (N1, `new_variation.tsx`); *fill it in by hand…* opens an empty form, *New variation*, with
  *variation of* set to the base. The page says *variation* only; the saved field stays `variant_of`.
  A name another base has (for a variation, another of its base's variations), in any case and
  spaces folded, is refused when a character is made, renamed or moved to another base, or a
  variation made (`catalog.name_taken`; the repository's `refuse_name_taken`, so the form, the
  dialogs and the agent tools all meet it). Two named alike from before stay savable as they are.
  A base with variations names itself among them in details (*called among its variations*,
  `variation_label`, saved with the form) in place of *variation of*.
  A variation's details (`variation_details.tsx`, C1) are two halves: *its own* (portrait and its
  *make ▾*, name, *what is different* (its description), tags, references, items, notes, the
  boards it came from), edited as a base's are; and *follows the base* (role, directions,
  template, its sounds and scenes, or *the base's* with the base's count, the ties *· shared*, the
  story *<base>'s · its own lines later*), shown and not offered, with its standing height under
  them (its own once typed; empty stands as tall as the base). A variation has no *requires*:
  what it needs is said per type in its sheets.
  While the sound place is on, every character's details, a variation's too, have a **voice** row
  (`character_voice.tsx`): it to hear, in words, *n lines →* and *in voices →* ([sound](sound.md)).
  Every character's details hold its **items** (`items_section.tsx`): a `SlotRow` per one of the
  game's slots (an `ItemChip` or *pick an item…*, attached / drawn in, front / behind), each
  change written at once (`POST /catalog/characters/items/save`).
  A character's other details: name, description, role,
  directions (1, 2, 4, 8; the ones that fit how the game is seen, see [game](game.md): 1 or 2 for
  a side view, 1, 4 or 8 from above, and always the character's own), template, variation of,
  standing height, artist, licence, tags, portrait,
  references. Template and requirement changes are written at once; the other fields by *save*.
  Beside the standing height, in a row as tall as its box (level with the box, not with its
  caption): the linked sets' chip and *use median* (their median), and
  *measure the portrait* (`GET /catalog/characters/{id}/portrait-height.json`,
  `character_sizes.portrait_height`): the character's silhouette box in its portrait, the
  picture's own cut or a background cut, as `sprite_workbench.size` measures frames, so a
  character no set is linked to yet gets a height in the pixels its renders share. A portrait not
  from the assets is `catalog.no_portrait`; one with nothing standing out of its background
  `size.no_character`, and one not cut whose background was not told from the figure
  `picture.figure_not_found`, as a picture's match size says them.
  The lower sections, *requires*, *references*, *items*, *frame sets* and *from the board*, each fold to one
  line saying what they hold (`cat_fold.tsx`, `FoldSection`: *Bronze · 6 animations*, *3 pictures*,
  *2 of 4 slots filled*, *1 board*); *requires* and *from the board* open until folded,
  *references* and *items* folded until opened, each remembered for every character
  (pref `catalog.character.fold.<id>`).
  Until then the form's head says *not saved* (a dot, `role=status`) with *revert* beside it,
  which puts the form back as it is saved, and the character's row in the list carries the same
  dot. What was typed is kept on the page per character (and for the new one), as the fields
  that differ from what is saved (`character_model.ts`: `characterDrafts`): another
  character, tab or place opened in between throws nothing away, and neither does a change
  written at once, which makes the form afresh. A reload would, so the browser asks first
  (`lib/unsaved.ts`, see [shell](shell.md)).
  The references strip shows only the gallery's references (role reference), with *gallery →*
  on its head opening the gallery view.
  A reference is written at once too, so its trash button asks first (the picture itself stays).
  *+ pictures* (canvas B2, `references_dialog.tsx`, `ReferencesDialog`) is the shared picker
  in its two panes ([pickers](pickers.md)): on the left, where to look as a side list (for the
  character: its board's pictures and the references it has; then renders, library, frame sets and
  every board's pictures) beside the pictures (click picks, shift-click a range, one it has is greyed
  *already a reference*), with *from disk…* over them (a file from disk is kept as a board picture);
  on the right the picture pointed at, then the picked list, in order, where ★ makes one the new
  portrait. `POST /catalog/characters/add-references` takes them
  as `pictures` (render, library, board or frame set links) and `portrait`, the index of the new
  one; renders and board pictures are kept in the library first.
  A character's card on a board (the board's `character` kind, [board](board.md), since
  2026-11-14) links the character to that board by the card's id for as long as the card is
  there: the board's page writes the link and takes it away with the card.
  *Frame sets* (sets and characters canvas 2026-11-23, C1, `CharacterSets`, `character_sets.tsx`)
  lists the sets whose row names the character (`character_id`, `GET /catalog/framesets.json`), and on
  a base each variation's under *variation · <name>*: a button a set, opening it where it would
  resume (`onOpenSet`), and *in assets →*, the assets' frame sets, whose *by character* layout
  draws the same tree ([framesets](framesets.md)). Open until folded.
  *From the board* (canvas A1, `FromBoard`) lists the boards it came from (`character_boards`,
  alembic 0017): the board's name, the things it was made of as chips (or *the whole board*), *open
  on the board →* (the board place opens that board with them selected and framed, `showOnBoard`)
  and a ⋯ whose *remove…* unlinks it after asking; *link a board…* links one of the open game's boards, whole. A character made
  on the board is linked to it and to the group or things it was made of. A board removed, gone or
  of another game shows as such; `/catalog.json` names the open game's (`here`, `name`, `removed`,
  `things`).
  Per-character measured heights come from `GET /catalog/characters/{id}/sizes.json`, of the
  version each link names, else the set's current one.
  A saved character's head has a *details / gallery n / sheets n/total / scenes n / story n / ▶ reel /
  sides / moves n/total / sounds n / relations n* switch (`character_head.tsx`, not remembered):
  - **gallery** (`gallery.tsx`, `gallery_panel.tsx`, `gallery_model.ts`; canvas 2026-11-17, G2a):
    every picture the character keeps: its references, its promotional and concept art. Filter
    chips *all / references / promotional / concept* with counts, then *drop pictures here, or add
    pictures…* (the references picker; files dropped from disk are kept as board pictures and added),
    each added as what the filter shows (a reference under *all*), and the tile size *S · M · L*
    (`TileSize`, pref `catalog.gallery.tiles`, global). The app's grid of pictures, as the assets'
    (`.gallery-grid`, as many to a row as the size fits): `GalleryTile`s, each an `ImageTile` card,
    the whole picture (contain, never cropped) on the checker, its role at the bottom-left and
    *portrait* at the top-right on the media wash, its caption in the card's caption row (its name
    when it has none), the picked one ringed in accent-info. A click picks one alone (a grid beside a detail
    panel picks one: patterns.md), shift-click the range in its place, ctrl-click or a tile's tick
    adds or drops one. No key hints under the grid, as nowhere in the catalog (TODO 2026-12-21). A double-click
    or a tile's enlarge button opens the assets' viewer (`GalleryViewer`, `gallery_viewer.tsx`, a
    `Lightbox` with the assets' sections; TODO canvas 2026-11-18-b, G2) on the pictures the filter
    shows, *gallery of Fox Girl · 2 of 5*: a library picture's star and tags, history, made from,
    open in another program and tag suggestions, *open in assets* in its ⋯ menu, and remove (Delete)
    takes it out of the gallery, asked first. Keep, make from it, the quick turn and more like this
    stay the assets' own. One picked shows in the `GalleryPanel` (280px) beside the grid: the picture large, its
    facts (size, kind, where it came from), its caption (written when the field is left or on
    Enter), *this picture is* reference / promotional / concept (`Segmented`), the hint *promotional
    and concept pictures are never sent to a render*, *use as portrait* (tonal; written at once),
    *open in assets →* (the assets on `character:<name>`, the picture open) and *take out of the
    gallery…* (asks; the picture stays in assets). Several picked bring up the selection bar, floating at the foot
    (`.cat-gallery-dock`): *they are …* (`Segmented`), *open in assets →* and *take out…*. Roles and captions go
    by `POST /catalog/characters/refs/update`, taking out by `refs/remove`, so a picture given to the
    character meanwhile stays. An *export…* of the promotional pictures was not built.
  - **sheets** (`sheets.tsx`): a grid of cards, one per anim type it requires or has rows for
    (sheet cards canvas, S2), each its name, its status and a slot per direction
    (`sheet_slot.tsx`; with several directions the card is two columns wide and each slot says its
    direction). A slot is its picture large: the animation playing (*play*, what the reel plays, all
    on one clock, cut to its opaque box and fitted to the picture) or its sheet (*sheet*). A click
    opens the player. What it points at is the picture's tooltip (`fox-run.png › idle`: the sheet
    and which of its animations; a slot from before names shows its file names). Under it *n frames
    · fps* and no buttons (2026-12-22): a right-click anywhere on the slot opens its menu
    (`slot_menu.tsx`): the player, its frames in edit (greyed with the reason when the set is not known) and
    in pick, its sheet, the scene, the slot's drawer, *assign another file…* (the assign dialog). A named
    animation the sheet no longer carries says so. A slot with no file offers *assign a sheet…*, a
    menu under the button (`shared/assign_menu.tsx`, as on the reel, the sides and the line-up);
    *+ assign to any anim type* adds an extra one.
  - **story** (`story_view.tsx`, `story_said.tsx`; make from canvas 2026-11-15, 6B): where the
    story names the character, read with the story's own rows (`shared/story_rows.tsx`) and
    filtered to it; nothing is edited here. The tab's count is its quests plus its dialogs, read
    when the character is chosen (`GET /story/character.json?character=`,
    `features/catalog/story_character.py`). On top the counts as chips (*n quests*, *n of m
    steps*, *n dialogs*, *n lines*, a warn chip *n lines owe a portrait*) and *open in story →*.
    On the left a `.story-card` per quest with a step that names it: the name, its status
    (`QuestStatus`), its kind and act, *open the quest →* (`#/story?quest=`), and the quest's
    steps table without the owed column (`.story-steps.brief`), every step of the quest, the ones
    the character is not in dimmed (`.story-step.out`, *not in it*). On the right *what <name>
    says*: a `Segmented` *by dialog* / *by expression* over the script's rows for its lines only,
    a label row per group (the dialog's name, *n of m lines · step k*; or the expression, *n
    lines*), the first three lines and *n more lines* unfolding the rest, *open the dialog →*
    (`#/story?dialog=`) under a dialog's group; a row opens its dialog, and what a line owes rides
    on it as in the story. A character nowhere in the story gets an `EmptyState` with *open the
    story →*; one that only speaks, a line saying so in place of the quests.
  - **scenes** (`scenes.tsx`): a card per scene (its file, layers, sound chips, cues on a ruler), an
    add-by-name row, and a drawer: name, status, priority, the composed file (an animation),
    layers bottom to top (a slot, or a name for a sprite with no slot; all of it kept until saved, as in every drawer), the cues read-only (nothing
    writes them yet: step 3, below), notes. The composed file plays (canvas C1, `scene_player.tsx`): on its
    card from the first frame while the card is pointed at or focused, back to the first frame
    when let go; at the drawer's top in a player with the shared `Transport` and its `n / N`, the
    cue ruler under it marking where the file is now, *view…* (the full `AnimPlayer` over the
    drawer: onion, zoom, speed; Escape closes it, not the drawer) and *open in the scene →*: compose
    on the set the file was composed in, with the sheet animation it rides as the base (the
    library entry's provenance `set` and `animation`), else the scene step of its first layer
    that is a slot, else disabled with why. A scene with no file has no player. Scenes are no
    longer made from layers: the layers place's way out is *make a set of it…*, a new frame set
    ([compose](compose.md)), and `compose/save` is gone (2026-11-18). Scenes stay: listed,
    played, edited and exported as before. A scene is added by name on this tab (its hint: *then
    choose its file: an animation from assets*), and its file is any library animation; the
    scenes made before keep their composed files.
  - **reel** (`reel.tsx`, canvas R2 *tiles and a stage*): a tile per anim type it requires or has
    a slot for, three across, their own scroll when tall, and beside them the **stage** with the
    chosen one big (above the stage where the page is narrow). It starts on the idle, else the first
    that plays; a click on a tile chooses, a click on the stage opens the player. On the stage it
    stands on the floor by its lowest opaque pixel, as in the line-up, the idle faint behind it (the
    type named *idle*); under it its name and `N px · fps · N frames` with how far its opaque height
    is from the set standing height, or from the idle where none is set (*6 px under idle*). A
    dashed line marks the set height (`N px`); a looping type more than a tenth off it is in the
    warn colour, on its tile too (`standsOff`, `shared/anim_play.tsx`, shared with the line-up; a
    jump or an attack is meant to differ). The shared `PlayBar` (play and step, speed, zoom, behind)
    runs every sprite on one clock, and its row ends in what is off in any direction (*2 off: run
    stands 46 px, …*). The zoom is the stage's: *fit* is the biggest whole one every animation of the
    direction fits at (under 1 only for a file bigger than the stage), so a choice keeps the scale; a
    bigger zoom scrolls inside the stage, never the page. The tiles share one small scale.
    A character with several directions has a *direction* `Segmented` at the stage's top, which the
    tiles follow, starting on the first with a file of its own; one with no file shows the opposite
    one mirrored, its tile dimmed (*mirror a missing side*, offered only then), read *left,
    mirrored*. A required type not made in it is a dashed `EmptySlot` tile *not made* offering
    *assign a sheet…* (one with a slot and no file says *nothing linked*); a type with neither does
    not show. The stage's top right has *edit its frames* and ⋯, and a right-click on a tile or the
    stage opens the same menu (`slot_menu.tsx`): *open the player*, *edit its frames →*, *pick its
    frames →*, *open the sheet →*, *open in the scene →*, *open the slot* and *assign another file…*.
    **Open in scene** opens the set the slot's sheet was saved from (the
    library sheet's lineage, else the slot's frame set; in its own project) on compose's scene
    step with the slot's sheet animation as the base (`openFrameSet` with `base`, which `PUT
    /build/compose/layers` before the step shows); a slot that is only an animation file has
    no sheet animation for a scene, so it is disabled and says so.
  - **sides** (`sides_tab.tsx`; *the sides of* `Segmented`, *the portrait* first, then *its
    animations*). **The portrait** (`portrait_page.tsx` `WithPortrait`, sides and moves belong to a
    character 2026-12-18): its portrait's sides as a picture's page has them (assets'
    `CharacterSides`, `picture_sides.tsx`, in the same box as moves): the eight sides as a 3×3 grid,
    the back at the top, the front in the middle. A click on an empty place asks for that side
    (again leaves it out); one with pictures shows the take chosen, else the newest, and *2 of 4*.
    The places its directions need (`DIRECTIONS`, `sideOf`) are marked *the game needs it* while
    empty. The pane has the side clicked: its takes (a click makes one the side's), *words only for
    this side*, *N more*, *flip the opposite* (the opposite side's picture turned left to right,
    kept as a new asset and chosen) and *open it*; for the portrait's own place, *this picture
    faces*. The bar: the sides chosen, *anything to add?*, how it renders, *render N*. Each side is
    an edit of its own with change view's words, camera, label and tags (`rotate_model.ts`
    `viewBody`, maker `view`); while it waits its place says *N on the way*. The pipeline and
    settings are the edit's (`picture_edit.*`). With no portrait in assets it says so, as moves
    does. **Its animations** (`sides.tsx`, canvas 2026-10-29 sides A + P2): one animation (picked above when it
    has several; a looping one first) from every direction the character faces, each placed
    where it faces, on one clock with the shared `PlayBar`. The layout follows how the game is
    seen (`game.view`, `shared/game_view.ts` `layoutOf`): two directions or fewer stand on one
    floor (a side view); from above, four stand in a cross and eight in a 3 by 3 square
    (top-down) or round a 5 by 5 diamond (isometric), the ground drawn dashed behind them; no
    view set reads as top-down. A side with no file shows the opposite one mirrored and dimmed
    (*mirror a missing side*); a missing one is an `EmptySlot` with *assign a sheet…*. The bar
    says *N sides missing* and *make the missing sides…* opens the cell, whose drawer makes them
    (*Make N more*). Beside it, a line per side: made, *right, mirrored* or missing. A click
    opens the player. Its words are in `cs/catalog_sides.js`.
  - **moves** (`moves_tab.tsx`, sides and moves belong to a character 2026-12-18; the count is
    the moves the game needs of it made, of all it needs): the portrait's moves as a picture's
    page has them (assets' `CharacterMoves`, `picture_moves.tsx`, `picture_move_pane.tsx`,
    `picture_moves_bar.tsx`, `use_picture_moves.ts`; `shared/viewer_page.tsx` `PageBody`, the page
    without its head, in a box the window's height). Make moves (below) without its steps: the
    same words, canvas, pipeline and sheet (`stages/build/use_moves.ts`, `moves_ask.tsx`
    `clipBody`). A row a move: its name (loops or once, its length), what happens, its clips
    (pointed at, one plays; a click makes it the move's) with *rendering* tiles for what is on its
    way, and *N more*, *render N* or *stop*; the rest of the game's animation types are *+ name*
    under them, and *+ your own…* adds one to the game. The clip a move uses is the one chosen,
    else the newest once nothing is coming. The pane has the move clicked: its clip playing, *take
    n of m* and whether it goes on the sheet, its seam and loop, *what happens*, its length, the way
    the portrait faces, *what is sent…*, *leave off the sheet*, *open it*, and for one with no clip
    *leave this move out*; with none clicked, what every move shares. The bar: *N on the sheet*,
    *not made yet: …*, the pipeline and the clips of each move, *render the N missing* and *build the
    sheet →*, which shows the sheet step in the place of the rows, with *← the moves* back. A clip
    rendered in another project cannot go on the sheet. It is a session of the character's own
    (`character_moves:<id>:<portrait>`, apart from the picture's page): the moves it owes start
    listed, each marked *the game needs it*, and the sheet's moves are its own. The open project
    is read from `/state.json`; a built sheet opens in the build half as *make moves…*'s does
    (`useOpenSheet`). A clip opens its page in assets. A portrait that is not a picture in assets
    shows *<name> has no portrait in assets* with *choose a portrait…*, which goes to details.
  - **relations** (`relations_view.tsx`, canvas 2026-11-17 R2; the count is its ties): on the
    left *<name>'s ties* with *relate to…*, which opens an inline form (`relation_forms.tsx`
    `RelateForm` with the first end fixed): *to* (a `SelectBox` of the other characters), *<name>
    is their* (the kind), the label, *both ways / one way* (`Segmented`, one way at first),
    *cancel* and *relate*. Under it the ties grouped by kind (*family*, *friends* (and allies),
    *mentors*, *rivals and enemies*, *serves*, *other*), each a `ListRow`: the
    other character's portrait (or initials), name, the label chip (⇄ when both ways), the tie read
    as a sentence (*Ember Matron is Fire Mage's mother*, or *both ways · <note's first line>*),
    *open →* (that character) and a ⋯ menu: *edit in the relations map* (catalog › relations with
    the tie picked), *reverse*, *remove…*. On the right her ties drawn: the same `RelationGraph`
    as the tab, only her and those she is tied to, her card in the middle, and *open the whole map
    in catalog › relations →*. With no tie, an `EmptyState`.
  A slot plays its animation file (`anim_ref`) when it has one, else the animation its
    sheet names: `GET /catalog.json` gives such a slot `draw` (`features/catalog/levels.py` `drawing`, what a
    level draws), and `shared/anim_decode.ts` cuts the frames from the sheet (`sheetAnimUrl`), so the
    reel, the line-up and the player play it as they play a file. Until 2026-10-28 they played
    `anim_ref` only, and a sheet assigned by hand showed under *sheets* but never in the reel.
- **Sounds** (TODO canvas 2026-11-06, S1 + S2): a character's sounds, each a library track, on
  one of its animations (from a frame of it, or as it starts) or one of its own that the game calls by a name (*laugh*,
  *growl*). Several on one action and frame are takes the game picks between. In an animation's
  drawer (`cell_sounds.tsx`, S1) the frames are a strip with a tick (`--kind-audio`) where a sound
  starts, and each sound is a row (play, its wave and length, the frame it starts on, its name,
  ×), kept with the drawer's *save*, which sends the character's list with this animation's sounds
  swapped in, so two cells' unsaved sounds never undo each other. The character's *sounds* view (`sounds_view.tsx`, S2) is one
  row per action (its animations, required or made, then those of its own), *all* or *missing N*,
  each with its sounds, where they start and *+ sound*; *a sound of its own* names a new one with its
  first file or track. A sound picked or removed there is kept at once and a toast says so (*added 1 sound to
  idle*); it has no save of its own (ok-a4). *all* / *missing* is remembered (`catalog.sounds.show`). *+ sound ▾* (`sound_parts.tsx`) is *choose files…* (`POST
  /library/sounds`: .wav, .ogg, .mp3, .flac into the library as tracks, copied into the game's
  references first; a sound is one by its bytes that the waveform's reader reads, as import
  takes them, `uploads.SOUND_FILES`, so a text file named `.wav` is `library.not_sound`), *choose from assets…* (its tracks, each to play and tick) and
  *generate…* (`POST /catalog/characters/sound-tab`: a new generate tab named *Fox · jump*, holding
  one prompt from the model prompt `sound.action`, the character's name and description and the
  action; the person picks an audio pipeline there and links what is kept afterwards). A sound is a
  track like any other: no new library kind, no new pipeline kind. Sounds made by the voice server
  are takes until one is used ([sound](../catalog.md#sound),
  `features/catalog/sound_jobs.py`, `routes/sound_effects.py`), made and picked in the sound place's
  effects ([sound](sound.md)). While they are on, *+ sound ▾* has *make a sound effect →* too, and an
  action with takes nobody picked yet says *n takes to pick* and *pick →*; both lead to the action
  there and back.
- **Line-up** (`lineup.tsx`): does every character stand as tall as it should and move at the same
  pace. The tool row: *one animation / every animation*, the anim type (one animation only), facing
  (a character with only the other side is mirrored, one with neither shows the one it has), order
  (*by height*, tallest first, those with nothing measured last; *by name*; *by role* in the
  catalog's role order), and at the right *N off* in warn. Under it the play bar (play, step,
  speed, zoom, behind) with size and the role filter. View, anim type, facing, size and order are
  remembered (global prefs `catalog.lineup.*`); the role filter is not. What is off, in both views:
  a set standing height more than a tenth from the measured one, an fps 2 or more from the middle
  one (of the floor's sprites; of an even count, halfway between the two middle ones). The height
  is held only on a looping type (idle, walk, run), in both views as on the reel: a jump, an
  attack or a death is meant to stand taller or shorter.
  - *one animation* (the height check): the floor on the left taking the room, the table beside it
    at a reading width (stacked when narrow), sprites standing on the floor by their lowest opaque
    pixel, centred, sorted by the order, names under them. *True scale* draws every file at one
    zoom with a ruler in its pixels, the heights in a gutter left of the sprites; *same height* scales each to the tallest. A character with a
    set standing height has a dashed line at that height across its sprite and a bracket from its
    measured top with the signed difference in px (*−20*), in warn when off. On the right the one table
    (`DataTable`, `.lineup-table`): character (with *left, mirrored*, *only left*, *no walk yet* under it), stands
    (the measured opaque px), set (or *not set*), fps, frames, and *set from file*, which saves the
    measured height as the character's `standing_height` through `characters/save`; a note says
    the middle pace and what stands and set are. A character with no file is an `EmptySlot` on the
    floor offering *assign…*. With no animation file at all the tab is the one empty state, centred.
  - *every animation*: a floor per anim type the cast requires or has (the matrix's columns), the
    cast's names across the top (role, and the set height), sorted by the order (by height, the
    tallest of its animations). Each cell is the character's sprite for that type facing the way,
    all at one zoom, with *N px · fps* in its corner (warn when off); where there is none, a
    dashed `EmptySlot` saying *required* or *not in template*. A row's head says *k of n* made (n:
    the cast characters it is required of or made for; danger at none). The anim type picker hides.
    A cast that requires no animation shows the one empty state (*no animation required yet*).
  A click on a sprite opens the player; on an empty cell of *every animation*, the slot's drawer.
- **Relations** (`relations.tsx`, TODO canvas 2026-11-17, R1; the model in [catalog](../catalog.md#relationships)):
  who is whose mother, sister, rival or mentor, the characters on one map, worked like a board
  (TODO canvas 2026-11-20, R1-R3). The toolbar (`.cat-tools`) holds a filter chip per group of
  kinds (*family*, *friends*, *mentors*, *rivals and enemies*, *serves*, *other*), all on at first,
  one off hiding its ties (not remembered), then *tidy* and *relate two…* (`RelateForm` with both
  ends to pick). The map (`relation_graph.tsx` `RelationGraph`, on
  `shared/plane.ts`: wheel zoom, drag to pan, drag a card to move it) has a card per character
  (portrait or initials, name, role) and a curve per tie: family solid, a friend or an ally
  dotted, a rival or an enemy dashed, a mentor and who serves whom solid with an arrow at the
  `to` end; a tie both ways has no arrow and ⇄ in its chip (`shared/relation_kinds.ts`, which the
  board draws its ties with too). Cards stand where they were dragged (pref
  `catalog.relations.places`, by character id), the rest in an automatic layout of the whole
  cast (`relation_model.ts`, so a card stands still when another comes or goes); *tidy* forgets
  the places. A click on a card opens the character; a
  click on a tie's chip or line picks it, and the side panel (`TieEditor`) edits it: *A ⇄ B* (or
  *A → B*), *a tie kept in the catalog*, kind (`SelectBox`), label, *both ways / one way*, the
  note (`TextArea`, markdown), *reverse* and *remove…* (`ConfirmButton`). Each change is saved
  as it is made (a label or a note when it is left) and the catalog read again. With fewer
  than two characters, an `EmptyState`. The board's parts, shared (`shared/plane_parts.tsx`,
  `shared/minimap.tsx`):
  - **drag to relate** (R1): a card pointed at shows the board's relate dot (`.bd-relate`) on its
    right edge; dragged, the board's dashed line (`.bd-ghost`) follows and a card under the
    pointer rings; let go on a card, a `ContextMenu` (`relation_menus.tsx`) headed *A → B* lists
    the kinds, each with its line, and *with a label and a note…* (*relate two…*'s form with both
    ends filled). A kind saves the tie one way (`POST /catalog/relations/save`) and picks it, so
    the editor opens on it. A refusal (`relation.exists`, `relation.same_ends`) is the banner's.
    *relate two…* stays.
  - **box, menus, minimap** (R2): shift-drag on the plane draws the board's box (`.bd-box`); the
    cards it touches are selected (shift-click adds or drops one) and dragged together; a click on
    the plane clears. A right-click on a tie's line or chip: *kind ›* (the kinds, the current
    ticked), *reverse*, *both ways* (ticked when it is), *label and note…* (picks it), *remove…*
    (`RemoveDialog`). On a card: *open the character*, *relate to…* (the form, from it), *take
    off the map* (*take N off the map* on a selection). The board's minimap in the corner.
  - **cast** (R3, `relation_cast.tsx` `CastList`): beside the map while no tie is picked and
    the form is shut, *cast*: *find a character* and a `ListRow` per character (portrait, role,
    *· on the map* and greyed when on it) with *put on the map* / *take off the map*. A row
    dragged onto the plane puts her there; onto a card, beside it, and the kind picker asks the
    tie. Who is on the map is the pref `catalog.relations.cast` (`{added, removed}`): a character
    tied to another, or with a kept place, is on it unless taken off; one put on stays.
- **Backgrounds** (`backgrounds.tsx` `BackgroundsTab`, the frame above: the areas in the list with
  *find an area* and a status filter, the chosen one in `background_areas.tsx`). The matrix
  (`AreaMatrix`, coverage's *backgrounds*): areas down the side, layers across the top, each cell the
  status of that layer in that area, in the same grid as the matrix. A layer preset applied to an
  area makes one background to draw per layer; layers can be added one by one; variants (night, rain)
  are rows of their own and a cell shows the lowest.
- **Variations** (catalog.md, Variations and items; variations canvas 2026-11-17, S1 + S2, C1-C3):
  the looks view is gone: each look became a variation; the list, the head,
  the family strip and a variation's details are under *Characters* above. A variation's **sheets**
  view (`sheets.tsx`, `sheets_variation.tsx`) shows its own types as a base's cards; a type it
  follows as the base's card, dashed and faded, the base's slots shown only, a `FollowsMark`, *not
  needed* (its requirement removed, `POST /catalog/requirements/set` `remove`) and *make its own*
  (a planned row in each of the base's directions, `POST /catalog/animations/save` with the
  variation's id: the type is its own from then); and a type it does not need as a slim row with
  *needed again* (`default`). The line over them says *<name>'s own sheets; where it has none, the
  base's plays (shown faded).* The play / sheet switch gains **the family** (C2,
  `family_grid.tsx`) for a character with variations or one: a row per base and variation
  (portrait and name, a click opens it), columns *picture*, *gallery*, each animation the base
  requires, *sounds*, *scenes*; a cell is its own (*own · planned*, *own · 2*), missing, *not
  needed*, or the base's (a `FollowsMark`, *base*, or *base: missing*), whose menu offers *make its
  own* and *not needed*. Not remembered. The reel, sides, sounds and line-up read a variation's
  row of the matrix and play the base's rows for a type it follows (`ownerOfType`,
  `variation_model.ts`).
- **The variation bar** (`variation_bar.tsx`, dialog review 2026-12-17): an ask bar docked at the
  foot of the catalog's view (`VariationDock`, `.ask-float` in `.cat-view` under `.cat-body`, over
  the page as the ask bar sits in assets; it closes when another tab is chosen), with her portrait and one line of words, *<base>, but…*.
  *render N* makes the variation (named from the words' first part, three words at most,
  `nameFrom`; renamed in its details; it owns nothing from the start), then puts the edit of her
  portrait on the line as a change the pipeline's enhancer writes a prompt from (`BAR_MODE`, not her
  prompt rewritten) with `portrait_of` = its id, and chooses the variation. The chip opens how it
  renders (`AskHow`); ComfyUI down says so where the chip was. With no portrait on the base the bar
  says so and offers only *other ways…*, the dialog below, which has the other ways to start and
  what it owns.
- **A new variation** (`new_variation.tsx`, variations canvas 2026-11-17, N1): the variation bar's
  *other ways…* opens it (made under the base). It is the
  variant dialog aimed at a variation (the parts of `shared/edit_pictures.tsx`), a dialog session
  drawn by the shell: *a new variation · <base>*, titled *new variation of <base>*. A tool, 1120 wide
  (approved 2026-12-19, D24; `TwoPane`): *start from* heads the left, the pictures that go in on the
  stage under it (from her picture, the pipeline's pictures with their node names, a reference a
  slot with its switch, `SlotStage` as edit with a pipeline has it; from items, her picture and the
  item's, each with its caption and the node it goes into, as the board shows: *picture 1 · her
  picture* / *Load Image · 470*, *picture 2 · the item, lantern* / *Load Image · 475*, the item's
  node the first reference left with nothing, `lookSlots`); name and prompt lead the 320 column, the pipeline and its options close it; the
  foot is `DialogFoot`. *start from* chooses *her picture* (her portrait
  through the edit pipeline, her own prompt in the box to change, presets *fire form*, *spirit
  form*, *crystal form*, *winter coat*, *battle-worn*, *younger* that add their words,
  `model_prompts/variation/`, and name an unnamed variation), *a picture I have* (a kept picture
  chosen with the portrait picker becomes its portrait; nothing is rendered), *items* (her portrait
  and an item's picture as one set, the look instruction) or *a recolour* (recolour opens on her
  portrait with *a variation in the catalog* ticked; it makes the variation, named by the look; one kept from before as "<character> · <look>"
  is filled in and answered by that name). A
  *name* and *its own from the start* (chips of the base's required types; each ticked gets planned
  rows in every direction, the rest follow the base) go with the first three, and a line says a
  different person is a character of their own, made with *+ character* (the name's hint). *render N* makes the variation
  first (`POST /catalog/characters/variation` with `own`), then puts the edit on the line with
  `portrait_of` = its id, so the server gives it the first picture as the render lands; the dialog
  closes and the jobs pill follows it (*see the pictures…* leads to assets, to review, tagged
  `variation`). Closed before it is made, the dialog keeps the name, the words, the ticked types,
  the item and the picture chosen, by the base (`variationDrafts`), until the variation is made.
  Asked again after a failed render, the variation already made is used. *make the
  variation* (a picture I have) makes it at once. With no portrait on the base, the render ways say
  so and offer *a picture I have*.
- **Assets** (`assets.tsx`): everything that is not a character or a background. Asset types are an
  editable tree (Sprite > Prop > Furniture), each with the status a new asset of that type starts as.
  An item (filed under Item, whatever that type is called now (`item_type_id`), or under a type a
  slot takes, or given a slot; looks canvas L2) shows in its drawer its picture with
  a grip to drag (where a hand holds it), *held in / worn on*, *usually* attached or drawn in, its
  layer, *who holds it* (a chip each, a variation by its full name) and *give it to…* any
  character or variation (`item_fields.tsx`, `POST /catalog/characters/items/save`).
- **Gaps** (`gaps.tsx`): every slot, background and asset not approved, grouped by who it is for,
  blockers first, in the one table (`DataTable`, `.cat-gaps`): each owner's head is a group head
  across it (avatar, name, *N to do*, *N must*, a ring, a chevron) that folds its lines (*collapse
  all* / *expand all* in the toolbar), and a click on a line opens its drawer; directions in compass order, slots of one animation with one
  status folded into one line (`left, right`, `all 8`); a line with linked slots says `next: cutout`.
  A variation's own slots are a group of their own ("Fox · Fire"), in its base's scope too.
  With nothing to list, the one empty state centred: *nothing to track yet* or *nothing is missing*.
  The same list is the hand-off for an artist (*hand-off…*, the dialog named *hand-off*): Markdown or CSV (`GET /catalog/export?format=,
  group=, include=, scope=`), chosen as two chips captioned *format*, the chosen one's hint on
  what the file is (a page with a table per group; a row per missing thing, for a spreadsheet),
  above group by, include and scope (desktop look canvas 2026-12-04, G). It is a chooser (dialogs,
  one set, 2026-12-19), titled *export the hand-off*: the preview fills the left, the choices are the
  right column; the foot is close, *copy* and *download .md*.
- **Setup** (`setup.tsx`): the lists the rest is built from (animation types, requirement
  templates, layer presets, item slots in `setup_slots.tsx`), auto-tag rules (`tag_rules.tsx`), and a backup of the whole catalog
  (dump / restore). Each list (TODO canvas 2026-12-19, ok-k6, ok-a2) is a head (its name, what it is
  for and its count, a tonal *+ noun*) over the one table (`SetupTable` on `DataTable`, small rows;
  animation types: name, group, plays, frames, fps). A click on a row opens it in the row
  (`DataTable`'s `replace`): an animation type's values become controls in their own cells, the
  other lists' forms span the row; a foot under it says *cancel* and *save*. *+ noun* opens an
  empty one at the top (`lead`), whose foot says *add*. Nothing is written until that save. A row's
  ⋯ holds *move up* and *move down* (animation types, the order every character's list follows)
  and *remove…* (red), which asks with the shared remove dialog, saying what still uses it
  (`RemoveAsk`, `fields.tsx`); remove is never in the form.

Drawers (each a `ui/drawer.tsx` `Drawer`): every one keeps what was typed and not saved, as a character's form does
(`createDrafts`, `lib/unsaved.ts`): closed, or another thing opened in its place, it opens on it again; its head says
*not saved* with *revert* (`Unsaved`, `fields.tsx`) and a reload asks. Saved, removed or reverted, it is forgotten; a new asset's
or background's is kept by the type or the place it was asked for; a thing removed takes along what was typed into what goes
with it. `cell_drawer.tsx` edits one animation of one owner for the directions picked on a compass
(what is typed applies to the picked directions, which are kept with it; nothing is written until save). The form shows what the picked directions share, a
field they differ in being empty and saying *mixed*, and only what was changed is sent, so each direction keeps its own of the rest
(one with nothing saved yet starts on the type's suggested frames and fps). It has a stage strip,
*open in pick / edit / sheet* (the next stage's step by its name: the sheet and
animation stages are both the sheet step), and once every stage is reached *mark approved*, which changes the status alone.
`item_drawer.tsx` does the same for a background or an asset. `link_field.tsx` attaches a file the
workbench already holds, by pointer only: a library entry or a frame set of a known project; choosing
is the shared picker (`pickers.md`) with library and frame sets, starred first, and nothing is linked until *use*; a target that is gone
shows as broken, never dropped. `portrait.ts` holds the library once so a star shows everywhere; views that mount together share one read.
The cell drawer also has a *sheet* and an *animation* link (`kinds` narrows the picker to that library
kind); with directions that differ it says so.

**Change view** (`shared/rotate_dialog.tsx`, *rotate* in the code, as in the [assets](assets.md)): a character with a
portrait has a *make ▾* menu beside the portrait's *change* (moves canvas 2026-11-02,
M5; make from canvas 2026-11-15, 1C): the make list (`shared/make_list.tsx`), the entries a
tile's menu has, under *make from this picture*: *edit…*, *change view…* (its line:
the other sides of the portrait, as references) and *make moves…* (its line names the moves the
character owes). A portrait that is not a picture in assets (a file, a board picture, a link that
no longer resolves) keeps the entries, disabled, each saying *the portrait is not a picture in
assets; link one from assets first*. Make moves (see [assets](assets.md)) is for the character: the owed anim types ticked, *from the catalog* offering its description as the words said in every move, the clips tagged with
its name, the moves assigned to it, and *open the sheet →* opens the sheet's frame set in the open
project. For change view the portrait is copied into the
open project's `references/` (`POST /generate/sources/keep`) and each side chosen on the compass is
an `edit` render of it, labelled `<name> · <side>` and tagged `rotate`, the side and the name. The
picks are *add N to <name>'s references*: `POST /catalog/characters/add-references` keeps each
render in the library (one already kept is reused) and puts it after the references the character
has, leaving one it has where it is.

**Make the missing directions** (`directions.ts`, `DirectionsDialog`): when a character's cell has
a direction linked to a frame set and others with none (and not approved), its drawer offers
*make N more ▸*. The dialog lists every direction: the ones it has, then each missing one made by
**mirror** (its opposite flipped, `frames/mirror` with `source`; only when the opposite has a set),
**edit + clip**, or **skip**. Edit + clip has a view instruction (`seen from behind`, `seen from the
front`, side and three-quarter views by direction, in the words change view uses: `shared/views.ts`,
with the game's camera when its view is set) and a clip prompt (prefilled from the character's
description, the anim type and which way it moves; *draft with the writer* asks `POST
/prompts/motion`), an edit pipeline (image, takes a picture; shared with edit with a pipeline's pref) and a
clip pipeline (video, takes a picture; pref `directions.clip_workflow`), a start frame (frame 1 by
default), the views' background ([generate](generate.md)), snap the views to the set's colours, and tag the clips. The steps:
1. *make right, render the views*: each mirror is made at once and linked into its slot as
   `needs_review`; each edit + clip direction puts an `edit` render on the line (the start frame, 4
   seeds, labelled `<owner> · <type> · <direction> · view`).
2. *you pick*: each direction's four views as they land; tick one (result tiles, as change
   view's: a click enlarges, *compare N…* lays them side by side; see [assets](assets.md)).
3. *render N clips*: an `edit` render of the picked view through the clip pipeline, labelled
   `<owner> · <type> · <direction>` and tagged with the three, linked to the view as its start frame;
   the slot is set to `in_progress`.
4. From the clip on it is the build steps by hand (build sprites, pick, cut out, the sheet onto the
   slot), which is where the slot gets its frame set.

The renders go on the line of the project the linked set is in: when another project (or none) is
open, the dialog first offers *open <project>*, which makes it the open one and leaves the catalog
shown (`app/navigation.ts`, `openProjectAt`). Closed between steps, the dialog opens again where it was (kept by
owner and anim type, `shared/edit_render.tsx` keeps each render by a key); a reload forgets the
steps, while the renders stay in assets. The dialog is a wide tool (dialogs, one set, 2026-12-19)
titled *make the missing directions of <owner>'s <type>*, each step closing on the one foot: what
starting does on the left, then cancel and the step's yes.

**Playing** (`shared/anim_play.tsx`; read in `anim_decode.ts`, timed in `anim_clock.ts`): the browser decodes a gif, apng or webp (`ImageDecoder`)
into frames with their own durations and measures the opaque box; a view's sprites share one
clock (`usePlayback`, `PlayBar`: play, step, speed, zoom with *fit*, what is behind, remembered).
Where the browser cannot decode, a sprite is the file in an `<img>`, on its own clock. A click on the
reel's stage or a line-up sprite opens the **player** (`shared/anim_player.tsx`, wrapped for a slot by
`slot_player.tsx`): one file big, frame by frame, onion skin, pixel grid, there and back, a strip of
the frames with their ms that scrolls to keep the one shown in view, one speed in its row (½× 1× 2× scale
the file's own timings, 6–15 fps plays every frame alike; preview only), the character's other animations and
directions, and *open the slot*, *assign another file…*, *open in the scene →* (as the reel's, disabled
for a slot that is only an animation file), *open its animations* (animate). It is built on
`shared/viewer_shell.tsx`, as the lightbox and the frame set viewer are.

**Assign an animation** (`shared/assign_menu.tsx`, `AssignMenu`; dialogs canvas 2026-12-17): a slot's
own button settles who, which anim type and which direction, so it opens a menu and a pick assigns,
replacing what the slot pointed at. It lists the animations of the 8 newest sheets, at most 10, each
with its sheet's thumbnail, sheet, frames and fps; one called like the anim type comes first and the
one assigned now is ticked. Under them *make a sheet from a frame set…* goes to the sheet place and
*all sheets…* opens the dialog below, which also opens by itself when no sheet has an animation.

**Assign to the catalog** (`shared/assign_dialog.tsx`, `AssignDialog`): a library sheet, and one of
its animations, becomes a character's (or an asset's) anim type, for the directions chosen. Opened
from a library tile's menu, from the sheet page's *this set ▾* (the newest sheet saved from the
set), from *+ assign to any anim type*, the slot player, and the menu's *all sheets…*. What the opener does not know is chosen there: the sheet (an inline
picker of the library's sheets only; a gif is a preview of one of their animations, not a choice),
then its animation (chips `run · 4 · 12 fps` from `GET /catalog/sheet-animations`; the one called
like the anim type, else the first, is picked, and who else uses it is said), the owner, the anim
type (each with its status), the directions. A `tool` dialog in two panes (Dialogs, one set,
2026-12-19): the picker or the file on a stage on the left, the choices on the right; the foot says
*2 idle slots of Moss Imp* and the button *assign to 2 slots*. An animation file handed
in by a library tile is still assigned as the slot's animation file. A direction already pointing
at another file, or another animation of the sheet, is named, and the button becomes a red
*replace 2 slots*. *make another on this sheet →* (drawn on E2) is not built.
- **Could not read**: when the catalog cannot be read as the place opens, the page is a
  `CouldNotLoad` (*the catalog could not be read*, the reason, *try again*); a failed read after a
  change, with the catalog shown, stays a toast (desktop look canvas 2026-12-04, A4).

## Game export (`shared/game_export/`)
Packs the catalog's approved animations into the game's folder. D11 (approved 2026-12-19): a
`tool` dialog (1120) in two panes. On the left, tabs: *sheets N*, *sounds and lines N*,
*assets.json*, *sounds.json* ([the sounds'](#the-sounds-in-the-export)).
The first is the sheets' list, scrolling on its own: its bar is *which sheets* (approved, + to review, all)
as a `Segmented`, each choice with how many sheets it would list (the plan's `which_counts`, counted
with the other options as they are, a followed type's copy a row only with *write what one follows*), *N ready · M held back*, and *hold back sets whose height drifts* at its end; then
a row per sheet (tick, portrait, id, files, size, *in the game*, a state badge) and the first sheet
held back with how to export it anyway. *in the game* is the plan's `write` for the row: *new*,
*update* or *changed*, empty until a folder is chosen. With no row the empty state stands where the
list would, under the filter it names. *assets.json* is the manifest the export keeps. The right
column (320), in the order it is decided: engine (those that write sheets, from
`GET /levels/engines.json?writes=sheet`: Godot, Unity; then plain), as chips captioned *engine*, the
chosen one's hint saying what it writes (*each sheet as a SpriteFrames resource*), game folder (for Unity with the hint that it is one under
the project's `Assets/`),
*files changed since the workbench wrote them* (only while some are, `ConflictChoice`, with how
many), *also*: frame data (pivots, boxes, points), an `assets.json` manifest, and the sounds; under *more*
(`MoreFold`, its line the pattern): the id pattern
(`{character}/{variation}/{animation}_{direction}`; `{variation}` is empty for a character with no
variations, so its ids are as before) and the variations. The foot (`DialogFoot`) says what is new,
to update and changed in the game, or that nothing outside the game's folder is written; the commit
is *export N sheets*, or *export N sheets, N sounds*. A
variation's own sheets go under its folder (`snow_fox/fire/walk_down`); a type it follows is named
in the manifest under it, pointing at the base's sheet, or written again under its folder with
`write_followed`; one it does not need is never written. Under the pattern (its hint names
`{variation}`), *variations* chooses *each its own folder* or *the base only* (`variations`: `each`,
`base_only`), and *write what one follows from the base too* (`write_followed`, off; disabled with
the base only) copies a followed type's sheet into the variation's folder. A row shows its
variation's portrait; a copy says *the base's, copied* and a base row the variations that follow it
uncopied (*followed by Ash form*), with the link mark the coverage's followed cells use (variations
canvas N2). An attached item is not exported yet. A sheet
is held back (unticked, and says why) when its frames' height drifts from the character's (an
animation whose type loops only, as in the line-up and the reel: a jump, an attack or a death is
meant to stand taller or shorter, so it is neither held nor noted for it), when the animation its
slot names is not on the sheet or a frame of it is not in the set (*animation not found*: ticked, it
is written with every frame, never so without a word), or when its set, or the version of it that is
meant (*v3 of its set is gone*), is gone; one that has frames to pack can be ticked anyway. With no row, the empty line names the cause by *which sheets*:
no animation made from a frame set is approved yet (a status is set by hand, so this is the usual
one), none is approved or to review, or, under *all*, none is linked to a frame set. With a folder chosen, a sheet whose file was changed in the
game since it was exported says *changed in game*, one whose file the workbench never wrote *not
written here*; the dialog then counts them and asks *keep the game's* (the default) or *replace*,
under the caption *files changed since the workbench wrote them*, as the level's export does
(`ConflictChoice` in `shared/exportdialog.tsx`). The foot counts
the ticked files: new, to update, changed. A sheet whose bytes are the same is not written again.
Nothing outside the game folder is written (an id is `a-z 0-9 _ -` parts). Plan and write both
run on the server (`POST /catalog/export/game/plan`, `/catalog/export/game`, `features/catalog/exports/game.py`). A slot that names
one of its sheet's animations exports that animation (its frames in its order, its milliseconds
and loop, read from the library sheet's atlas), and `assets.json` names it (`"animation": "walk"`);
one that names none plays every frame at the slot's fps. **Which frames**: a slot naming an
animation packs the version of the set its sheet was packed from (the atlas's `source.dir`), what the
sheet plays; any other the version its link names, else the set's current one, as every place shows
it. The row's count, size, height, pivots and boxes are read from that same folder
(`_frames_folder`; `catalog_links.linked_frames` for the readers with no sheet: a character's sizes,
a level's pictures). A set from before versions, not opened since, is read as opening it would show
it (`chain.shown_frames`), without reading it in. Each exported sheet carries one animation,
named after its id. A row's state and note come with `said`, a stable key for each (a slot's
status, `set_gone`, `height_off`, `id_taken`, `changed_in_game` ...) and the values their English
is built from; the page words them (`shared/game_words.ts`) and says a key it does not know
in the server's English.

### The sounds in the export
The sounds in use and the lines recorded go along, with a `sounds.json` (canvas 2026-12-29, A;
https://claude.ai/artifact/VX6cRJU3GXWaD2rB1QTHBr). *also* has *sounds and lines, with sounds.json* (*sounds, …*
while the sound place is off and the game has sounds but no recorded lines), on until the person turns it off for this game; off, both sound tabs go.
It is `sounds` in the body of both routes and in the game's own kept `export.game`, which the Godot
tab's switch and the sync read too; another game's choice is not taken over. It is offered while the sound
place has a side turned on, or the game has something to hear, or it was turned off
(`soundTabOf`, `shared/game_export/sound_model.ts`). The ticks are `only_sounds`.
([What goes and what it is called](../catalog.md#export).)

The tab is the sheets' table with a group per folder (`TableGroup`): a character's, *outside a character*,
a dialog's, a character's lines outside dialogs; a group folds, and says the folder and how many of it go
(*3 of 4 lines*). A sound's row is its name, its file with how many takes, when it plays (*from frame 3*,
counted from 1; *as it starts*; *by name*; *loops*), *in the game* and its state; a line's is its words. A
state's badge is a word or two and its title says all of it: *past the end*, *its words changed*, *recorded
before a change*, *its file is gone*. A line recorded before a change is not ticked, and the line under the
table says the first one held back and why. What has takes and none picked is no row: the bar
counts it, with *pick in sound →*, which closes the dialog; with nothing else, that is the empty state.
The toast counts what was written and what was the same (*wrote 4 sheets, 14 sounds, assets.json and
sounds.json to knight-quest*).

The sound place opens the same dialog on this tab ([sound](sound.md)).

## Auto-tag rules
`prompt contains fox -> tag fox`, on prompt, label, project, kind or size. A rule runs when a render
is kept to the library; *run on kept assets* runs them again over what is there. Tags are only ever
added.

## State
- All data is behind the catalog service; **every change goes to the server and the whole catalog
  is read again** (`useCatalog`), so the matrix, gaps and tab counts always agree. Held above both
  the tab row and the page.
- Status is set by hand; building a sheet does not move it. "Missing" is derived: a required slot
  with no row. A removed requirement keeps an existing row, shown as `extra`.
- A change to an entity needs a new alembic revision (a test compares model and migrations).
  Prompt-library tables share the file but are outside the catalog dump.

## Routes
`features/catalog/routes/catalog.py` (reads: `catalog.json`, `framesets.json`, `frameset/thumb`, `characters/{id}/
sizes.json`, `characters/{id}/portrait-height.json`, `standing.json`, `coverage.json`, `gaps.json`,
`history.json`, `removal` (what removing a character or an area takes with it and leaves without it);
`export`, `export/game[/plan|/licences]`; `game` (how the game is seen); the Godot
sync, `export/godot.json`, `export/godot/art`, `export/godot[/plan]`, is
`features/catalog/routes/godot.py` ([game](game.md), ADR 0006),
`dump`, `restore`, `sheet-animations`, `played` (what a library sheet or animation file plays, by
its library id: a sheet's named animations and the frames of one, for a place that draws it live,
such as a picture on a board; `played.py`); a `save` and `remove` per kind: anim-types (and `reorder`),
templates, characters (and `from-images`, `add-references`, `refs/update`, `refs/remove`, `boards/add`, `boards/remove`, `sound-tab`, `items/save`,
`variation`; a save's `sounds` replaces the list), item-slots, animations (and `assign`), scenes, areas, layer-presets
(and `apply`), tag-rules (and `apply`), backgrounds (and `from-images`), asset-types, assets (and `from-images`), relations (a tie between two characters); `requirements/set` and
`apply-template`). Bodies are in `catalog/models.py`.

## Code map
- `static/stages/catalog/*`, `static/shared/catalog_status.tsx` (statuses, rings, pips, roles, layer types)
- A tab past 250 lines is a file and its parts beside it: `characters.tsx` (`character_model.ts`,
  `character_details.tsx`, `character_requires.tsx`, `character_links.tsx`; the gallery `gallery.tsx` with
  `gallery_panel.tsx` and `gallery_model.ts`), `lineup.tsx`
  (`lineup_model.ts`, `lineup_check.tsx`, `lineup_every.tsx`, `lineup_head.tsx`), `reel.tsx` and
  `sides.tsx` (`reel_model.ts`, `sides_model.ts`, what each draws), `sheets.tsx` (`sheet_slot.tsx`, a card's slot; `slot_menu.tsx`, a slot's menu); a drawer or tab past it the same:
  `cell_drawer.tsx` (`cell_drawer_parts.tsx`, `cell_sounds.tsx`), `gaps.tsx` (`gaps_export.tsx`, the hand-off dialog);
  a character's sounds: `sounds_model.ts` (the draft list), `sound_parts.tsx` (add, the library's
  tracks, a sound's row; `TrackLine` is `shared/track_player.tsx`'s), `sounds_view.tsx`
- `static/stages/catalog/fields.tsx`: what every form is made of (captioned field, status, priority,
  notes, tags, the red-text *remove…* (`ConfirmButton`, `usedBy`; a character's and an area's is `shared/catalog_removal.tsx`), save / cancel, the setup lists); `shared/assign_dialog.tsx` (with `assign_model.ts`)
  `useAssign` opens the assign dialog from the reel, line-up, sheets and the slot player
- `catalog/` (`db/`, `repository/`, `coverage.py`, `vocab.py`, `seed.py`, `tag_rules.py`,
  `library_query.py`, `models.py`, `migrations/`)
- `features/catalog/{catalog_service,catalog_links,catalog_assign,character_sizes}.py`,
  `services/catalog_database.py`, `features/make/character_use.py`; `features/catalog/exports/game.py`
  (the game export), `exports/sounds.py` (its sounds) and `exports/handoff.py` (the hand-off);
  `static/shared/game_export/`: `dialog.tsx`, `use_export.ts` (its state, plan and write), `options.ts`, `sheets.tsx`,
  `sounds.tsx` with `sound_model.ts`, `rows.tsx`, `side.tsx`, `said.ts`; the words are `shared/game_words.ts`
- `static/stages/catalog/directions.ts` and `directions_dialog.tsx` (with `directions_runs.tsx`; make the missing directions), `static/shared/edit_render.tsx`
  (an `edit` render followed by a key, and its tiles), `static/shared/rotate_dialog.tsx` (with `rotate_ask.tsx`, `rotate_pick.tsx`, `rotate_model.ts`) and
  `views.ts` (change view, and the eight sides' words), `static/stages/build/moves.tsx` (make moves)
- Tests: `tests/catalog/`, `tests/e2e/catalog/` (`test_missing_directions.py`; the reel, line-up,
  player, open in scene and the sides in `test_catalog_playing.py`; a scene's card and drawer
  playing, and layers making a set, in `test_catalog_scenes_play.py`), `tests/e2e/gallery/test_rotate.py` (change view, from a portrait too), `test_moves.py` (make moves, from a portrait too); the game export's are
  `tests/export/test_game_export.py`, `tests/export/test_sound_export.py`,
  `tests/e2e/export/test_game_export.py` and `tests/ui/unit/game_export_model.test.ts`.

## Decisions and open
- 2026-11-20, TODO canvas (https://claude.ai/artifact/Lfa5xtupA496bcdnTvDx27), row R: R1 + R2 + R3
  built (TODO 8, the relations tab works like a board). The board's relate dot, ghost line, box
  and minimap moved into `shared/` and the board draws them from there; the board's own pointer
  (`canvas_pointer.ts`, with its pen, groups and resize) stays its own, the relations map's drags
  are `shared/plane_drag.ts`. The box takes shift (the map pans when dragged, as the story's maps
  do); who is on the map is a pref, no schema change and no route changed.
- 2026-11-17, TODO canvas (https://claude.ai/artifact/SmEEXN2MouBnJ7btxh9LR5), row R: R1 (the
  relations tab), R2 (a character's relations view) and R3 (the board shows the catalog's ties
  between cards, [board](board.md)) built together. The catalog owns a tie; the board never
  keeps one. A tie's kind is drawn as its line, not a colour ([decisions](../../design/decisions.md)).
  The canvas's `RelationRow` is the shared `ListRow`. Not built: the note sent to the writer with
  both characters (the story's writer does not read ties yet), a tie picked on the board, the
  filter chips remembered.
- 2026-11-17, character gallery (canvas https://claude.ai/artifact/SmEEXN2MouBnJ7btxh9LR5, Round 2,
  G2a): references gain a role and a caption and become the character's gallery; only references
  are sent to a render. Its *export…* (a zip of the promotional pictures with their captions,
  through workbench-export's rules) is left for later.
- 2026-11-13, scene + sheet animate controls canvas (https://claude.ai/artifact/MLVWGWDS26dGAm4NevsYAT),
  C1: a scene's composed file plays on its card while pointed at, and in a player at its drawer's
  top; compose's save keeps a library copy (`anims/<game>-<set>.<animation>-compose.<ext>`, with
  its manifest and layers file) and offers it to the catalog as a scene, new or the one it came
  from. Since the build places rethink (2026-11-17) the page no longer saves a composed file, so
  that offer is gone, and since 2026-11-18 the route too (`compose/save`, review BE-U1): scenes
  are kept, not made from layers. A playhead on the cards' ruler was not built: only the drawer's ruler shows one.
- 2026-10-29, sides (same canvas, its *sides* row): A (each side where it faces) with P2 (the
  game says how it is seen, side view, top-down or isometric, set once in game › about, not per
  character). B (a turnaround floor) and C (directions by animations) were not picked.
- 2026-12-22, *Reel, sheet cards and strays* canvas https://claude.ai/artifact/AGq8XE5ZR9MD7tpmjruUWp,
  R2 (tiles and a stage): the floor strips of 2026-10-29 ran off the page with a dozen animations, and gave
  none of them room.
- 2026-10-29, reel canvas https://claude.ai/artifact/4BRtyJ7PBrVyhVkbZQGqRV: C (all on one floor)
  built with the shared play bar, until 2026-12-22; open in scene added. The canvas's *rows / stage /
  floor* switch was not built. The reel's Czech is `cs/catalog_play.js`.
- Add to the catalog (2026-10-28, canvas C4): one dialog makes a character, an asset of a type or
  a background from pictures, wherever *make character…* was offered (`shared/make_dialog.tsx`, see
  [assets](assets.md)). An asset or a background links one picture, its `source`, so
  `assets/from-images` and `backgrounds/from-images` keep only the one chosen (`portrait`) in the
  library; a background takes `area_id` or `area_name` (a new area). The kinds come from the
  catalog (its asset types, the layer types), so a type added in setup is offered at once.
- Game export and the level's export to Godot write one way (2026-10-25): both go through
  workbench-export's `GameFolder`, a sha256 ledger of what was written. The game export's ledger is
  `.workbench.json` at the folder's root, a level's beside its scene. The *replace existing files*
  switch is gone; `replace: true` in a body still means `conflicts: replace`. A game exported before
  this has no ledger, so its sheets read *not written here* until one export replaces them.
- Make the missing directions (feature ideas canvas 4A·3, 2026-10-24) is built on edit with a pipeline:
  no turnaround, one edited frame starts an H3 clip, since a walk seen from behind is not the side
  walk turned. Not built: the job pill's *needs a look* when the views wait, a pick kept in the
  character's references, the clip's own length and loop knobs (the pipeline's saved values are
  used), building sprites from the clip and linking the slot without a hand. Untried on a real
  ComfyUI and LLM.
- Change view (rotate character canvas 2026-10-27, 2A; *rotate…* until 2026-11-01) adds a portrait's other sides as references,
  not as animation slots: the views are of the still, while a slot needs frames of a movement
  (that is still the missing directions' clip). Only a library portrait's view can be changed; one that
  is a frame set cannot yet.
- Catalog redesign canvas drawn, nothing picked.
- Character references and make-character (1B menu, 1A, 1C, dialog 2B) built (4a93011).
- Game-asset boards 1 (size) and 2 (anchors, game export) built (9cd4dcd); **3** (palette, style,
  pixel art) and **4** (tiles, scene, expressions, 9-slice) designed, unbuilt, not picked.
- Sheets per animation, assigning a real file to an anim type, and scenes (sprites + sound cues):
  canvas https://claude.ai/artifact/MwULbBz7jkq8S54dJSv9po, all boards taken, built step by step.
  Step 1, the data: a slot's `sheet_ref`/`anim_ref`, and `scenes` with their layers
  and cues, saved through `scenes/save`. Step 2: a pack or animate save fills a slot's empty
  sheet or animation link, and the stage pips read the links first. Step 2b's route,
  `animations/assign`, puts a real file on an anim type. Step 4, the page: the sheets and scenes
  views, the drawer's links and the assign dialog. Still open: step 3 (compose's sound row, E1 by
  default, writing the cues; postponed 2026-10-23), step 5 (game export of scenes), assignment chips on library tiles,
  *+ new type* in the dialog.
- 2026-10-23, sheet-first flow board E (https://claude.ai/artifact/UV1uFaKL6fnApLjU4CjLC2, E and
  E2): a slot's link is its sheet plus `anim_name`; `anim_ref` is that animation's
  preview file, or a slot's from before. Storing an animation on the sheet page names the set's
  slots of the anim type called the same, or every slot when the set feeds one anim type, and a
  rename there follows; an animate export fills `anim_ref` only for the slots that name that
  animation. The stage pip *animation* reads `anim_name_ok` (the sheet still carries it).
- Animation viewer canvas https://claude.ai/artifact/WD4mWT87uAzVjAX2vnWbYC: A (reel), B
  (line-up) and D (player) built; C (coverage in play mode) not picked. Area backgrounds behind
  the sprites (drawn as *Forest ▾*) not built.
- Readiness stages on matrix cells (4a379a5); a character's standing height as a target in pick,
  edit and normalise (e1e4901).
- 2026-10-23, UI unify 3 (https://claude.ai/artifact/4MNit1AZ4G2fgZgtBE8KQN): every page's head is a `PageHead` on two lines (title and
  what it is, then its filters and tools; gaps' two rows became one tool row), an empty page an
  `EmptyState` (centred, icon, one action). A delete asks first only when something uses the item,
  and says what: an animation type its animations and templates, a template its characters, a
  character its animations and variants, an area its backgrounds, an asset type its assets, a
  background or asset its linked file, a scene its layers and sounds. Layer presets and tag rules
  are used by nothing once applied, so they go at once (6B; A "always ask" and C "undo" not picked).
- 2026-10-23, TODO canvas (https://claude.ai/artifact/HgppAxDjc6D1BtUgLLUATV), 4A: every catalog remove is a red-text *remove…*
  that asks with the shared `ConfirmDialog`, saying what uses the item and what goes with it;
  the two-press inline confirm and the at-once delete of an unused item (6B above) are gone.
- 2026-10-24, canvas 1A: that question is the shared `RemoveDialog` (`ConfirmButton` builds it; the
  button says *remove character*, *remove reference*, ...). An area removed here is a level gone too.
- 2026-11-15: a character and an area are asked about with one table wherever they are removed
  (`shared/catalog_removal.tsx` `CatalogRemoveDialog`; `RemoveInMore` opens it, the levels
  place draws the same dialog). The server counts it (`GET /catalog/removal?kind=character|area&id=`,
  `catalog/removal.py`): `goes` is what the foreign keys cascade (a character's animation slots,
  scenes, the items it holds and sounds; an area's level, backgrounds and the sprites, props, markers and tile layers
  placed in the level), `loses` what stays without it, drawn in the warning colour (a character's
  variants, which become characters of their own, the story steps it is in, the dialog lines left
  without a speaker, its sprites placed in levels, its cards on boards; an area's story steps,
  left without a place). Rows that count nothing are not drawn. Before, the catalog said only
  *its animations go with it* and *its backgrounds go with it*.
- 2026-12-19, "Dialogs, one set" D5: the question is 440 wide and its red button names what goes
  (*remove Moss Imp*, *remove Whispering Woods 1-1*); *cannot be undone* stands once, in the foot.
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): characters, line-up, scene cues and the game export's empty lines are inline
  `EmptyState`s with titles; coverage with no template is a needs note going to characters, its
  filters hiding every row a `NoMatch`; assets' search a `NoMatch`; the reel's and the line-up's
  missing cells, the sheets tab's *no sheet yet* slot, a scene's *no picture* and a link field's
  *nothing linked* are `EmptySlot`s; directions' missing pipelines are needs notes going to the
  pipelines tab, and it says *looking at the open project…* as a `Loading`; gaps reads *reading the
  gaps…* and its preview waits in a slot.
- 2026-10-29, line-up canvas https://claude.ai/artifact/4BRtyJ7PBrVyhVkbZQGqRV, B (height check) +
  C (every animation) built, as the line-up's two views; reel A-C not picked. *Set from file* uses
  `characters/save` with `standing_height` alone (an update keeps what it does not send), so no new
  route. The status tag under each sprite is gone (coverage and the reel show it); the notes under
  the floor went to the table's rows.
- 2026-11-06, TODO canvas https://claude.ai/artifact/XRKYFhmfwBfA92sbVmu9ZA, row S: S1 (sounds in
  an animation's drawer, cued on frames) and S2 (the character's sounds view) built together, S2
  as a sixth view of the character rather than the canvas's drawer tab (a character is a page
  here, not a drawer). A sound is a library track; the canvas's "sfx pipeline kind" was dropped
  (any audio pipeline makes tracks).
- 2026-11-15, make from canvas (1C, 4A): the portrait's *make ▾* is the make list (*other views…*
  reads *change view…*, *moves…* reads *make moves…*, *edit with a pipeline…* is new here), shown
  disabled with the reason for a portrait that is not in assets instead of hidden. The list has
  *missing directions…* here too (gaps canvas 2026-11-15, 8; an entry listed only where the
  place names a character's sides, `MakeContext.directions`): under it the moves that lack
  sides (*walk: 3 sides · idle: 7 sides*), and it opens the first such move's dialog; with no
  side to start from it is disabled with the reason, and a character facing one way has no such
  entry. *Make the
  missing directions* closes when its views or clips go on the render line and is opened again
  from the jobs page (*pick the views…*, *see the clips…*), the toasts or the cell's *make N
  more*; the shell draws it (`app/session_dialogs.tsx`), reading the catalog when the catalog
  place was never shown.
- 2026-12-22, sheet cards canvas https://claude.ai/artifact/AGq8XE5ZR9MD7tpmjruUWp, S2 built: a
  card's picture was 72px, a sheet's thin strip shrunk into it when the slot had no animation file,
  and nothing led from a card to its frames. The picture is large and plays, *edit* is a button and
  the rest a menu; *change* went, *assign another file…* in the menu does it. Later that day the
  card lost its buttons too, *edit* and ⋯: everything is the right-click's menu.

- 2026-12-22, the games page's cards lost their ⋯ and *continue →*: a right-click has *open* and
  *remove from the list…* (shell).
