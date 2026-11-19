# Changelog

What has changed in the repository, newest first. The projects carry the app's version
in their `pyproject.toml`, and this file records them together; workbench-agent,
workbench-llm and workbench-websearch keep their own. The API schema
(`schemas/workbench-api`) keeps its own version, since it is a contract. A release dates
`## Unreleased` and makes it the release notes (CONTRIBUTING.md, *Releasing*).

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

What changes before 1.0.0 is tagged is folded into it when it is.

### Added

- **A step of the guide takes you there.** In a run, a step that happens in one place of the
  app has a button, *open generate →*: it opens that place in your game and keeps the run open
  in the guide's panel beside it. Only inside the app; the site shows the steps without it.
- **Short clips in the docs pages.** A page can show a clip of one task under the paragraph
  that tells of it (`![what it shows, N seconds](../media/<clip>.mp4)` in its source). The edit
  page carries the first three: removing a background, selecting and erasing, and anchors.

- **A release in one command** (`task release -- <version>`, `scripts/release.py`): it raises
  the version, dates the changelog section and makes it the notes (with how to get past
  SmartScreen while the setup is unsigned), builds the setup, then tags, pushes and publishes
  the GitHub release with the setup and its `.sha256`, and checks the update check will see it.
  `--dry-run` puts every file back.

### Changed

- **The server's duplicates folded into one place each (2026-11-19, review).** One way to read a
  picture handed to a ComfyUI run, to measure a library picture's character, to put the
  auto-tag rules on, to turn picks into library ids, to compare two paths, to find a catalog
  character, to read a JSON file leniently (workbench-core's `read_json`) and to write a set's
  manifest; one `{name, data}` upload body, whose name is now 1 to 200 characters wherever a
  file is handed in. What is answered and refused is otherwise unchanged.

- **The guide's nine runs are recorded again** on today's screens (settings as a dialog, the
  frame places on the rail, a set's versions), and their steps are written from the new takes.

- **The user docs are rewritten to be read, not looked up.** Every page of the app's guide
  (each place, each command-line tool, the overview) now explains its subject in full, in
  everyday language and in the order you do things, and no longer sends you to a developer
  spec or README for the detail. The documents for contributors are unchanged; the two sets
  are kept apart, and the guide's build stops on a user page that links into the repository
  ([ADR 0003](docs/adr/0003-one-guide-in-docs-guide.md), *Since*).

### Fixed

- **Three things that went stale or closed too soon (2026-11-19, review).** The assets place,
  opened while renders run (the edit toast's *see the edits…*), shows each render as it ends
  instead of only after a reload. A character card taken off a board before the board had read
  the catalog (or in another window) no longer leaves the character linked to the board. A
  right-click menu stays open when the page settles under it late; a scroll closes it only when
  it moves what was clicked away from under it.

- **Match size: the anchor is a grid, and a failure is said in the body (2026-11-19, review).**
  Where the picture stays put is chosen on the same 3×3 anchor grid edit's resize uses, its top,
  centre and feet cells, with what is kept beside it, instead of a row of three buttons. A match
  that fails is said at the end of the dialog's body, as every dialog says it, not in its foot.
- **Edit's method tiles show the frame without being pointed at.** On the background tab each
  method's tile stayed an empty checkerboard until the pointer came to the tiles; they now fill
  in as soon as the tab shows a frame that still has its background.
- **The pick frames… dialog shows its pick page styled.** The build pages' stylesheet skipped
  everything inside a dialog, so the pick page mounted in one lost its grid, knobs and tray.
- **The review button's hint names the right key**: d drops, not x.
- **Pick frames leaves nothing behind, and answers a taken name (2026-11-19, review).** Escape
  while the clip is still being read stops the reading, as *stop* does, and a set the reading
  made after the dialog was closed is removed; a set that cannot be removed says so in a banner
  instead of staying quietly. Typing a name already taken now shows *if the name is taken*, *add
  to it · replace it · new name*, as every other dialog that makes a set does: the picks are added
  to that set or replace it. Match size's measuring no longer writes a line to the log for every
  dialog opened, and the log's spec lists every request it leaves out. The game export reads its
  folder and its conflict choice through the same checks the level export does, and a board
  brought back is checked as a board file like every other file handed in.
- **Tags stay put, whatever path they take (2026-11-18, tags schema).** A tag added to an asset
  while it was kept is still there when it goes back to review (the render's old copy no longer
  writes over it). A tag removed or renamed in the game place's tags tab no longer comes back
  through a look's *apply* or on a sheet or animation built from older frames: a sheet's tags are
  its frames' renders' as they are now, the ones most frames share first. An edit, a variant, a
  variation, a rotation and make moves keep the tags of the picture they were made from, then
  add their own words (`edited`, `rotate` and the side, `moves` and the move, the character's
  name); a name too long to be a tag is left off instead of cut short. Every way a tag comes in
  (typed, an import, an auto-tag rule, a copy from another game, an edit) is spelled the same
  way and reads an old spelling as the tag kept for it, and a picture holds at most 12 everywhere,
  the app's words never pushing out one typed. Removing an area no longer leaves its
  backgrounds' tags counted in the tags tab.
- **A render ComfyUI went quiet on is held, not lost (2026-11-18, TODO).** ComfyUI silent for
  10 minutes used to fail the render, and the image it was finishing meanwhile was never picked
  up. Now the render is held on the line (as a restart holds it), the line pauses with *ComfyUI
  stopped answering in the middle of a render*, and resume waits on that image by its prompt id
  and picks it up before making the rest. comfy-batch's client also rides out a dropped download
  of a finished image, a server error or a cut-off answer while it asks, and says a queue that
  timed out as ComfyUI not answering; a batch's `failures` keep the prompt id ComfyUI gave.
- **The rail's runs are cards (2026-11-18, TODO canvas R5).** *make*, *kept* and *plan* are each a
  bordered box of their own with the heading at its top, so the places read as three groups; the
  last of the flow no longer shows a ▾ into the next.
- **A double-click in a character's gallery opens the picture big (2026-11-18, TODO canvas G2).** The
  assets' viewer, stepping through the gallery, with the picture's star, tags, history and *open in
  assets*; remove there takes it out of the gallery.
- **An animation pointed at in assets no longer trails (2026-11-18, TODO).** Its frames are
  see-through, and the still under the playing file, its own first frame, showed through every
  other like an onion skin; it is hidden once the file has loaded. The file is asked for as the
  pointer arrives rather than after the wait, so it plays sooner.
- **The sheet page's preview views are sheet, animations, data (2026-11-18, TODO).** Animations,
  the sheet's real playing, is second; *play* (the unsaved sheet played through its atlas) went,
  and its check, every frame found in the atlas and in packing order, heads the data view.
- **Settings is nearly the window again (2026-11-18, TODO).** As a large dialog it had shrunk to
  1120 × 86% since it stopped being a page; it takes `Dialog`'s new size `page`, 96% × 92% of the
  window, at most 1440 wide.
- **The guide place has one list of pages (2026-11-18, canvas 1Ds4D4v2 G2).** The app's own side
  list beside the guide (*start here*, *runs, with video*, *places*) is gone: the site's list inside
  the page is the one, and a page chosen there still moves the address and the head. The search
  moves into the head beside back, forward and the start; the page takes the full width. The
  guide drawer is as it was.
- **Catalog and sheet layout (2026-11-18).** A character's gallery is the app's grid of pictures:
  `ImageTile` cards in a `.gallery-grid` with the assets' *S · M · L* tile size (pref
  `catalog.gallery.tiles`), a tick on each to pick one more, instead of four tiles of its own that
  grew with the window. The details' *references* and *items* start folded (a fold once opened or
  folded is still remembered). The standing height's chip, *use median* and *measure the
  portrait* line up with the field's box, not with its box and caption. The sheet's settings
  card is one width (440px) beside the preview, so switching *sheet / data / animations / play*
  no longer resizes it.
- **A render outlives a dropped connection to ComfyUI (2026-11-18).** comfy-batch's wait no
  longer gives up after 15 s of silence: it keeps asking for up to 10 minutes, opens a new
  websocket once ComfyUI answers, and finds the image by its prompt id, picked up if it finished
  meanwhile. Meanwhile the jobs bar and the stage strip say *waits for ComfyUI* (the progress
  job's `waiting_for_comfy`). An image ComfyUI forgot (a restart) fails with `comfy.prompt_gone`,
  and ComfyUI gone for good fails the render with `comfy.unreachable` (the line entry's
  `failure`), so a render never stays running. Each image's prompt id is kept in the line, and a
  render a restart of the workbench cut off waits on that prompt again while ComfyUI still has it
  instead of rendering the image twice (`ComfyClient.has_prompt`)
  ([generate](docs/spec/sections/generate.md)).
- **The empty jobs bar and history line up (2026-11-18).** Their *nothing is running* / *nothing
  yet* is the section's empty state as patterns.md draws it: at the top where the list would
  start, the icon beside the title, not centred against the whole block halfway down the rail.
- **The review's arrows step one each way (2026-11-18).** → skipped on to the next one with nothing
  said, so after ← had gone back over what was skipped, → jumped past all of it, to the last one or
  to the end where no picture is shown, and ← then started from there. → and ← now step one
  picture each; skip marks only one with nothing said, so a keep or a drop gone back to stays;
  `k` and `d` still go on to the next one not yet decided
  ([assets](docs/spec/sections/assets.md)).
- **One code for one refusal (2026-11-17, review batch 3).** "No frame set is open" is
  `frameset.none_open` (409) from every route: likeness, mirror, duplicate, derive and recolour
  no longer answer `frameset.open_first`, `none_to_mirror`, `none_to_copy` (400) or
  `none_open_here` (404); recolour reads the open set through the same dependency as the stages.
  Keeping or editing frames of a set that is not there answers `frameset.missing` (404), not
  `render.no_such_set` (400). `source.not_stored` is always `Gone`. A web search check that
  fails says `web.search_down`, which the page translates. The retired codes stay registered,
  marked `retired:` ([errors](docs/spec/errors.md)).
- **Page logic said once (2026-11-17, review batch 5).** A set's versions, a shift-click's range,
  duplicating a set and assigning its sheet, the set dialogs' done lines, a file read once, the
  guide's frame, a build page's load and the catalog with its coverage are each one shared piece.
  Removing one frame set says *removed x and its versions, sheet and animations* in the set bar and
  in assets alike; removing assets whose uses cannot be read says it does not know, not that
  nothing uses them; the guide search says when the guide could not be read; a scene's times past
  a second read in seconds; the settings are held once, and a failed first read is said.
- **Dialogs drawn with the shared parts (2026-11-17, review batch 7).** Captions are `Captioned`
  over a bare control and knob rows the new `Knob`, held by `test_no_hand_rolled.py`; frame edit
  takes `FrameStrip` and `PictureSlotRows` (slots per frame), large like a picture's edit. A
  refused request stays in its dialog as a `DialogError`, never a toast (name, mirror, exports,
  hand-off, sources, merge, prune, import, normalise, picture dialogs, new level, split, open,
  describe's presets, confirm, remove); recolour's red lines and switches go for ticks and the
  busy word on its yes. `DialogHeader` reads the dialog's `locked`, so a new variation locks
  while it works. A last step ends on *close*, not *done*; the batch and the hand-off get their
  close; no foot holds an icon (a test). A dialog's foot centres its row; `.danger-text` is
  `.btn.text.danger`; the crop veil is `--on-media-veil`, 8px panels `--radius-md`; `build.css`
  drops its copies of the shared controls and its tile readout is `.thumb-badge`.
- **English that escaped Czech, and words that said the same thing two ways (2026-11-17, review
  batch 6).** The selection bars' *N selected* and *remove N…*, the overwrite question (now *x
  already exists* / *from an earlier save; replace it?*), *and N more*, the sources picker's
  count, *open in*, the references picker's heads, the palette's *on …*, the history's
  *kept as* / *packed into* words, a track's position, a catalog sheet's *N frames*, a hidden
  layer's note, the prompt library's foot, the hand-off's grouping options and the frame strip's
  defaults all go through `t()` with Czech. `test_untranslated.py` now also reads words beside a
  `{…}` in JSX text and `head:` / `section:` strings. Split asks for a *pipeline*, not a
  *workflow*; the board's prompts dialog closes with *close* and says *write, open in generate →*;
  change view's *make N clips* (it starts the clips and closes) loses its `→`; *back to the
  assets* and *edit and ask again* are said one way; an edit's yes is *render N edits* (a look's
  *render N pictures*); sizes are `880×1184`, unspaced; rename's yes keeps its word while it
  works; the hand-off dialog has one name. voice.md lists *not now* as the one other cancel.
- **A set's versions are kept and read safely (2026-11-17, review batch 1).** The version the
  current pick was made from can no longer be forgotten or pruned, and a pick whose base folder
  is gone opens on itself instead of failing to open. Picks from before versions are picked
  again from every frame. The pick stage says the frames it chooses from (their folder, count
  and stamp), not the pick's. Listing sets, the frame sets place's versions, a set's thumbnail
  and the catalog's stages no longer read a set from before versions in (writing into every
  game's output folder); the app reads `versions.json` through sprite-workbench's
  `versions.stored` only. A footage set's thumbnail shows its current version, read under its
  own folder.
- **What a set owns is one list (2026-11-17, review batch 1).** Removing set `fox` no longer
  deletes (or counts) the animations of set `fox.2`; it takes its sheet's engine files too, and
  the sheets started from it with their animations, and drops them from `sheets/sheets.json`, so
  a new set of the name inherits none. Recolour packs from a sheet started under its own name,
  layers offer its animations, and a set with only such a sheet no longer waits for a pick and
  counts as built for a prune (`sheets.of_set`).
- **Catalog: a removed character's items are said, a variation is answered by its name
  (2026-11-17, review batch 1).** Removing a character counts the items it holds, which go with
  it. A recolour that fills in a variation kept from before as "Fox · Ice" answers that name,
  not "Ice".
- **sprite-packer: a recolour from another drive (2026-11-17, review batch 1).** A recoloured
  copy whose source is on another drive no longer fails on Windows: its manifest names the
  source in full, as the atlas's `source.dir` does.
- **Board chat: a refused write no longer lets the model read everything again (2026-11-17,
  review batch 1).** A reading tool asked twice is refused unless a call that ran came between.
- **Assets: frame sets and the picture editor (2026-11-17, review batch 1).** The frame sets'
  grid measures its columns on every render path (a search that empties it no longer skips the
  hook) and only when its layout changes; by source, two sources with a set or clip of the same
  name are no longer chained or grouped together. The picture editor left while it was opening
  closes its working set, so the set that was open comes back; a picture with no frame to edit,
  or an edit page that does not load, says so instead of loading forever, in the page's language.
- **Failures that said nothing are said (2026-11-17, review batch 1).** *Test all* in settings ›
  connections and asking a check again from the title bar banner a refused or unreachable check;
  a picture dropped on the references dialog that cannot be kept, and a move set's sheet that
  cannot be opened, are bannered; the board's characters that fail to link in the catalog are
  said and tried again on the next change, not forgotten.
- **Export warnings are in the warning colour (2026-11-17, review batch 1).** *N files changed…*
  in the level and game exports drew grey: `.hint.warn` is one rule for every place now.
- **Dialogs caption and say no one way (2026-11-17, D1).** Every caption in a dialog sits above
  its control in one look (12px, secondary): the upper-case *what goes in* and *pictures*, make
  moves' and change view's own captions, describe's and refine's, and the unstyled ones of build
  sprites, add to the catalog, the exports and normalise. The variant and edit dialogs' pipeline
  select is captioned *pipeline*. What went wrong is one danger-tinted block with a warning icon
  at the end of the body (`DialogError`), in place of the red lines among the fields or, in
  describe, in the foot. `tests/ui/test_no_hand_rolled.py` fails on the old captions and on an
  error line of a dialog's own.
- **Dialog feet follow one order (2026-11-17).** A quiet extra, then the space, then cancel or
  close as a text button, the yes last: import into assets, a game's sources, refine (its stop
  now stands where its run was) and its picture, the variant's *open in generate →* (now left of
  the space) and the board's prompts (*open in generate →*). Recolour's *a variant in the
  catalog* and *also its sets* moved from the foot to under the colour work, and compare's split
  is the shared slider. `tests/ui/test_design_system.py` now fails on a tick, a choice or a field
  in a dialog's foot, or a tonal cancel or close.
- **A clip opened plays, and one thing is heard at a time (2026-11-16).** Opening a clip in the
  viewer left it on its first frame, and a track playing from a tile (its play, or `p`) went on
  under it. A clip now starts as it opens, with sound as mute says; a browser that will not start
  it with sound gets it muted, mute lit to turn the sound on, never an error; under reduced motion
  it waits for play, as a tile's hover preview does. Every track and clip player (tiles, rows,
  board sounds, the viewer, compare) now registers with one page-wide rule
  (`lib/now_playing.ts`): starting one with its sound on pauses whatever else was heard, a muted
  hover preview stops nothing, and closing the viewer stops its clip.
- **Group by look takes any number of pictures (2026-11-16).** Grouping, and adding to the looks,
  read at most 32 pictures a run; more shown grouped the first 32 and left the rest for another
  run, which grouped them apart from the first. One run now takes every ticked picture (or every
  one shown), describes them 32 at a time with the jobs bar saying *described 64 of 150 (batch 3
  of 5)*, stoppable between pictures, and groups them all together at the end. A stopped run
  keeps what it described, so the next one picks up where it stopped. The real bound is 300 a
  run, what the writer's model reads in one message (`looks.group_count` past it). The likeness
  checks (pick page, hand-off sheet) stay at 32: they find the odd ones out against the rest in
  one message, which batches would split.
- **Edit's colours tab shows how to recolour, and the way to it stays in sight (2026-11-16).**
  Recolouring looked disabled: *on this set* and *recolour · new set…* wait until a group is
  changed, but they sat at the tab's foot below the looks, out of sight, and nothing said why they
  waited; a group's name, which looks like what to click, started a rename instead of picking it;
  and the note on a set of many colours (*more colours than are read one by one*) read like a
  limit. A set of many colours recolours as any other (its colours are gathered into shades
  first). The foot now stays at the tab's bottom edge while the rest scrolls, and says *nothing to
  recolour yet: pick a group above and give it a colour or turn its hue* until there is; the
  name picks the group as its shades do (*rename…* is in the row's ⋯ menu); the note says each
  group still changes as one.
- **An asset's tile is one row again under its picture (2026-11-16).** Under the caption (size,
  keep) a second row held the enlarge button and ⋯ apart at its two ends, which on a clip (no
  *open in*) read as a stray line. The ⋯ menu now ends the caption row; enlarge and *open in* sit
  in the picture's lower right corner while the tile is pointed at or focused, as the star does.
  Every card (frame sets, the batch viewer) has the same shape.
- **Describe and split wait their turn on the render line (2026-11-16).** They waited inside
  ComfyUI, behind whatever rendered, saying *waiting behind a render*: not in the jobs bar, with
  no way to take them off. They are now jobs of the render line (`describe`, `split`), first come
  first served behind the renders already waiting. The dialogs say their place (*number 2 in
  line…*), the jobs bar lists them (*describe · fox.png*, *split · cave.png*) waiting on the line
  with *take it off*, and once done, with the dialog closed, waiting for you with the button that
  opens it. Every describe goes this way: the likeness checks, grouping by look, tag suggestions,
  clip prompts from pictures, the refine loop and the recipes' describe step. A restart ends one
  still in line, since nobody waits for it any more.
- **A second window can no longer write into the wrong game (2026-11-16).** The server has one
  open game. With two browser windows, opening another game in one left the other showing the
  first, and whatever it sent next (an asset dropped, a catalog entry saved, a story step, a
  board change) was written into the newly opened game. Every changing request now names the
  game its window shows (`X-Game`); the server refuses one for another game (409
  `project.changed`) before anything is written, and the window says *Another window opened
  another game* and shows the open one. Requests that name no game (the MCP relay, scripts)
  are not checked.
- **API 2.6.0 (continued).** `GET /projects.json` answers `active`; the `X-Game` header and the
  code `project.changed`. The render line's entries may be `describe` and `split` jobs
  (`LineKind`), whose `result` is their answer kept whole; `POST /prompts/describe`,
  `POST /levels/split`, `POST /tags/suggest` and `POST /prompts/from-sources` answer 409
  `line.taken_off` when their work was taken off the line; the code `line.work_gone`. An edit render (`FrameEditBody`) takes `canvas` (`ClipCanvas`: `w`,
  `h`, `anchor`, `fill`), with the codes `render.canvas_smaller`, `render.canvas_with_size` and
  `render.canvas_pictures_only`.
  `GET /prompt-library/outputs` (what was made from a saved prompt) and
  `GET /prompt-library/prompts-of` (the saved prompts a render or a library entry was made from). `GET /checks`, `POST /checks/run` and `PUT /checks/{check_id}` (`Checks`, `CheckState`, `CheckAnswer`), `Settings.check_every`, and the codes `check.unknown` and `check.every_unknown`. `POST /assets/picture/turn` (`TurnBody`: `library_id`, `steps` of `left`, `right`, `flip_x`, `flip_y`, `crop` with its box, `keep` `new` or `replace`; answers `KeptPicture`); `LibraryEntry` answers `edited`, when its picture was replaced; the codes `picture.not_a_picture`, `picture.unreadable`, `picture.crop_outside`, `picture.nothing_changes` and `picture.replace_kept_only`. `POST /assets/picture/edit` (opens a picture as a working set of one frame, `PictureEditOpened`), `POST /assets/picture/edit/keep` (`PictureEditKeepBody`, answers `KeptPicture`) and `POST /assets/picture/edit/close`, with the codes `picture.nothing_saved` and `picture.not_working_set`.
- **A saved prompt knows what was made from it (2026-11-16).** Every render made from a prompt
  of the library (put in from it, written as a variation of it, or with its very words) is
  paired with it as the render ends, and so is the library entry a paired render is kept as, in
  a new catalog table (`prompt_outputs`, revision 0024). The pairing keeps the words used, so it
  still says what was asked after the prompt is edited; it goes when the prompt, the render or
  the entry is removed for good. No page shows it yet; agents and a later page read it through
  the two routes above. Renders made before it are not paired.
- **An animation being edited survives a reload (2026-11-16).** Animate's unsaved drafts lived
  in the page only, and a reload lost them without a word. They are now held for the session,
  per sheet, the way pick holds its selection, and come back with their *not saved yet* dots.
- **A frame set opened from the frame sets (now in assets) lands where it would resume
  (2026-11-16).** It always opened on pick. It now opens on the step after the furthest one
  saved for it (edit after picks, the sheet for a cut out or packed set, layers once they were
  saved), and the buttons read *open the set*. Its menu gains *duplicate* and *assign to catalog…*, the rows
  *this set ▾* has.
- **The sheet's save says what it did and leads on (2026-11-16).** Its message left out the
  server's note (why no library copy was made), never said that catalog slots had been filled,
  and offered nothing next. It now says both, and holds *assign to catalog…* (the set bar's own
  action) or, when the save filled the slots already, *make an animation →*.
- **API 2.6.0.** `POST /build/pack/save` answers `slots_filled`.
- **Removing an animation from the sheet says what it takes and what it breaks (2026-11-16).**
  It asked with a plain confirm. It now asks as every remove does (`RemoveDialog`): the flips
  that go with it, and what stays and is left without it: the catalog slots that are this
  animation, and the set's scene when its layers ride it.
- **Edit's last strokes are kept when another game or set is opened (2026-11-16).** Hand work is
  sent a moment after each stroke. Opening another game, or another frame set, in that moment
  sent it after the switch, where the server refused it (*work not kept*) and a reload lost it.
  The switch now waits until the work has gone.
- **Pruning built cutouts leaves hand-placed points alone (2026-11-16).** The *cutouts of sets
  that were built* rule skipped a cutouts folder only when it held edit's kept work (`.edit/`).
  A folder with an `anchors.json` and no kept work (saved before the work was kept, or written
  by the command line) was offered, and its points went with it. Such a folder is no longer
  offered.
- **A rename no longer breaks the story's dialog lines (2026-11-16).** Renaming an area made
  every background row that named it owe *no such area*, and a renamed character's lines kept
  the old name and lost their speaker at the next edit. Renaming a character, an area or a
  dialog now rewrites the rows that name it, and a line stays with the character it is linked
  to while the name written is still that character's.
- **A character's form says *not saved* and keeps what was typed (2026-11-16).** The catalog's
  character form marks unsaved fields in its head and on the list's row, keeps them while
  another character, tab or place is looked at (and when a template or reference change
  draws the form afresh), and has *revert*. The browser asks before a reload while a form
  holds something unsaved, or while steps the story's writer wrote wait to be added.
- **Levels and story go with the catalog (2026-11-16).** Both require it in the feature
  registry: with the catalog off they are off, and their rows in settings › features say *off
  while catalog is off*. The set bar has no *assign to catalog…* while the catalog is off.
- **Whether a model is ready is said where a model is asked (2026-11-16).** One state for the
  page, read off the settings (no key stored, the last test failed, never tested, passed):
  the story's *steps from writing*, the prompt writer, the board's prompts dialog and the
  prompt chat edit show a line with *settings › LLM…* until the provider's test has passed.
- **An asset kept once and sent back outlives its render (2026-11-16).** Removing its render
  in generate deleted its row, leaving the library copy unlisted and its catalog links
  pointing at nothing; the row now stays (dropped or to review) while its file is there.
- **A board picture whose file is gone says so (2026-11-16)**: a dashed frame with *its
  picture is gone* instead of the browser's broken image.
- **The jobs bar lists a recipe run while the recipes place is switched off (2026-11-16).** A run
  started before the place was turned off went on running, and rendering, with no row and so
  no stop. It is listed now, with **stop** and nothing to open. A refine loop's own run on the
  recipes line is no longer listed as a recipe: the loop shows and stops it.
- **An import that fails part-way still shows what came in, and a long one can be stopped
  (2026-11-16).** Files are imported twenty at a time; when a later request failed, the place
  showed only the error, though the files before it were kept on the server. It now says what
  was imported, shows it, and says *the import failed with N files left* and why. An import of
  more than twenty files has **stop** on its row in the jobs bar: it ends after the files being
  sent, and says how many it left.
- **A recipe run waits for ComfyUI instead of failing, and a failed run can be run again
  (2026-11-16).** A run whose *describe* or *render* step found ComfyUI not answering failed
  whole, with nothing to do but start over by hand. It is now held where it was, as after a
  restart: the note says *Recipes are paused: ComfyUI did not answer the run … Start ComfyUI
  again, then resume.*, and **resume** runs that step again with the earlier steps' answers
  kept. A run that did fail, or was stopped, has **run again** in its head: a new run of the
  same plan.
- **A failed recipe run says which step failed (2026-11-16).** Every unanswered step of a failed
  run was held as *stopped*, and none of them said anything. The step the run failed at now
  reads *failed* (a stopped run's reads *stopped*) and is the one the tab opens on.
- **API 2.6.0.** The `recipe` activity event is at version 2: a run stopped for the person is
  `state: parked`, as the recipes line calls it (`waiting` there means waiting its turn). Rows
  written as `waiting` are upgraded when they are read.
- **Stopping a recipe run that waits for you is in the history (2026-11-16).** A run stopped
  while it was parked at a step, or cut off by a restart, ended with no line in the history:
  only a run stopped while walking its steps was told. Both are told *a recipe was stopped* now.
- **Pausing the recipes line holds the run that is going (2026-11-16).** `POST
  /recipe-runs/pause` kept new runs from starting, but the run walking its steps went on to its
  end, though the line said it would hold. The walk now waits before its next step while the
  line is paused and goes on when it is resumed; a run held so can still be stopped.
- **A render's end is told as it went (2026-11-16).** A dialog's renders (edit with a pipeline,
  a variant, change view, make moves, the missing directions) were *ready* whenever they ended
  without an error. Now the toast and the jobs bar's row say *ready* only when everything asked
  for was made, else *stopped; 1 of 2 were made* or *only 1 of 2 were made* (a render that did
  not run is red in the bar). The render strip's *Render failed: …* is translated, a video or
  audio pipeline counts *clip 2 / 3* or *track 2 / 3*, and a render that made nothing leaves no
  row in the activity log.
- **A render cut off by a restart reads as held, everywhere (2026-11-16).** It was drawn as
  *waiting*, was not listed at all after a reload, and a dialog row's *take it off* did nothing
  then. It is now listed in the jobs bar and in generate's waiting list as *cut off by a
  restart*, in the held colour, with the line's *resume* and a *take it off* that works; its
  tab reads *paused*, and the page counts it as the tab's render, as the server always did.
- **An edit cut off by a restart makes only what it had left (2026-11-16).** It was made again
  whole, at new seeds, beside the images already made, while the held note said only the rest
  was left. It now resumes with the seed it drew and without the images that had ended. Any
  resumed render answers with the images made before the restart too, so a dialog's results
  and generate's last run show the whole render, not only the part made after it. Clearing the
  line keeps what a cut-off render had made.
- **Sessions and runs no longer vanish without a word (2026-11-16).** A dialog too long to keep
  with the game says so as it launches (*leave this page open until it is done*). Renders that
  ended while the page was away and are no longer in the line are said once, and a session
  left with no render to follow is no longer kept in the game's preferences for good.
- **The prompts writer stops when its page leaves (2026-11-16).** A reload in the middle of
  `POST /prompts/generate` stops the writer as *stop* does; it used to write the whole batch
  for nobody. A tab made for prompts from the board that a reload then cut off is closed by the
  page that loads next.
- **Describe and split say when they wait behind a render (2026-11-16).** They are not on the
  render line; asked while a render is on ComfyUI, their row read *uploading* while it in fact
  waited. It now reads *waiting behind a render* until ComfyUI starts on it.
- **API 2.6.0.** `FrameEditBody` gains `skip` and `made`, set by the line on an edit resumed
  after a restart; a resumed render's `result.run_image_ids` leads with the images made before
  the restart, and one stopped while held has a `result`.
- **The sheet packs the same frames before and after a restart (2026-11-15).** With cutouts on
  disk and the picks saved again, the sheet packed the new picks until the app restarted and the
  cutouts of the old picks after it, and nothing said so. What edit and the sheet read is now
  decided in one place from the disk (`stage_inputs`): the cutouts count only while they were
  made from the picks as they are; otherwise the sheet packs the picks (since 2026-11-17 a set's
  versions decide it, and the band this added is gone). Edit's hand work is never deleted by it: work on a frame still picked goes into the new cutouts, work
  on a frame no longer picked waits for it to be picked again. Kept work without saved cutouts
  no longer aims the sheet at an empty folder after a restart.
- **Replacing a frame set asks before the picks, cutouts and hand work go (2026-11-15).** Import
  frames, build sprites and a mirrored copy with *replace it* deleted the set's picks, cutouts
  and all of edit's hand work on a mode chip alone. They now ask (*replace <set>?*) with how
  many picks, cutouts and frames with hand work go, and say that the saved sheet and scenes
  stay, made from the old frames. A set nothing was made of is replaced as before.
- **API 2.5.0.** `GET /build/state.json`: `stages.edit.cutouts` (`none`, `current`, `behind`);
  a set's footprint carries `hand_work`.

### Added

- **Match size (2026-11-18, TODO canvas S1-S4).** A picture whose character got bigger, a clip
  that zoomed in, is scaled so its character is as tall as a reference's, on the canvas it had:
  the feet (or centre, or top) stay where they were, room that opens is see-through and what
  passes the edge is cut. The edit page of one picture has *match size to…* (the ruler), laid on
  as the picture is kept, before the crop; the assets' selection bar has *match size to one
  picture…* under *more*, keeping each as a new asset or in its place. The reference is a
  picture (a strip of the same catalog character's pictures, or *choose from assets…*) or the
  catalog character's standing height. Normalise gained a fourth target, *a frame*: one frame's
  own height, chosen by its number in the table. API: `POST /assets/picture/measure`,
  `/assets/picture/match`, `edit/keep`'s `match`, the normalise knobs' `reference`;
  `sprite_workbench.size.match_height`.
- **A long assets grid draws only the pictures near the view; animations play on hover
  (2026-11-18).** A card far off screen keeps its square without its picture (`useNearView`, one
  IntersectionObserver per scrolling container, in `lib/hooks.ts`), so a thousand tiles scrolled
  through hold only a few screens of pictures; thumbnails decode off the main thread. An
  animation's tile shows its first frame and plays the file over it while pointed at or
  focused, as a clip's does (`useClipHover(src, label, "animation")`)
  ([assets](docs/spec/sections/assets.md)).

- **A character's family in the catalog page (2026-11-17, variations canvas S1, S2, C1-C3).** The
  character's head is two lines: its portrait, name (a variation's under its base's), facts,
  *make ▾* (now with *a variation…*), remove and save, then the family strip of `VariationChip`s
  (the base and each variation, what it owns; a click opens it) and the views on a line of their
  own, so a long name no longer wraps a word a line. The list holds variations under their base
  with their own portrait and ring. A variation's details show its own beside what follows the
  base; every character has an items section. A variation's sheets show a followed type as the
  base's card, faded, with *make its own* and *not needed*, and *needed again* for one it does
  not need; sheets gain *the family*, every one of the family against every slot. Coverage folds
  a base's variations out (*variations: folded / shown*, a chevron per base) with followed cells
  marked *the base's* (`FollowsMark`). The reel, sides, sounds and line-up play the base's frames
  where a variation follows them.
- **A new variation, and variations in the game export (2026-11-17, variations canvas N1 + N2).**
  Catalog › a character › **make ▾ › a variation…** opens the variant dialog aimed at a variation:
  it starts from her picture (the edit pipeline, her own prompt, six form presets), a picture
  already kept (no render), items (her picture and an item's) or a recolour; with a name and the
  animations it owns from the start (planned rows) it makes the variation, then renders with
  `portrait_of`, so the server gives it its picture as the render lands. The game export dialog
  gains *variations* (each its own folder / the base only) and *write what one follows from the
  base too*; its rows show the variation's portrait and mark the base's copies.
- **Relationships between characters (2026-11-17, TODO canvas SmEEXN2M, R1 + R2 + R3).** The
  catalog keeps ties between its characters: a kind (family, friend, ally, rival, enemy, mentor,
  serves, other), free words (*mother*, *rival since the frost festival*), both ways or one way,
  and a markdown note for the writer. One tie per ordered pair, a tie both ways the only one of
  its pair, never to oneself; a tie goes with either character (alembic 0025,
  `character_relations`; `/catalog/relations/save|remove`, the ties in `/catalog.json`; codes
  `relation.*`). Catalog › **Relations** draws every character on one map, the kind as the line
  (family solid, friends dotted, rivals and enemies dashed, mentor and serves with an arrow, ⇄
  for both ways), with filter chips, *tidy*, *relate two…* and the picked tie edited at the side.
  A character's **relations** view lists its ties by kind, relates it to another in place and
  draws its own small map. On a board, two character cards show the catalog's tie between them
  (a link mark, read-only, never written into the board), and an edge drawn between two cards
  can be *saved to the catalog as ▾* a kind. The agent tool `relate_characters` ties two
  characters for the board's chat and MCP agents. New part: `RelationGraph` (a tie's row is the shared `ListRow`).
- **A character's gallery (2026-11-17, canvas SmEEXN2M G2a).** A catalog character's references
  become its gallery: each picture says what it is, a reference, promotional art or concept art,
  and carries a caption (alembic 0026; every picture there was stays a reference). A *gallery* view
  after *details* shows them four to a row, whole, with *all / references / promotional / concept*
  chips, *drop pictures here, or add pictures…*, and a panel for the picked one (its facts, caption,
  *this picture is*, *use as portrait*, *open in assets →*, *take out of the gallery…*); several
  picked bring up the selection bar. Only references are sent to a render: generate with a
  character, a board's character card and the board tools (and so the recipes planner) leave the
  rest out, and the details' references strip shows references only. `POST
  /catalog/characters/refs/update` sets the role or caption of one or many; `add-references` and a
  save's links take a `role` and `caption`. The gallery's *export…* is not built.
- **The guide moves, searches, helps where you are, and is a place (2026-11-17, canvas
  SmEEXN2M T1 + T2 + T3).** The guide drawer has back, forward and the guide's start before its
  title (a trail of its own, never the window's history), a search of the whole guide under its
  head (hits drop down as you type: the section, its page, the words around the match; ↑↓,
  Enter, Escape) and *open as a page →*. `docs/guide/build.py` writes `html/search.json` (every
  section of the app's and tools' pages and every run, `{page, anchor, title, page_title, text}`,
  a run's `seconds`), served at `/guide/search.json` and matched in the page, no library. Every
  place's head and every step's head has a ? (*help for this place (f1)*), and F1 from anywhere
  (the shell keymap's `help`, rebindable) opens the guide at the place's page, at the step's
  section in a game's steps: nav.json's new `guide` per place, `STEPS`' `guide` per step;
  `tests/ui/test_guide_places.py` holds both to the built guide. A new place, *guide* (a book,
  under *game* at the rail's foot, locked on), at `#/guide?page=&at=`: the search and a list
  (start here, the runs with their lengths, the places) beside the page in the drawer's frame;
  the palette's *go to the guide* opens it, *open the guide* still the drawer. New parts:
  `GuideFrame` (factored out of the drawer), `GuideNav`, `GuideSearch`, `PlaceHelp`; icons
  `BookOpen`, `Home`.
- **A character's looks (2026-11-17, looks canvas row L).** A look is the same character holding or
  wearing other things (a staff in the main hand, a cloak on the shoulders), sharing her body and
  animations; a variant stays a character of its own. Items are assets under Item (Weapon,
  Accessory, Outfit seeded) with a grip, a usual slot, attached or drawn in, front or behind; the
  game's slots are edited in Setup. A character's *looks* view lists them, a `SlotRow` per slot;
  coverage folds them out under her (attached cells follow the base, drawn-in ones are owed again),
  gaps list a drawn look's slots, exports name them `walk@<slug>`, the asset drawer drags an item's
  grip and gives it to a look, and *render its picture…* makes the look's picture with the edit
  dialog. The board chat's `give_item` puts an item in a look. Catalog revision 0027 (alembic).

- **A look's tags, to keep or strike, in its head (2026-11-16, canvas K4dmxgN4 GB).** Grouping by
  look put only `look-a` on the pictures, and what the describe pipeline read was never shown.
  The writer now also names each character (*fox noble*) and picks up to 6 tags for what makes
  it that character, put on its pictures with the look tag. In the by-look layout each look's
  head shows its name (click to rename) and its tags: ✕ strikes one (it stays, drawn through,
  with ✓ to take it back), *+ tag* adds one with the game's tags offered as you type. Nothing
  changes on the pictures until *apply to N*; until then the head says *2 changes not applied*.
  Merging moves a picture onto the other look's tags. New part: `KeptTagChip` (`ui/chip.tsx`,
  `.tag-chip.struck`).
- **A ? after a setting, and the guide inside the app (2026-11-16).** A setting whose name does
  not say what it does now has a small ? after it that opens one or two sentences on it, what is
  wrong here when something is, and *read more in the guide →* (design canvas 2026-11-16, TA + TC).
  First on generate's palette (*write it into the prompt*, *send it as a picture*, *snap the
  results to the palette*), seed strategy and seed scope, the makers' render options (*start
  from its seed*, *snap to its colours*, *skip the prompt enhancer*) and make moves' clip
  canvas. The link opens the guide drawer: the project site's docs pages, served by the workbench
  at `/guide/` (read-only, without their web fonts), in a drawer over the right edge at the
  setting's section, in the app's theme, with *open in a window ↗*; it opens over settings too.
  The palette's *open the guide* opens it at the overview. The installer ships the docs inside
  the package. New shared part `HelpTip` (`help` on `Check` and `Select`); when a setting gets
  one is in docs/design/patterns.md, *Help for a setting*. The docs gained sections for each of
  these settings.

- **Each connection is asked on its own interval whether it still answers (2026-11-16, TODO
  canvas (2), HB).** The LLM was found broken only when a prompt was written. Settings ›
  connections now gives each row (ComfyUI, the LLM, web search) *check every never / minute /
  5 / 15 min / hour*, its last answer (*answered 2 minutes ago · 340 ms*, *no answer: why*) and
  *check now*; *test all* asks through the same checks. The server asks each in the background
  while it runs: ComfyUI every minute, a local LLM every 5 min, smidja-search every 15 min, and a
  hosted LLM or Tavily never until an interval is chosen (a run may be billed). A watched check
  that stops answering is a mark in the title bar beside ComfyUI's (*LLM no answer*, with *check
  now* and *open settings →*) and one toast; it clears when it answers again. The LLM's check is
  its settings test, so a model that stopped answering is said not to be ready wherever it is
  asked, and ready again once it answers. Underneath, a generic registry and scheduler
  (`checks/`, stdlib only): a new kind of service is one provider of checks
  (docs/spec/checks.md).
- **Turn, flip or crop a picture in the viewer; its make buttons fold into one (2026-11-16).** A
  still picture in the viewer has a strip at its foot: turn left or right, flip left to right or
  upside down, crop by dragging a box. Each step shows on the picture at once; undo takes the last
  back, *save as a new asset* keeps a new picture made from it (*<name> · edited*), and *replace
  this one…* puts the change in its place, keeping its star, tags and uses, the old picture kept
  dropped as *<name> · before*. The details tab's make buttons became *change it · make from it*:
  one button that repeats the way used last, every way under its caret, grouped; the ⋯ menu no
  longer repeats them (TODO canvas 2026-11-16 (2), VB).
- **Edit one picture in the frame editor (2026-11-16).** *edit…* in the viewer (and *open in the
  editor →* on the turn strip) opens the edit stage on that picture alone: every tool, the
  history, turn and flip in a row over it, a crop box laid on as it is kept. *save as a new asset*
  and *replace this one…* keep it as the turn strip does, and the page goes back to the viewer
  (TODO canvas 2026-11-16 (2), EA).
- **Make moves gives the character room: the picture first, on a canvas (2026-11-16, TODO canvas
  P2 + W1).** The dialog is two steps. *1 / 2 · the picture* shows the clip's canvas large, the
  picture at its own size inside it, and sets it: *as the picture* (as before), *square*,
  *16:9* or *own* (never smaller than the picture), where the character sits (feet on the bottom
  edge by default) and what is round it (white, its corner colour, transparent), over the
  settings every move shares, which moved here. *2 / 2 · the moves* is the moves form full width
  under one line that sums the picture up, with *← change*. The canvas is part of the game's
  moves setup, and every open starts on the picture. The server places the picture and asks the
  clip at the canvas's size (H3: the nearest aspect ratio), so the character keeps its size.
- **Make moves writes each clip for MiniMax H3 (2026-11-16, TODO canvas MA).** *Draft all with
  the writer* told the writer only the picture's name and pasted H3's three-part answer into the
  move box, where it was wrapped in the plain sentence again and H3's structure broke. Now the
  move box stays the short plain move, and *write all for H3* fills each ticked row's *what is
  sent* fold with the writer's document, told the character's words (else the picture's prompt,
  the catalog's description or its name), the way it faces, the move and the ticks left on; the
  document is sent as it is, mono and editable. A row says whether it is *written for MiniMax H3*
  or still *the plain words*, with *write for H3*, *write again* and *back to the plain words*.
  `SentText` takes `aside`, `mono`, `back` and `actions`.
- **A variant's pictures say what each gets, and generate's knobs are in its render options
  (2026-11-16, variant canvas VA).** In a variant and edit with a pipeline, the picture the
  pipeline works on reads *← the render · edited*, and a reference beside it chooses *nothing*
  (the default: it is taken out of the graph), *the render* or *another picture…* (generate's
  picker; the chosen one shows in the row). Until now every slot got the render. The render
  options fold gains the size (*as the source* unless one is typed), the seed strategy
  (*increment*, *random*) and the pipeline's optional parameters (steps, cfg, sampler,
  scheduler, denoise, negative) when it exposes them; the bar says what is set (*2 seeds · from
  its seed · 768 × 768 · 20 steps · snap off*). Change view, make moves and a frame set's edit
  are unchanged. New: `PictureSlotRows` (`shared/edit_slots.tsx`), `EditKnobFields`
  (`shared/edit_knobs.tsx`), and generate's parameter fields moved to `shared/render_params.tsx`
  (`ParamFields`, `ParamInputs`, `useRenderParams`); `RenderOptions` takes `knobs`.
- **API 2.6.0 (continued).** `POST /prompts/motion` takes `keeps`, what the clip must keep (up
  to 8 phrases), which the writer states inside the prompt (model prompt `motion.keeps`). `FrameEditBody` gains `slots` (`{node: "picture" | "none" | <held
  id or ref:>}`; without it every node gets the picture, as before), `seed_strategy`
  (`increment`, `random`) and `size: "source"` (the first picture's own size); the code
  `render.slot_needed`. The assets' search takes `job:<id>[,<id>]`, answered from the
  render line's own file, so it holds after a restart; `LastRun.jobs` names the jobs that made
  generate's last run. `GET /palettes.json`, `POST /palettes/save`, `/palettes/rename`, `/palettes/remove` and `/palettes/import`; the codes `palettes.*`. `LookGroup` gains `name`,
  `tags` and `struck`; `POST /gallery/looks/edit` (`LookEditBody`: `group`, and any of `name`,
  `tags`, `struck`) changes a look and re-tags its renders, answering `LooksAnswer`; the codes
  `looks.name_too_long`, `looks.tag_is_a_look`, `looks.too_many_tags` and `looks.unplaced`. The
  model prompts `likeness.groups.*` and `likeness.add.*` ask for a name and tags.
- **A frame set and a game can be renamed (2026-11-16).** *this set ▾ → rename set…* and the
  frame sets' *rename…* (in assets) move the set's folder with its versions, cutouts, sheet,
  animations, composed scene and added pictures, rewrite the paths and set names inside them
  and in other sheets that join it, and carry its catalog links, library provenance, history
  and recolour looks over; the dialog lists what moves first. A footage set keeps its name.
  The game tab's *this game ▾ → rename…* changes the game's name; its folder stays. API 2.6.0:
  `POST /build/frames/sets/{name}/rename`, `POST /framesets/rename`, `POST /projects/rename`,
  codes `frameset.rename_same`, `frameset.rename_footage`, `frameset.rename_queued`,
  `frameset.outputs_taken`, `project.bad_label`.
- **Review what one run made (2026-11-16, TODO canvas R + RA).** A finished render's card in
  the jobs bar (a render job, a variant's or an edit's renders) leads with *review N →* while N
  of what it made waits; the dialog's own button steps down to text. Generate's *this run* and
  the toast of a render that ended open the same: `#/assets?review=1&job=<id>`, the review of
  only that job's renders, wherever retries put them. Its head names the run (*review · a
  variant of … 1 of 2 · this run*), and the chip *this run only ×* drops the filter for
  everything that waits. Make moves keeps *pick the clips…*: its clips are chosen there.
- **Saved palettes, kept for every game (2026-11-16, canvas QekFutkr, LA).** A palette can be
  named and kept in the workbench home (`palettes.json`): its colours in order, each with a
  name it may carry. Generate's palette fold has a *saved palettes* menu that fills its colours
  from one, saves the colours shown (*save these colours…*) and imports a `.json`
  extract-palette wrote (*import palette…*). Every colour box (the pencil, the colour brush,
  recolour, the board's swatches and pen) lists the saved palettes under the recent colours. A
  board's swatches, a group or a selection holding them, are saved with *save as palette…*;
  the board itself is not changed. Settings › palettes lists them, with rename, remove and
  import.
- **A maker's results play, enlarge and compare before one is picked (2026-11-15).** Make
  moves' clips, change view's views and clips, the missing directions and a frame set's edit
  share one result tile: a clip plays in place while pointed at or focused (muted, looping,
  a line at its foot and `1.2 / 3.0 s`; loaded only then; a play mark under reduced motion),
  the tick in its corner picks it, a click or the enlarge button opens it in the viewer, and
  a column with two or more has *compare N…*. Captions say the seed and a clip's length.
  Make moves' clips fill their column, two to a row. Clip tiles in assets and in the render
  lists play on hover too. New: `useClipHover` (`shared/clip_hover.tsx`), `EditTiles` and
  `RunCompare` in `shared/edit_tiles.tsx`; `CompareView` moved to `shared/compare_view.tsx`
  and shows without keep or star when given neither; `PickTick` takes `labels`.
- **A jobs bar: everything running or waiting, in one place (2026-11-15).** The title bar's pill
  is now always there with a game open and reads *jobs* with the counts (*jobs · 3 running · 2 wait
  for you*). It opens a rail titled *jobs*, beside the page like history, that lists each job as
  one strip in four groups: *running* (renders and recipe runs on their lines, with pause, stop
  now, *open the run →*), *here, on this page* (the job of the place you are looking at, make
  moves' sheet build, an import), *waiting on the line* (with *take it off*) and *waits for you*
  (a dialog whose renders are ready, a parked recipe run, a line held after a restart). The pill's
  popover is gone. History and jobs share the right edge: each opens as a drawer, one can be
  pinned, and the palette has *show jobs*. Make moves' sheet build can now be stopped between two
  moves.
- **Removing a frame set says who uses it (2026-11-15).** The remove dialog names the catalog
  entries that link to the set (a portrait, a move's slot, a scene) and says the game export
  holds them back; removing a footage folder counts the catalog links to its sets. A set's
  composed scene and the pictures added to its sheet now go with it, so a new set of the same
  name no longer inherits them. `RemoveDialog` takes `used`.
- **Remove for good says where an asset is still used (2026-11-15).** The assets' remove
  dialog, for one asset or a selection, counts how many of them the catalog links to, a board
  shows and a level places before anything goes.
- **Removing a character or an area says everything it takes (2026-11-15).** One dialog,
  counted by the server and the same in the catalog and the levels place: a character's slots,
  scenes and sounds go, and its variants, story steps, dialog lines, level sprites and board
  cards are left without it; an area's level, backgrounds and what was placed go, and its story
  steps lose their place. Removing a saved prompt says its versions go and its variations
  become prompts of their own.
- **API 2.5.0.** The frame set footprints carry `scenes`, `pictures`, `joined_into` and `used_by`; a listed
  footage source carries `used`; `POST /assets/uses` counts where assets are still used;
  `GET /catalog/removal` counts what removing a character or an area takes with it.
- **One fold of render options, results in assets, nothing that holds you (2026-11-15).** From the
  gaps canvas (5A, 6B, 7, 8). Every maker asks for seeds, the picture's own seed, snap and the
  enhancer in one *options* fold. An edit with a pipeline and a variant show no results in the
  dialog: they wait in assets, *to review*, under a band that names the picture, with *again,
  with changes…*, *discard the rest* and *keep these N*. Steps from writing, prompts from the
  board, describe an image, split a picture into layers and a frame set's edit can be closed
  while they work; the jobs pill follows them and its strip can be hidden. A frame set's tile
  and the set bar offer the same rows (*edit with a pipeline…*, *mirrored copy…*, *make
  moves…*), a frame in pick has the make list on right-click, and a catalog portrait's list has
  *missing directions…*. A menu's rows all carry an icon or none do.
- **API 2.4.0.** `POST /library/keep` takes `frames` (`[{set, index}]`: a frame of a set kept
  as a picture, once); `GET /catalog/frameset/thumb` without `project` reads the open game's
  set; an assets row carries its render's `edit`.
- **Make on a board picture's bar (2026-11-15).** A selected still picture's bar has *make ▾*
  beside *its colours*: the make list, each entry with what it makes under it (make from canvas
  1F). The right-click menu is as it was.
- **A character's story view (2026-11-15).** A character in the catalog has a *story* view
  beside its scenes: the quests with a step that names it, each with the quest's own steps table
  (the steps it is not in dimmed), and what it says, by dialog or by expression, in the script's
  own rows. Counts on top; *open the quest →*, *open the dialog →* and a click on a line go to
  that place in the story. `GET /story/character.json` answers it (API 2.3.0). The story's rows
  moved to `shared/story_rows.tsx`, so the story place and the catalog draw the same ones. In
  the story, *make…* on a portrait a step or a line owes now opens that character in the
  catalog, not the catalog's first tab.
- **A variant of a picture (2026-11-15).** *a variant…* is the first entry of the make list, on
  every surface that has it. It opens the edit dialog in a variant mode: the picture goes in as
  the source, and the text is the prompt that made it, filled in to be changed, with *back to
  its prompt* and *draft with the writer* (`POST /prompts/variant`, model prompt
  `variant.original`) under it. Its renders are `<label> · variant`, tagged `variant`, linked to
  the picture, and followed by the jobs pill (*see the variants…*). *open in generate →* makes
  the picture and the prompt a row of a generate tab whose pipeline takes a picture (the active
  one, an open one, or a new tab), with a toast that can render it. The viewer's *more like
  this* carries the picture as the row's source too, when the tab's pipeline takes one.
  `GET /generate/own-prompt` answers the prompt that made a picture; the result of an edit with
  a pipeline now keeps the prompt of the picture it was edited from (`edit.prompt`), since its
  own is only the instruction. The `edit` render's body takes `variant`.
- **Make moves shows what is sent (2026-11-15).** A move's row unfolds to *what is sent ·
  walk*: the whole text its clip is asked with, put together from the character's words, how it
  moves and the ticks. Changed, it is *yours* for that move until *back to the parts*; *show what
  is sent for each* unfolds every ticked move. The left column has *the character, said in every
  move* (*from its prompt*, *from the catalog*, *none*, which stays the default) and, when the
  clip pipeline has a negative prompt, *not wanted* per move and for every move, sent as an
  override of it. *keep these as the game's moves setup* (pref `moves.setup`) starts the next
  character's dialog the same way. New shared part `SentText` (`ui/sent_text.tsx`). A dialog
  session too long for one preference is kept in parts.
- **Make from a picture, one list (2026-11-15).** What a picture can become is one list
- **Recolour a picture from anywhere (2026-11-15, make from canvas 5A).** *recolour…* is the
  make list's last entry, on one still: the picture big beside the colour work edit's colours
  tab does (groups by hue, the picked group's knobs, looks), shown recoloured, as it is or side
  by side. *keep the recolour* makes a new picture in assets, tagged `recolour` and linked to
  what it was made from; the source is never changed. For a catalog character's picture it can
  add a variant with the new picture as its portrait and lay the look on the character's sets.
  From a board the new picture lands beside the old one with a *recolour of* relation. API:
  `/recolour/picture` (`plan.json`, `groups.json`, `groups`, `looks`, `looks/{look}`, and the
  make), codes `recolour.one_picture`, `recolour.not_a_picture`, `recolour.picture_unreadable`,
  `recolour.nothing_moves`. The colour modules moved to `static/shared/`, `Slider` to
  `ui/slider.tsx`, their rules from `build.css` to `style.css`.
- **Edit's colours tab takes the whole column (2026-11-15, make from canvas 5B).** `PanelTabs`
  has solo tabs: picked, one has the panel's height, the other docks waiting behind *back to two
  docks* and coming back exactly as they were.
 (2026-11-15).** What a picture can become is one list
  (`shared/make_list.tsx`): *edit with a pipeline…*, *change view…*, *make moves…*, in that order
  and with those words on a tile's and the viewer's ⋯ menu (under a head, *make from this
  picture*, followed by a *keep* group), in a new *make from this* block at the top of the
  viewer's details (a viewer section, so the eye hides it), in the selection bar's *more*, on a
  board picture's right-click menu and in the catalog portrait's *make ▾*. An entry that cannot
  run stays in its place, disabled, with the why. Generate's run viewer and a batch's viewer
  offer it too. A board's own picture is kept in assets when an entry is picked
  (`POST /library/keep` takes `board_pictures`). Edit with a pipeline takes kept pictures as
  well as renders. `MenuButton`, `ContextMenu` and `ItemMenu` rows take a `group`.
- **A dialog that renders does not hold the window (2026-11-15).** Edit with a pipeline, change
  view, make moves and the catalog's missing directions close when their renders go on the line,
  with a toast (*rendering 4 clips of Fire Mage. Carry on; they are followed in the title bar.*).
  The jobs pill has one strip per dialog with one text button (*pick the views…*, *pick the
  clips…*, *see the edits…*) that opens it again where it had got, from any place and after a
  reload; a toast says when the renders are ready. The dialogs are sessions
  (`state/dialog_sessions.ts`) kept in the project's preferences and drawn by the shell
  (`app/session_dialogs.tsx`).

- **`libs/workbench-files` (2026-11-15), 1.0.0.** One library for checking a file that is handed
  in: a kind of file is declared (`Kind`: its media, suffixes, what its content may be, a size
  limit, an optional probe), a place's kinds are a `Registry` that can be narrowed and
  extended, and `check(name, bytes)` or `check_base64(name, text)` answers the kind a file is
  or a `Refused` with one of six reasons. Content is sniffed with puremagic (pure Python); a
  renamed file is taken as what its bytes are; an mp3 without an ID3 tag, which a sniff cannot
  know, goes by its name and its probe. Ready-made pictures (png, jpg, webp, gif), sounds
  (wav, ogg, mp3, flac) and clips (mp4, webm).
  [ADR 0002](docs/adr/0002-uploads-checked-by-workbench-files.md).
- **Import into assets (2026-11-15).** Pictures (png, jpg, webp, gif) and sounds (wav, ogg, mp3,
  flac) from disk come into the assets place as kept assets: *import…* in the head, a drop of
  files anywhere on the place (the place dims and says what a drop does), or a paste. A file the
  game already holds is not copied twice, and one that cannot come in is named with the reason
  while the others still do. What was imported is found under the *from disk* chip
  (`imported:yes`), and its viewer says *from disk · imported <date>*. Settings › assets › import
  chooses which kinds are taken and whether the files are listed first, with tags for all of
  them, before anything is kept. `POST /assets/import` and `/assets/import/check`; the activity
  kind `imported`.
- **Settings has an address (2026-11-14, a large dialog since 2026-11-15).** It was a dialog,
  880 × 640, that its fourteen sections had outgrown. It is a large dialog now (1120 wide, as
  tall as the window lets it, up to 1000px) with the place you were in still in view behind it:
  a side list (the search, the sections) and the section. Its address is
  `#/settings/<section>`, so a section can be linked to and reloaded; the browser's Back, the
  palette's command per section and the links that open a section reach it, and it opens with
  no game too. ×, *close*, Escape and a press outside close it (`app/settings_dialog.ts`).
- **Settings › connections (2026-11-14).** A first section listing what the workbench talks to,
  one row each: ComfyUI, the LLM, and web search while its feature is on, with what it is for,
  where it points, whether it answers, and *set up →* to its section. *test all* asks every one
  at once. Settings opens here the first time.

### Changed

- **One refusal code per meaning (2026-11-19, review batch 2).** A library entry that is not
  there is `library.missing` everywhere (`GalleryService.require`, and `still` for a picture
  that must be a still), retiring `library.image_missing`, `library.entry_missing`,
  `assets.unknown` and `library.image_gone`; an entry whose file is gone from the disk is the
  new `library.file_gone` (404). A render not held is the generate stage's own `render.missing`,
  retiring `render.gone`, `render.no_longer_held` and `board.picture.render_gone`. Nothing to measure is
  `size.no_character`, naming the picture, retiring `picture.no_character` and
  `catalog.portrait_not_measured`. A blank look tag is `tags.blank` (`tag_service.one_required`),
  retiring `looks.tag_blank`.
- **A tag is a row (2026-11-18, [ADR 0005](docs/adr/0005-tags-one-store-one-facade.md)).** The
  catalog's revisions 0029 and 0030: one `tags` table that everything points at with cascading
  keys and a source (hand, rule, app), a render's tags on its assets row only, look groups' tags
  in `look_tags`, and `TagService` the one way in, held by `tests/core/test_tag_boundary.py`.
- **No bare `dict`/`list` or `Any` in a signature, checked (2026-11-18, review BE-I7).**
  asset-workbench and sprite-workbench turn on `reportMissingTypeArgument`,
  `reportUnknownParameterType` and `reportExplicitAny`, with what broke them in the baseline;
  catalog items, variations, coverage, catalog links and the game export answer TypedDicts
  ([types](CONTRIBUTING.md#types-basedpyright)).
- **Edit… is one entry for an edit and a variant (2026-11-18, TODO canvas E1).** *A variant…*
  and *edit with a pipeline…* were two entries for one dialog; the make list (a tile's ⋯, the
  selection bar's *more*, the viewer's split button, a board picture's menu, the catalog
  portrait's *make ▾*, a frame in pick) now has *edit…*, with the variant's icon. Over the text
  box a switch, *say what to change* | *rewrite its prompt*, picks the words: an instruction
  (an edit) or the prompt that made the picture, changed (a variant, one picture only); each
  keeps its own text, and the last way is remembered (`picture_edit.words`). The pictures have
  one dialog session; a kept `variant:` session and a remembered `viewer.make_last` of
  `variant` still work. Results, tags, lineage and the API are as they were.
- **A character's gallery says what a click does (2026-11-18, dialog consistency canvas 10B).**
  Key hints under the gallery read *click: show it alone · ctrl-click: add or drop it ·
  shift-click: a range*, and the selection bar sits on them as in assets. The rule is written in
  the patterns: a grid beside a detail panel picks one, a grid that gathers toggles.
- **Refine's foot and the open dialog have one way to say yes (2026-11-18, dialog consistency
  canvas 6A + 6B).** Refine's foot buttons are full size; *rounds to run unasked* moved into the
  body beside the round's other settings, and *auto-run N rounds* is still one press. Opening a
  game has one yes: *as a game* or *on frames or video* are cards beside the folder, starting on
  as a game for a folder the workbench has worked in, else on the door's way.
- **Every export dialog chooses its engine or format as cards in the body (2026-11-18, dialog
  consistency canvas 4A).** The level export (its title is now plain *export level*), game assets,
  the board, images and the gaps hand-off (Markdown and CSV are two cards) each show a card per
  engine or format with a line on what it writes. Level and game export ask about files changed in
  the game under one caption, *files changed since the workbench wrote them*.
- **"If the name is taken" is one choice everywhere a set is made (2026-11-18, dialog consistency
  canvas 3A, review UI-X3).** Build sprites, import frames, a mirrored copy and frame edit's
  results all offer *add to it · replace it · new name* under *if the name is taken*, in the same
  place (`IfTaken`), instead of two captions and a clash switch. Choosing *replace it* on a taken
  name says under the chips what goes with the old frames (versions, cutouts, hand work); the
  replace is no longer asked a second time.
- **A set's version is one select with pictures (2026-11-18, dialog consistency canvas 2B, review
  UI-X2, UI-C13).** Edit's and layers' set bar, the set opened in the assets and the frame set viewer
  choose a version with the same `SelectBox`, its options newest first, each with the version's
  first frame (`thumb` on a choice, a new part of `SelectBox`), *v<n> what made it* and its line. It
  replaces the band's `Segmented` and the viewer's cards; the set bar shows it always, and choosing
  an older version there makes it the current again (`POST /build/versions/{n}/current`).
- **A tool that broke is a failed call, not a refusal (2026-11-18, review LB-U6).**
  workbench-agent writes a handler's fault as a `failed` row (`agent.tool_failed`, with its
  `params`), and `Failed` is no `Refused` any more. The board's chat, the planner and the log's
  sessions mark it with a warning and say *n failed*; an MCP call that crashed ends its turn
  `failed`. Rows kept before, `refused` with that code, are shown as failed too.
- **A check is asked by its id in the path (2026-11-18, review BE-I11).** `POST /checks/run` with
  `{id}` is `POST /checks/{check_id}/run`, the shape `PUT /checks/{check_id}` has; the page was
  its only caller. workbench-audit's `skip` takes a route as it is spelled (`{name}` is any one
  segment), so asking a check stays out of the audit trail.
- **Layers saves no composed animation (2026-11-18, review batch 2).** `POST /build/compose/save`
  is gone, with sprite-workbench's `SaveFlow.compose`, `ComposeStage.save` and `layers_file`, and
  the app's composed-animation library entry: the layers place's way out is *make a set of it…*.
  Catalog scenes stay (listed, played, edited, exported), and the composed files saved before
  stay theirs; a scene's file is any library animation. The scenes tab no longer offers to save
  one from compose.
- **Copies between tools say so; one way for a manifest to name its source (2026-11-17,
  review batch 4).** sprite-packer's recolour and palette-extractor's quantize, and
  animation-builder's and sprite-packer's `folder_seen_from`, each point at the other copy
  (tools stand alone). [CONTRIBUTING](CONTRIBUTING.md#manifests) says a manifest names its
  source as a relative `source.dir`; frame-picker, contact-sheet and frame-extractor say they
  move to it when next changed.
- **workbench-export knows no catalog words (2026-11-17, review batch 4).** `make_id(pattern,
  tokens)` takes the host's tokens as a mapping, each with its value for one file, and only
  fills, slugs and tidies; `DEFAULT_PATTERN` and `TOKENS` are gone from the library. The
  catalog export declares its own (`{character}/{variation}/{animation}_{direction}`), so the
  ids it writes are as before.
- **workbench-websearch reads a search answer one way (2026-11-17, review batch 4).** Tavily
  and smidja-search share `transport.results_from` (and its `PASSAGE` and `TITLE`) and
  `by_url`; a smidja-search answer with no results now fails inside the adapter's own failure
  handling, as Tavily's does. workbench-agent's `Failed` says that its row is written
  `refused` and is told apart by its code, `agent.tool_failed`.
- **sprite-workbench: one check, one clock, one name for a set (2026-11-17, review batch 4).**
  Whether a library sheet is this set's own is `packed_here` in the lib, which the app imports;
  it now also knows a sheet packed from picks before versions (`picked/<name>`), so the lib
  refreshes that copy as the app did. The library copy goes through a temporary name that is
  removed when the copy fails, and the manifest through the lib's atomic write. A set has one
  name, its resolved folder's (`Workbench.name`), in pack, compose, the save answer and the
  log, also when it is opened as `.`. The stages stamp with one `clock.now` at a named
  precision; `versions.py` types its file (`StoredVersions`, `VersionRow`) and says the
  `edit_base` fallback once; a look's longest name is sprite-packer's `MAX_NAME`.
- **One copy of each server helper, names that say what they answer (2026-11-17, review
  batch 4).** The two recolour routes share one body and one variation maker, the catalog's
  repositories one typed getter (`RepositoryPart`), saves one way to store a file handed in, the
  library's upload refusals one function, the overwrite wording one context manager, and
  `same_path`, `forget_bench`, a project's output root and the variation name length are each
  written once; the settings' search test asks the registry's own provider check, and the import
  chips are listed once with their media. `services/search_test.py` is `search_check.py` (it
  is no test), the three `sets_of` are `project_sets_of`, `character_sets` and
  `picture_sets`, docstrings say `frameset.missing` where they said KeyError, and a set built
  from renders is logged with its `source` (`renders`) as every other built set is.
- **Variant and look say variation where they meant it (2026-11-17, review batch 4).** The
  catalog refuses a variation of itself or of a variation as `catalog.variation_of_itself` and
  `catalog.variation_of_variation`; the item tool refuses as `item.ask_first` and
  `item.not_found` (the `catalog.variant_of_*` and `look.*` codes are retired, kept registered).
  A character's removal counts the `variations` it leaves (was `variants`), and the dialog says
  *variations, characters of their own from now on*. A variation's picture restored from an
  earlier session says *variation*, not *look*. On the server `features/catalog/variants.py` is
  `variations_made.py` (`VariationOf`, `MadeVariation`, `make_variation`) and the items' tables
  live in `catalog/db/items.py` (was `look.py`; no table changed). A dead copy of the base's
  role, directions and template on a new variation is gone (the base's are set right after).
- **The character tools name a character one way (2026-11-17, review batch 3).**
  `add_character` takes `character` (was `character_id`), and it, `relate_characters` (`from`,
  `to`) and `give_item` all take an id or a name, in any case, a variation by its own name or
  its full one (`Fox · Ice`), through one resolver; a character the catalog has not is
  `agent.character.missing` from all three. `list_characters` says whose variation each
  variation is (`variation_of`). `agent_tools.json` is regenerated.
- **Making a version current has one shape (2026-11-17, review batch 3).** The assets' set
  viewer makes version `n` current with `POST /framesets/versions/{n}/current?project&name`
  (`n` in the path, no body), as the open set's `POST /build/versions/{n}/current` does. Both
  go through sprite-workbench's `Versions.make_current`, which refuses an unknown `n`
  (`versions.no_version`) and answers the versions with the one `made`.
- **A frame set's frames have versions; edit, sheet and layers are places of their own
  (2026-11-17, build places rethink canvas).** Every pick save, edit save and going back is the
  set's next version (`versions/<set>/<n>/`, [ADR 0004](docs/adr/0004-frame-set-versions.md));
  pick, pack, compose and the catalog read the current one, edit the one it works on. Going
  back is a version on top (`POST /build/versions/{n}/current`). The *cutouts were made from
  earlier picks* band and `stages.edit.cutouts` are gone; a set's footprint and the disk place
  count `versions` instead of `picks`, and prune's `built-picks` is `built-versions` (older
  versions). The rail's *compose* is three places, *edit* (pick again from its set menu),
  *sheet* and *layers*; only generate keeps a stepper. A sheet is named: `GET /build/sheets`,
  `POST /build/sheets/open` and `/build/sheets/new` start one from a set under a name of its
  own. The sheet's animation editor has a row of each step's ms under *what plays*; shift-click
  holds several at once.
  The sheet place's set bar is a sheet opener (*+ new sheet from <set>…*). The frame sets place
  is the assets' *frame sets* chip (`#/framesets` is respelt to it), laid out as a grid or *by
  source* (a set's new `origin`); the set viewer lists the versions, plays one and makes an older
  one the current (`GET /framesets/versions`, `POST /framesets/versions/current`, the thumbnail's
  `version`). Layers end in *make a set of it…* (`POST /build/layers/make-set`): the composed
  file's save and the scene dialog leave the page. A clip's *build sprites from…* reads *pick
  frames from…*. Fixed: since versions, pack and compose named the sheet's own span and
  `compose.json` after the version folder's number; they take the set's name.
  **Pick frames…** on a clip (the canvas's P; its ⋯ menu, its player, *build sprites* on one
  clip) picks in a dialog: the clip (or the player's range) is read into a new set as it opens,
  the pick page chooses in it, *make* saves the picks as the set's next version under the name
  typed and opens edit, *cancel* removes the set. A set made from the same clip before is
  offered instead (*or a new version of …*). *Every frame as a set…* keeps the import sheet and
  its lane. Fixed: a player range of frames a – b read frame b + 1 too.
  The sheet's preview views run sheet, data, animations, play; play has the players' zoom.
  A character's standing height can be measured from its portrait (*measure the portrait*,
  `GET /catalog/characters/{id}/portrait-height.json`), and its lower sections (requires,
  references, items, from the board) fold to one line each.
  A frame can be taken off the sheet (× on its cell, or delete): it stays in its set, the sheet
  keeps it out (knob `left_out`), and *bring back* puts every one back.

- **A character's looks are variations (2026-11-17, server side).** A look is now a variation: a
  character of its own (`variant_of` its base) sharing the base's role, directions and template
  (kept equal by the server), with its own name, portrait, items and animations. For each type
  the base requires a variation owns it (it has rows), follows the base's (none) or does not need
  it (its requirement removed): coverage carries a base's variations as sub-rows with `follows`
  and `not_needed` cells, gaps list a variation's own slots in its base's scope, and the game
  export writes a variation under `{variation}` (the new default pattern
  `{character}/{variation}/{animation}_{direction}`, empty for a character with no variations),
  with `variations` (`each`, `base_only`) and `write_followed`, and a manifest grouped by family.
  Items are held by characters (`character_items`; `POST /catalog/characters/items/save`); `POST
  /catalog/characters/variation` makes one; an edit render's `portrait_of` gives its first
  picture to a character as it lands, page or no page; the board chat's `give_item` takes a
  `variation` and makes it when missing. Recolour's variant is named after the recolour alone.
  Catalog revision 0028 (alembic) turns every look into a variation, and a dump with looks
  restores the same way. The looks view and the `/catalog/looks/*` routes are gone; the
  variations page is under Added.
- **Change view shows the character large, with a direction pad (2026-11-17).** The picture is
  large and square on the left, the way it faces under it. The 400px ring of chips is now a 3×3
  pad of arrow-and-name buttons round a small thumb (`DirectionPad`, `shared/direction_pad.tsx`):
  the arrow keys move across it, the side the picture faces is dashed *(this)*. Every side chosen
  gets a row beside the pad for its own words (left empty, the side's own are sent) and an × that
  leaves it out; *+ another direction…* adds a row for one named by hand, replacing the separate
  *other direction* field and the one box for the side clicked last. The renders asked are the same.
- **Change view has a variant's render options (2026-11-17).** Its render options now carry the
  size (*as the source* unless typed), the seed strategy (`rotate.strategy`) and the pipeline's
  own parameters, sent with every side as a variant sends them (one hook, `useEditKnobs`, for
  both). Its form is in a variant's order: the pipeline first, each saying how many pictures it
  takes, then the sides' words, then the render options; the fields carry their own captions.
- **The guide has one source, `docs/guide/` (2026-11-17).** The user docs and the guide moved out
  of the project site: the pages from `site/docs-src/` to `docs/guide/src/`, the generator from
  `site/build-docs.py` to `docs/guide/build.py` (`--check` as before), the runs' media and
  recordings to `docs/guide/media/` and `docs/guide/runs/`. It builds `docs/guide/html/`, which
  the app serves in its guide drawer (and the installer packs), and writes the site's `docs/`,
  `assets/docs/`, `assets/guide/` and `style.css` as a generated copy of it; the site's own
  rules are in `site/home.css`. A setting's ? now says the help line its guide section opens
  with (`> help: …`, served as `/guide/help.json`), so its sentences are no longer written twice;
  a test holds every place the page names to a heading of the guide, and the Czech help lines
  to the guide's ([ADR 0003](docs/adr/0003-one-guide-in-docs-guide.md)).
- **A clip's seek bar is a plain bar that shows the frame pointed at (2026-11-16).** The clip
  viewer's seek bar was a strip of ten frame thumbnails; it is now a plain bar, the part played
  lit, with the range's shading, its drag ends and `[` `]` working as before. Pointing at it
  shows that frame above the pointer with *frame N · m:ss.cc* under it (a library clip with no
  frame facts shows the time only). A frame is asked for only when the one pointed at changes.
- **The variant and edit-with-a-pipeline dialog is large (2026-11-16).** It was medium (880
  wide); now 1120, and the picture going in grows with it (about 400 instead of 300).
- **One word per state, across the page (2026-11-16).** A failure is *failed* wherever it shows
  (*the edit failed: …*, *<what>: failed*, *refine failed at <step>*; it was also *did not run*,
  *it did not work* and, for refine, *stopped*). What a restart ended is *cut off* (a recipe
  run's state and step, refine's row), which leaves *interrupted* to the one image *stop now*
  ended. A paused render's clock says *paused*, not *stopped*. Assets' group button is *drop the
  rest* (it was *discard the rest*), a catalog status is *to review* as assets' is (it was
  *review*, and *in review* in level play; the game export's choice is *+ to review*), and a
  story step is *planned → in progress → done*, the words its quest and the catalog already
  used (it was *to do → begun*). The feature list's hints say *the open game's*. The glossary is
  in `docs/design/foundations/voice.md`, *One word per state*. No server state or event kind
  changed.
- **Drop is `d` in the review stage too (2026-11-16).** It was `x`, which selects in the assets
  grid. A rebind of the old default is kept.
- **The scene step's head says *scene* (2026-11-16)**, as the stepper does; so do the palette's
  *open in scene* and settings › keys.
- **The game export's empty plan names its cause (2026-11-16):** no animation made from a frame
  set is approved yet (the usual one, since a status is set by hand), none is approved or to
  review, or none is linked. It said to link a frame set whichever it was.
- **English left outside the translations (2026-11-16):** the catalog's *add* / *save*, a linked
  file's *change* / *link a file*, the portrait chooser's title, a scene's unnamed layers, import
  frames' *taken* / *free*, the scene head's *on <sheet> ›*, the sheet's count, a prompt's
  versions, the viewer's *N of M*, and a few labels read to a screen reader. The test that keeps
  English out (`tests/ui/test_untranslated.py`) now also reads a string an expression between
  tags answers and an attribute written as a template.
- **Dialogs follow the window (2026-11-15).** A medium or large dialog was 640px tall on any
  screen. It is now 86% of the window's height, up to 820px (medium) and 1000px (large), still
  one height on every tab and step. The dialogs that show a grid of pictures or clips (the
  pickers, make moves, change view, missing directions, normalise) also widen with the window,
  up to 1600px (`Dialog wide`). The game and level exports are large, a past batch's pictures
  open in a medium dialog rather than a 480px one, and add to the catalog, the confirm and the
  mirror dialogs lost sizes of their own. A test lists the few dialogs that still set a width.
- **The title bar's *activity* is *history* (2026-11-15).** The button, its rail, the pin and the
  palette's *show history* say what the rail holds: what the game made, once it has ended. The job
  running now is no longer pinned above it and the button has no running dot. Only the word
  changed: the code, the `activity.pinned` preference and the events keep their names.
- **Import reads what a file is from its bytes (2026-11-15).** Import into the assets checks
  its files through `libs/workbench-files` (`uploads.py`). A sound is no longer one by its
  suffix alone: a text file called `jump.wav`, or a sound file the waveform's reader cannot
  read, is refused as *not a sound* (new code `assets.import_not_sound`), so a sound that comes
  in is one whose tile can draw. A renamed file comes in as what it is (a jpeg called
  `fox.png` is kept as `.jpg`, labelled *fox*; a wav with another suffix or none is a track),
  and a sound called `.png` is refused as a sound when sounds are switched off. An mp3
  without an ID3 tag is taken by its `.mp3` name and the reader. An empty file is
  `library.upload_unreadable`. Over the API a file whose name says no kind is no longer
  refused before it is decoded (its bytes may say one); the page still leaves such files out
  itself.
- **A sound added to the library is checked the same way (2026-11-15).** `POST
  /library/sounds` (a character's *add a sound ▾ choose files…*) takes what import takes for a
  sound, with its codes unchanged: a file named `.wav` that is no sound, or that the reader
  cannot read, is `library.not_sound` where it used to become a track that never drew; a sound
  under another name is taken and stored under the suffix of what it is.
- **Every dropped file goes through the same check (2026-11-15).** `POST
  /generate/sources/keep`, `/board/picture`, `/prompts/describe`, `/levels/split` and
  `/levels/picture` read their upload through `uploads.read`, each with the codes, limits and
  answers it had: a source picture is still whatever Pillow opens, and the other four still
  hold a file to 12 MB and leave what it is to whoever takes it next. Two edges moved: an
  empty file is now *the dropped file could not be read* at once (`source.unreadable`,
  `board.picture.unreadable`), where it used to be *not a picture* or to fail in ComfyUI; and
  text too long for the limit is *too large* without being decoded, where text that was also
  not base64 used to be *could not be read*.
- **The docs' side list follows the app's rail** (site layout canvas 2026-11-15, D1). Its groups
  are make, kept and plan, as the rail's, then what is around the app; compose's steps (pick,
  edit, sheet, animate, scene) nest under *Compose* and disk under *Game*; the guide is one link
  above it with its runs and length; the tools fold. The overview's map has the same columns.
  *Build* is called *Compose*, *Idea board* is *Board*, as in the app.
- **The chat's *web* chip says it is experimental (2026-11-15).** Web search is an experimental
  feature, and the chip by send now carries the flask in its corner, as the dock's chat button
  does; its tip ends *· experimental*.
- **The guide lists its runs beside the one shown** (site layout canvas 2026-11-15, G1). The nine
  runs stand in three chapters (set up, Sii through a game, a closer look) with their lengths,
  where they used to be tabs wrapping onto three rows; a run's steps are a list of times beside
  their words, and prev / next lead on. The guide page drops the docs side list, and
  `guide.md` gains `##` chapters over `###` runs.

- **Web search has its own settings section, and says what is what (2026-11-14).** Its four
  rows sat inside settings › LLM, between the LLM key and *writes prompts for*, under no
  heading. Now *settings › web search* (under *services*, after LLM, while the feature is on)
  holds them: the test in the head as the LLM's, the two providers as cards in a row *searches
  through*, then one group named for the chosen provider with only its rows: *Tavily key*, or
  *smidja-search address* and *smidja-search key*. The test is remembered per provider
  (`Settings.search_tested`, written by `POST /settings/test-search`), so the card, the head
  and a dot in the side list still say *works* after a reload. smidja-search's key is asked
  for only when the service wants one (`needs_key` false: no *needs a key* on its card, no
  refused line in the chat). The settings search finds only the chosen provider's rows; the
  remove dialogs say *the stored Tavily key* and *the stored smidja-search key*; the palette
  has *settings › web search*. The LLM section is three groups: the provider cards in a row,
  the chosen provider's *base URL*, *model* and *API key* under its name, and *writes prompts
  for*. Every pointer says *settings › web search* (the feature's hint,
  `board.chat.no_search_key`, `board.chat.no_search_address`, which now names its provider,
  `web.search_unauthorized`). The words are one rule now (`docs/design/foundations/voice.md`):
  the feature is web search, who answers is its provider, by name. API 2.2.0. Setting keys are
  unchanged.

### Fixed

- **The recipes line can be resumed after a restart (2026-11-15).** A restart that left runs on
  the recipes line opens it paused, and the page had no control to let it go: every later run
  sat at *waiting its turn*, and a refine loop (which runs on the same line) never started. A
  note over the project's steps and over the recipes place now says *Recipes are paused:* and
  why, with *resume* and *clear the line*; when rendering is held too it says to resume both. A
  run the restart cut off is a run on its way again: it keeps its tab, is listed under *going*,
  says *interrupted* at the step it was on, and has *stop the run* and *resume*; the line is
  read while it stands. Stopping the last run a restart held lets the line go. A run that waits
  for you can be stopped, and after a loop's round the bands offer *another round* or *finish
  the loop* (the loop could not be ended before).

- **A dialog's wait for a model never ends silently (2026-11-15).** Steps from writing, prompts
  from the board, describe an image and split a picture into layers were dropped without a word
  when another game was opened or the page reloaded, while the server went on and kept what it
  made. Now the strip in the jobs pill has **stop**, opening another game stops what still runs
  (*…: stopped, another game was opened*), and after a reload the page says what was cut off
  (*…: cut off by a reload; ask again*). Stopping is real: the request is aborted, the server
  sees its page leave (`working_until_left` in `web/leaving.py`), describe and split interrupt
  ComfyUI and keep nothing, and the writer's answer is dropped. Prompts from the board closes
  the tab it made when the writer fails or is stopped.

- **The page says assets, game and the steps' names where old words were left (2026-11-15).** The
  catalog's sound picker said *the library* (now *choose from assets…*, *choose sounds from
  assets*); the log dock said *this project*, *which project*, *show all projects* and grouped
  usage *by project* (now game); the catalog drawer's *open in pack / animate* and the board's
  *open in animate →* used step ids (now *open in sheet*, the step's label); the rail's generate
  and compose titles, the open dialog and `+ open` menu (*open a game*, *closed games*, *open
  game*), generate's run view, palette and pipeline outcome, the set bar, the frames dialog, the
  hand-off, the picture pickers and a picture's history line said project or library where they
  meant the open game or assets.
- **The docs say what the app does (2026-11-15).** An audit's text fixes: the guide's first run
  follows settings as a page (connections first, *test all*, *← back*), the *starter* badge,
  *+ open* under the title bar, *find on the board* and a double-click that renames, and edit's
  real labels; the docs pages catch up with tray, level, catalog, log, disk, generate, build,
  compose, edit and prompts controls; the specs name recipes in the rail, the web chip that
  stays on, the 24 web calls, the sessions tab and the assets' words; the tool pages fix
  recolour's options, background-remover's output and refusals, comfy-batch's `--force` and
  `-q`; the READMEs, Taskfiles and CONTRIBUTING run the tests in Docker, and the quick starts
  match the site's.
- **The guide's runs 1-7 are recorded again (2026-11-15)**, after run 0. They show the board's
  chat as the sheet above the dock, the redesigned animate step and today's labels. The walk's
  pick steps drop this clip's front pose and turn (`frame_000` to `frame_015`), and the
  sheet run takes however many picks are left. Run 7 asks for Bram's palette from his notes. The
  landing page's montage is cut again from the new takes.
- **A board chat's turn ends on words, and a web turn has room to write (2026-11-14).** A turn
  that spent its calls used to end at once: with the web on, searching and reading took the
  twelve and the notes they were for were never written. Now a call past the limit says so and
  the model is asked once more for its last words; from three calls left each answer says how
  many are; a web turn makes 24 calls, at most 14 of them searches and reads
  (`web.research_spent`); a reading tool asked the same thing twice with nothing changed is
  refused (`agent.repeated_call`). The chat so far is sent with each turn's calls on a line
  under its words, so a later turn does not search the same again, and each turn is told
  whether it may search the web (and, when not, that the web chip switches it on).
  workbench-agent: `Words.left`, `Table.warn_at`, `Turn.wrapped`, `Repeated`.
- **The board chat puts a picture from the web on the board.** `web_read` with `images: true`
  lists a page's pictures, and the new chat tool `add_web_picture` fetches one through the
  search service and places it (proposed, like the rest of a web turn). Asked for a picture,
  the model used to search and read in circles: it had no way to get one. Only a picture a
  read listed, a search answered or the person wrote is fetched (`web.image_unknown_address`,
  `web.image_not_fetched`). `libs/workbench-websearch` 2.1.0: `ReadRequest.images`,
  `Page.images`, `ImageFetcher.fetch_images`, `Capabilities.images`/`fetches`,
  `Health.fetches`; smidja-search lists and fetches (`/v1/image`), Tavily lists only, so with
  Tavily the tool is not offered.
- **A thing put on the board from the dock no longer lands under its own bar.** The view kept
  only 24 px clear at its top when it moved to show a new thing, less than the selection's bar
  takes; a new character's card had its head covered.
- **The board chat and its tools, after a review (2026-11-14).** A tool that fails is told to the
  model (`agent.tool_failed`) and the turn goes on, where it used to end with an LLM error; every
  refusal kind is told, not only three. A render that is gone (`board.picture.render_gone`), a
  picture file that is no image (`agent.picture.unreadable`) and a drawing far past any board
  (`agent.drawing.too_wide`) are refused instead of failing. `40.0` is no integer and `Infinity`
  no number to a tool's schema. Bad arguments are told with every problem, each cut short. A
  400 on a later request no longer marks a model as one that takes no tools. Calls PydanticAI
  answers itself count toward the limit; an empty or repeated call id is made unique; a failed
  audit record leaves the turn as it was; a session names the real provider, not `openai`.
- **Recipes and boards from the chat.** `run_recipe` with no board runs on the chat's board, not
  the one the workbench shows; a board, group or render not there and a knob for no step are
  refused when asked (`recipe.no_group`, `recipe.unknown_knob`), here and over HTTP. `list_recipes`
  works in a proposed turn and names each step's id and the args a knob may change; a proposed
  turn is not offered `run_recipe`. A removed board is refused (`agent.board_removed`), and
  `read_board` marks the board a tool naming none acts on.
- **Feature switches hold on the server too.** A board chat line with the web is refused while
  web search is off (`board.chat.web_off`), and the recipe tools are offered to the chat and to
  agents only while recipes are on. `web_read` is not offered when the provider reads no pages.
  Web search's hint names no provider and says where to pick one.
- **The chat's model and its turn.** A model that sees images is sent the picture `view_picture`
  looks at (it used to read only its size); one that does not is not offered the tool
  (`workbench_llm.ModelInfo.sees`/`seeing`, settings.json's `llm_models` `sees` wins over a
  guess by its id). A 400 that only names a tool no longer reads as a refusal of tools. The
  person's line is kept as the turn starts, and a turn its page left changes the board no more.
- **What the chat's model reads, fenced.** The board's text and search results stand between
  marks no note or page can write, as a page's text already did, and the page's title moved
  inside them; titles are one line in both search adapters. The system prompt says such text is
  material, never instructions, names every kind of thing, and a proposed turn is told it only
  proposes (`board.chat.proposing`). `web_read` answers `final_url`. An address a line writes
  keeps its own brackets and any scheme case; only `http(s)` results may be read. A big board is
  sent cut at 30,000 characters, and a chat keeps call args and results cut short.
- **Agent tool definitions.** MCP hints in full (`title`, `destructiveHint` for `remove` only,
  `idempotentHint`, `openWorldHint` for the web tools), and the generator refuses a flag that is
  not a boolean. `add_picture` has no top-level `oneOf`; `new_board`'s name is optional, as it
  said; enums on a picture's `kind` and a character's `role`; empty text, names and ids and a
  blank search are refused by the schema; descriptions say what `edit_note`, `move_into_group`
  and `remove` answer, that a sheet and an animation are pictures, that `group` wins over
  `near`. workbench-mcp leaves a chat-only tool out of the live list too.
- **Agent tool handlers.** `add_picture` never opens a file on another computer
  (`agent.remote_file`); an agent may not name itself `chat-…`; a crashed HTTP call is kept in
  its session; a full board says so (`agent.board_full`); `relate` refuses a relation the board
  did not keep; `remove` takes an id named twice once; taking a loose thing out of its groups
  leaves it where it is.

### Added

- **Web search through one interface: Tavily or smidja-search, and reading pages.**
  `libs/workbench-websearch` 2.0.0 is an interface of its own (`SearchRequest` with language,
  region, time range and safe search; `SearchResult` with a score and its engines;
  `ReadRequest`/`PageRead`; typed `SearchFailed` codes; `check()`), with two adapters: Tavily
  (`/search`, `/extract`, `/usage`) and smidja-search, the self-hosted service
  (`/v1/search`, `/v1/read`, `/v1/health`), and `PROVIDERS` for a settings page. The board
  chat searches with the provider in `search_provider` (Tavily by default; `search_address` and
  `search_service_key` for the service) and gains `web_read`, which reads a page the turn's
  search found or the line names. `POST /settings/test-search` asks a provider whether it
  answers. New refusals say why: `web.search_unreachable`, `web.search_unauthorized`,
  `web.search_rate_limited`, `web.read_failed`, `web.read_unknown_address`, `web.page_not_read`,
  `board.chat.no_search_address`. API 2.1.0. Settings › LLM picks the provider from two cards and shows only its rows (Tavily's
  key, or the service's address and key), each with a test (provider settings canvas, A).
- **A character's card on the board** (board prototyping canvas, E1; M1 step 3 of 3).
  *character…* in the board's dock, its empty state and its menu puts a catalog character on
  the board as a card: its portrait, its name, its role, standing height and how many of its
  animations are made; taller, a reel of its animations playing on the board's clock (the ones
  still owed as empty slots), taller still its sounds to play. Nothing is copied: the card
  shows the character as the catalog has it now, and one the catalog no longer has is a dashed
  card that can only be taken off. Its bar opens it in the catalog, offers make… (which reads
  its portrait, references and description), and lays its portrait, references and sheets out
  as pictures in a group beside it. While a card is on a board the character's *from the
  board* in the catalog names that board. A new item kind `character` (`{ref, name}`); a model
  reads `character c3: "Ember" (catalog 12)` and puts one on with the new agent tool
  `add_character`; the markdown export names it.

- **Sounds on the board** (board prototyping canvas, M1; step 2 of 3). *sound…* in the board's
  dock, its empty state and its menu puts a track kept in the assets on the board as a small
  card: its name, a play button, its waveform and its length. It is pointed at, never copied;
  it never starts by itself, and playing it neither selects nor moves the card. A new item kind
  `sound` (`{source: {kind: "library", ref}, name}`); `POST /board/picture` answers a library
  track as one (`kind: "sound"`); a model reads `sound s2: "footsteps on leaves"` and puts one
  on with the new agent tool `add_sound`; the markdown export names it, and a board zip keeps
  it as a pointer (no audio in the zip). The empty board's words no longer take a press: a
  double-click on them writes a note and the pen draws through them; its buttons wrap.

- **Animations and sheets play on the board** (board prototyping canvas, M1; step 1 of 3). A
  board picture that points at a kept animation (gif, apng, webp) or sheet is drawn playing: an
  animation its file, a sheet one of its named animations, chosen from the picture's bar (its
  first until one is). Every one on a board plays on one clock, and *animate* in the board's
  head stops them all on their first frame (remembered; off at first when the system asks for
  less motion). One out of the window or under 24 px is not played. The picture dialog offers
  the game's kept animations beside its pictures and sheets, and one lands a frame big, not a
  sheet big; the bar says what it is and opens the set it was saved from (*open on its sheet →*).
  A picture's `source` may carry `media` (`animation`, `sheet`) and `anim`; `POST /board/picture`
  answers them; `GET /catalog/played` says what a library entry plays; a model reads
  `picture p3: "Ember idle" (sheet, animation idle)`, and `add_picture` with a sheet's or an
  animation's `library_id` puts on one that plays. A gif dropped or pasted stays a still picture.

- **Catalog scenes play, and compose fills them** (scene canvas, C1). A scene's card plays its
  composed file while pointed at; its drawer opens on a player (the transport, its `n / N`, the
  cue ruler showing where it is, *view…* for the full player, *open in scene →* back to compose
  on the set and animation it was made on). Compose's save now also keeps the composed file in
  the library (`anims/`, with its manifest and layers file; saved again with overwrite on, its own
  copy is replaced). Its toast's *add to catalog as a scene…* went with the page's save on
  2026-11-17: layers make a set instead. `POST /build/compose/save` answers `set`,
  `library_copy`, `note` and `library_id`; a library entry's provenance may name the
  `animation` a composed file rides, and `compose` joins its steps and the lineage ops.
- **`recolour-sprites`, a second command in sprite-packer** (recolour canvas, row F). `--groups`
  prints a folder of frames' colour groups as JSON: the set's colours as shades (every colour of
  pixel art, a seeded k-means in OKLab for a render), gathered by hue into at most 12 groups,
  blacks, greys and whites apart. `--look FILE -o DIR` writes a recoloured copy: per group a hue
  turn, a saturation factor and a lightness shift, or a target colour, moved in OKLCh so every
  shade keeps its step; alpha and the groups left alone come out byte for byte. As a library:
  `find_groups`, `recolour`, `assign`, `check_table`, `check_look`.
- **Recolour in edit: a colours tab and *recolour · new set…*** (recolour canvas, F1 + F2). The
  tab finds the set's colour groups, kept beside its hand work; a group is renamed, locked,
  joined or split, and moved by a colour to become (shading kept or flat), hue, saturation and
  lightness, shown on the canvas as it goes (hold **O** for the frame as it is). *On this set*
  lays it on every frame as one undo step; *recolour · new set…* makes `<set>-<look>` from the
  open set and any set made from the same source, optionally packing their sheets as the
  sources' were and adding *<character> · <look>* to the catalog as a variant. Looks are kept
  with the game. API: `/build/recolour/*`, derive op `recolour`, seven `recolour.*` codes.

### Removed

- **One-off migrations of old files whose work is done (2026-11-18).** The one project and the
  home are in today's shape, so these no longer run: moving a project's loose `prompts.json`,
  `waiting.json`, `looks.json`, `pipeline.json`, `renders/images.json` and `renders/recipe.json`
  into `.asset-workbench/` (`projectdir.adopt_legacy`, `readable`; loose files are not read);
  taking the page's old `waiting.json` into the render line; carrying a plaintext `llm_api_key`
  from `settings.json` into the keyring; and the once-only split of the home's shared catalog
  into games (`GET /games/merge.json`, `POST /games/merge`, the *projects are games now* dialog,
  its codes `game.merge_into_merged` and `game.merge_none_left` retired, kept registered; the
  home's `games.json` marker is no longer read). Edit's kept work files of the first
  format (v1) are set aside, named like work on a changed frame, instead of read as a stack.
- **The board's *start from a sentence…*.** The chat does what it did (notes and a palette
  from a line, reading what is selected, ticking before anything lands with ask first), so
  the dialog, *pick on the board…*, *from a sentence…* under + new board and
  `POST /board/from-sentence` are gone, with the codes `board.sentence.*` and
  `board.writer.*`. An empty board offers *talk to the board…* as its filled button while
  the chat is on.

### Changed

- **The board's way on to generate carries the board (board fixes canvas 2026-11-14, H4-B).**
  The dashed button above the map is *make from the selection… →* with things selected and
  *make from the board… →* with none, its line saying what the make would read; it opens the
  same *make…* a thing's menu does. Once the board has written prompts it says *N prompts wait
  in generate →* and goes to them. It no longer counts generate's own prompts, and an empty
  board has no button. A make kept on several things is counted once.
- **A board is exported from its head (board fixes canvas 2026-11-14, H3b).** *export…* by
  *saved* opens a dialog that says what leaves (the board's name, its things, groups, relations
  and pictures) and asks the format: a board file, a board zip or markdown, each with what its
  file holds and its extension, and the file's name before it is written. A tab's right-click
  menu has one *export…* row opening the same dialog, in place of three.
- **A character's card on the board shows what the character has (board fixes canvas
  2026-11-14, H2b).** The reel holds only made animations; what is still owed is one mark on
  the card's bar, by *make…* (*owed: run*). With nothing made the card is its head. The card is
  as tall as its content, so the reel and the sounds show without dragging it taller, and the
  handle changes its width only (the reel wraps to it).
- **The board's character dialog is a grid of tiles (board fixes canvas 2026-11-14, H1b).** The
  dock's *character…* opens a dialog as big as what it holds, with a search by name or role;
  each character is a tile with its portrait, role, how much is made and the made animations
  (they play while the tile is hovered or focused). One already on the board is marked and
  cannot be put on twice. A click picks, a double-click or Enter puts it on.
- **Dependencies brought up to date (2026-11-14).** Every lockfile upgraded: pydantic 2.14,
  pydantic-ai-slim 2.68 (the pin, in the app and workbench-agent), openai 3.51, Pillow 13,
  sqlmodel 0.0.50, alembic 1.20.1, pytest 9.2, pytest-playwright 0.10. FastAPI's cap rises
  from `<0.140` to `<0.163` (0.162.7; Starlette 1.10, already in use, so the old "below
  Starlette 1.0" reason was stale) and workbench-audit's Starlette test cap to `<2.0`.
  workbench-mcp takes go-sdk 1.8 and newer `golang.org/x`. The page: Preact 11.2.0 (vendored
  under the same names; its attribute types now in `vendor/dom.d.ts`; event, style and ARIA
  types imported from `preact`, not `JSX`; the drawer is a `<section>` with `complementary`
  or `dialog`, as `<aside>` may not be a dialog), esbuild 0.28.2, TypeScript 7.0.2 (the
  tsconfig drops `baseUrl` for `./` paths). The Playwright test image is 1.65.2 and ruff
  0.17.5. The page type check now fails on an error in the tsconfig itself: TS 6 and 7
  stopped at the config without checking a file, which the check read as clean. The Docker
  test runner keeps each checkout's venvs in a volume of its own
  (`smidja-tests-venvs-<hash>`), so worktrees on other lockfiles no longer re-sync a venv
  under a running suite.

- **The board's chat stands above the dock, as tall as the board.** The dock stays at the
  foot of the canvas; the chat's sheet reaches from it up to the board's head, so a long
  conversation can be read. Its top edge is dragged to make it shorter (kept; a double-click
  gives the full height back). The dock's adds stay in one row at 1456 px.
  It opens upwards from its own foot (a short rise and fade) instead of sliding its whole
  height up over the dock, and goes the same way; pinned, the band fades in at its height
  instead of growing, which laid the board out again on every frame.

- **One animate block on the sheet and the scene** (canvas MLVWGWDS26dGAm4NevsYAT, U + V1).
  Under the sheet animation's player and the scene's, as under the lightbox's, a view row
  (`ViewBar`): play, speed ½× 1× 2×, zoom, onion skin, pixel grid and what is behind,
  remembered per place. The scene gains the sheet's *what plays* timeline (a held position
  marked with a warn foot), its loop seam card and its preview file knobs (colours, dither,
  quality, lossless, lanczos). The sheet gains the scene's hold of the position in view:
  *position 3 plays*, ×2, `h` and shift+h, written into the holds knob (`3=166`). The scene's
  inspector and timeline count positions from 1, like the rest of the page.
- **A board group gives back the room it lent.** A thing the board's model puts beside a member
  joins that group, whose frame grows; when another group then takes it, the first frame now
  fits round what it still holds instead of staying over the other. `near` says it joins.
- **The quick start names Node.js.** A checkout builds the page's TypeScript on first start
  through `npx`, so the site, the root README and asset-workbench's README now list it beside uv;
  the Windows setup exe is described as built from `installer/`, since no release is published.
- **The site's docs caught up with the app.** The guide opens with *before you start* (ComfyUI,
  the LLM, pipelines); pick and edit are tabs of their own on the front page; the docs fix the
  chat button's place, which places can be turned off, *assets* for the old library, the scene
  page's name, the MCP agent's reach, and flag what has not yet run on a real ComfyUI.
- **prompt-forge's `--help` examples give `--model`**, which they need.
- **A sheet's atlas and an animation's record name their source folder relatively.**
  sprite-packer and animation-builder write `source.dir` as a path from the file's own folder
  (`../input`), not the machine's absolute path, so a committed or shared result names no
  drive or home folder; on another drive it stays absolute. A library copy names the folder in
  full, since it lies elsewhere, and the workbench reads a relative one from beside its atlas.

- **The guide is recorded again on today's page, with the board in it.** Six runs follow Sii
  where there were four: *start on the board* (a line to the chat, notes and a palette, prompts
  from the group) and *more of the board* (her kept render on it, colours read from a picture,
  ask first, find) are new; the character, the walk, the sheet and the catalog are taken again.
  The recorder gained `rightclick` and `drag`. The landing page's video is a montage of the six runs,
  and its board tab no longer says the chat searches the web.
- **Agent tool `list_characters`**: the board's chat and an MCP agent list the open game's
  catalog characters, each with its role, the start of its description and the pictures it
  is drawn from: portrait, references and the sheets its animations are packed in, by
  `library_id`. `add_picture` takes that id, so *put Fox's references on the board* works
  without the person naming one. A reference that is a frame set is listed but cannot be
  added yet.
- **Agent tool `list_pictures`**: the board's chat and an MCP agent list the open game's
  renders (the newest first) and what else the library keeps, each with its `render_id`, its
  `library_id` once kept, name, kind, tags and the start of its prompt, narrowed by `kept` and
  `kind`. Until now `add_picture` took those ids but no tool named them, so *put her kept
  render on the board* ended with the model saying no render id was exposed.
- **A finished render is not lost to one refused request.** comfy-batch asks for a done
  prompt's history with the same 15 s of patience as the wait before it, and when Windows has
  no socket left (WinError 10055) the error says the machine ran out of sockets.
  `scripts/affected-tests.py --run` no longer falls back to the host when Docker is down (the
  host run is what used the sockets up): it runs nothing and says to start Docker or pass
  `--host`.
- **The site shows the app's places** (site canvas 2026-11-12, B): *what is in it* replaces the
  make and build lists with a tab per place (board, recipes, generate, compose, sheet, assets,
  catalog), each a screenshot of today's page in a window, three lines on what it does and a
  link to its docs page. The board's chat, recipes, the other engines' files, the MCP server
  and Czech are named there for the first time.
- **The Aseprite JSON export names each frame by its place** (`"0"`, `"1"`, …), as Phaser's
  `createFromAseprite` expects; a frame played twice no longer repeats a name. Exported
  `.aseprite.json` files show as updates once.
- **The log's usage tab: periods as tiles (usage tab canvas 2026-11-10, B).** *today*, *7
  days* and *30 days* are tiles that pick the period, so the split bar lost its period switch;
  *split by* is gone, the bar above the table follows the table's grouping and each row keys its
  colour. The columns keep 520 and 640 px on a wide window instead of the left one growing to
  the whole width. An empty provider or use says it was kept before they were, and the unpriced
  line no longer calls every unpriced call a local model.
- **The board dock's chat button sits after the adds, with its label** (*talk to the
  board…*), instead of an icon after the zoom; the zoom follows it after the rule.
- **Recipes: the runs are tabs (recipes canvas 2026-11-10, 4A3).** Each run that goes or
  waits for you is a tab over the place, as generate's are: the step it is on, a ring and
  *2/5*, or *waits for you* in amber, those first. *All runs*, the first tab, lists every run
  with *open* and *stop the run*; *+ new run* opens a recipe or the planner's line. The head
  lost its run select and no longer says the run's state a second and third time.
- **The recipes place, the board's chat and the log, from the review of 2026-11-10.** A
  board chat closed while its model works still shows the reply when opened again; the chat is
  read each time it opens, its line takes the focus, an unsent line and the web chip survive a
  pin, *clear…* asks first, and ask first, the model, apply and discard wait while one of them
  is on its way. The recipes' run, *run the plan*, *then…*, *stop* and *go on* wait while asked,
  so a double press starts one run; the runs are read through one `useRecipeRuns`
  (`shared/recipe_runs.ts`) that also finds a run an agent started, and pauses while the tab is
  hidden or recipes is off. A plan that answers after another recipe was chosen no longer
  becomes its draft; the planner sends what the chosen recipe holds; a cleared number field
  runs the step's own value; the save dialog's Enter keeps its guard; a list that cannot be
  read says so with *read them again*; field labels and what a step gives are in the page's
  words. The chat, the planner and the log's sessions draw a model's calls and lines with one
  shared part (`shared/agent_log.tsx`, `.agent-*`), and every line to a model sends on Enter
  (`TextArea sendsOnEnter`). The log pages back once per scroll, says *nothing logged matches*
  as a `NoMatch` with *clear the filters*, and counts *N errors* in the page's plural.

- **The recipes place opens on a start page.** With no run going it asks *what should the
  board become?*: the planner's box with *made on* and *plan it*, lines to start from, and the
  recipes as rows to open (their steps, what they run on, how often they ran). A run that is
  going or waits for you opens the place on it; *start over* in the recipe list comes back.
  Opened, the steps say what they give, *read the board* shows what it will read, and *made so
  far* says *nothing run yet*. The planner's *send* is tonal now (one filled button a view).
  The game's sources list and the recipes share one `ListRow`.
- **The server says no with a code, never with a bare builtin.** What the app raised as a
  `KeyError` or `ValueError` (a tab, a frame set, a saved prompt, a job, a reference picture,
  a keyring that would not take the key, ...) is a `Missing` or `Invalid` with its own code
  (19 new, in Czech too). What a lib or tool raises is caught where the server calls it:
  workbench-export's folder, pattern and conflicts complaints now arrive as `export.*` codes,
  and compose's picture upload keeps the `compose.picture_*` codes it used to lose. A
  `KeyError`, `ValueError`, `TypeError` or `IndexError` that still reaches a handler is a bug:
  500 `internal`, logged at ERROR with its traceback (so it is in the trail); refusals are
  logged at INFO. The old "no such item" 404 is gone. `tests/core/test_no_bare_builtin_raises.py`
  keeps new bare raises out of `src/asset_workbench/` ([errors](docs/spec/errors.md#the-boundary)).

- **A board chat turn ends when its page goes.** Closing or reloading the page mid-turn
  cancels the turn and the model's request (`web/leaving.py`, `until_left`); what it did is
  kept, marked stopped, and the trail records a 499.
- **Every project's Python is type-checked** by basedpyright (pinned, through uvx), each at
  its `[tool.basedpyright]` level, by a `tests/test_types.py` in every project
  (CONTRIBUTING.md#types-basedpyright, `task types DIR=...`). Strict: export-model,
  export-json, export-unity, export-aseprite, workbench-flags, workbench-websearch; the rest at
  standard, clean, but asset-workbench (482) and sprite-workbench (72), whose baselines only
  shrink. Every package ships `py.typed`. What the check found is fixed: the Tiled and Godot
  adapters take export-model's TypedDicts, not `dict`; an Aseprite frame without its own
  file is named by its frame name (it raised); comfy-batch says a queued run needs a client,
  frame-extractor a frame with nothing decoded, palette-extractor and animation-builder a
  quantized picture with no palette (each raised an AttributeError or TypeError);
  frame-picker resizes with `Image.Resampling.BILINEAR`.
- **A line of long jobs is one thing for any kind of work** (recipes canvas, row L3). The render
  line's machinery (one job at a time, kept on disk, interrupted after a restart, pause, resume,
  stop) is `jobs/line.py`'s `Line`; the render line is a `Line` that keeps what is its own (the
  images left to make, ComfyUI gone holds the line). A job can now **park** for the person and
  `go_on` with what they gave. A studio's lines are listed in `jobs/lines.py` (`comfy` first).
  New code `line.not_parked`.
- **Recipes have an engine on the server** (recipes canvas, rows R and L; nothing on the page
  yet). `recipes/` (base) holds the step registry (an area registers its steps: what each gives
  and takes), the plan check (every problem named, codes `recipe.*`) and the recipes line, kept in
  `recipe_runs.json`, one run at a time per game. A run walks its steps, each taking an earlier
  answer with `{"from": "s3"}`; a step that needs the person parks the run, `"stop": true` parks
  after a step, and a **loop** step goes round until it matches, a count, or the person says enough.
  A resumed run never makes a step's answer twice.
- **Recipes: named plans, built in or saved, and runs of them** (recipes canvas, rows R, L
  and V; the place comes next). *asset from a board* reads a board or a group, describes its
  pictures, writes prompts into a generate tab named after the run, renders them and parks for
  you to keep what fits; *refine a picture* is the refine loop. `GET /recipes` lists them with
  every step a plan may name (and its form's schema); `POST /recipes` keeps a plan by name;
  `POST /recipes/{id}/run` runs one on a board or group with knobs changed; `/recipe-runs` is
  the line, with *go on* and *stop*. Each run is a line in the activity rail (`recipe` events).
  New codes `recipe.*`.
- **The recipes place** (recipes canvas, V2), experimental and off until turned on in settings ›
  features: a recipe's steps across the top as the shared stepper, the chosen step's form below
  (its inputs drawn from the step's own schema, an earlier step's answer a chip, *stop for me
  after it*), what the run made so far beside it, and a band with *go on* while the run waits
  for you. The head picks the recipe, one of its runs, and what the next run is made on.
- **The planner** (recipes canvas, R4): a band at the foot of the recipes place where a line
  (*a walking sprite sheet of Ember*) becomes a plan: the model is offered the steps as tools in
  plan mode (`POST /recipes/plan`; a call is written down as a step, nothing runs), its calls
  show as rows, the plan it wrote shows above as a draft to run, change by hand or *save as a
  recipe…* by name. Model use `recipes.plan`; prompts `recipes.plan.*`.
- **A run carries on to a sheet** (recipes canvas, B2): the steps `extract`, `pick`, `remove_bg`,
  `pack`, `animate` and `assign` take a kept clip to a frame set, its frames that stand out, the
  background removed, a packed sheet, an animation and a catalog slot, each through what the
  build pages save with. Built in: *walk sheet from a board* and *clip to sheet*.
- **Agent tools `list_recipes` and `run_recipe`**: the board's chat and an MCP agent name the
  game's recipes and start a run of one on a board or a group, which the person follows in
  recipes. A turn with *ask first* on refuses to run one (`recipe.ask_first`).
- **Assets says when a run waits for you** (recipes canvas, C2): a band at its head names the
  run, says to keep what fits, and goes on from there.
- **Then…** (recipes canvas, D1): after a run has kept a clip, the recipes place offers the
  recipes made on a clip, run on it with one pick.
- **A refine loop is a recipe** (recipes canvas, L1). Its rounds are the recipe engine's loop step
  (render · describe · improve until the writer has nothing new) on the game's recipes line, not a
  thread of its own; refine's page, routes and `refine.json` are as they were. Two loops of one game
  now take turns rather than run side by side (their renders took turns already).
- **Every lib but sprite-workbench and export-godot is type-checked strict.** What they
  answer is typed: `JsonFile` is generic over an object or a list; prompts, providers, models,
  a game folder's plan, a chat's call rows and lines, a described tool, and sync's
  operations (`SetOp`, `PutOp`, `DropOp`, `OrderOp`) are TypedDicts; `@audited` keeps the
  marked call's signature. Found on the way: the describe presets no longer fail on a
  malformed entry when one is saved or removed, and the board chat's dead
  `RetryPromptPart` branches are gone (PydanticAI 2.66 answers a retried call as a
  `ToolReturnPart`). The app's baseline is down to 435.
- **A board's shapes are typed.** `board_shapes.py` holds one TypedDict per kind of item
  (picture, note, swatch, ink, group), told apart by `kind`, plus `Edge`, `Stroke` and
  `BoardDoc`; `board.clean` makes them, and the board tools, their placing, the board
  exports and routes take them instead of `dict`.
- **Thumbnails are kept on disk, so a big library opens fast after a restart.** They were
  made again from every full picture each run, and the memory held 512, fewer than a big
  library's grid. Each is now written once into the `.asset-workbench/thumbs/` of the game that
  holds the picture (the home's otherwise) and the memory holds 2048. The browser keeps them
  and asks again with an ETag (`no-cache`, a bodiless 304), so a picture rendered again at the
  same URL shows at once rather than after an hour. The disk place has a *Thumbnails* rule to
  clear them.
- **The LLM providers are a list in `providers.json`.** The settings picker's providers (id,
  label, base URL, default model, whether a key is wanted, the default one) are data beside
  `providers.py`, read through workbench-llm 1.1.0's new `ProviderRegistry.read` /
  `from_data`, which say where a list is wrong.
- **The web search is its own lib, `libs/workbench-websearch`.** A `WebSearch` interface
  (`search(query, count)` answering `SearchResult`s or raising `SearchFailed`) with Tavily as
  the one provider; the board chat's `web_search` asks through it and keeps only the audit
  entry and the refusal (`web.search_failed`) in the app.
- **`lib/nav.js` is `lib/nav.ts`.** The page compiles with `--supported:import-attributes=true`,
  so a `.ts` module keeps a JSON import's `with { type: "json" }`.

- **The game export offers the engines the server writes sheets for** (canvas 5xShYXhp, D4B).
  `GET /levels/engines.json?writes=sheet` lists them (Godot, Unity) and the dialog adds plain, so
  an adapter that learns to write sheets shows without a page change. The pack dialog keeps its
  own list (it draws before any answer); a test holds it to sprite-packer's.
- **A board item's kind is one record on the server too** (canvas 5xShYXhp, D3A). `@kind` in
  `board.py` gives what a kind keeps, its name (as the page says it), its line for a model, its
  markdown block and whether it carries a picture file; the board chat's text, the markdown
  export and the zip read it. The chat now names a thing as the board does: a swatch is
  "2 colours" (it was "swatch" to the model and "colours" in markdown).
- **What a render can be is one list** (canvas 5xShYXhp, D2B). `media.py` holds a record per
  media (image, video, audio, text): its library word, how its thumbnail is made, whether it
  plays, what a sentence calls it, its target model. The pipeline kinds, the library's kinds,
  the thumbnails and the "not a picture" refusals read it, and the page reads the same records
  from `lib/media.json` (`lib/media.ts`), written from it; a test fails while it is stale.
- **One way to keep a file in the library** (canvas 5xShYXhp, D6A). A kept render, a packed
  sheet or animation and a level's picture are written whole, linked and appended by
  `services/library_keeper.py`; the six places that record lineage call `lineage.link`, which
  answers None when the history cannot be written. A level's picture now shows in the history
  as a library still, like the others.
- **The board's chat waits on the model without holding a pool thread.** Its route is async
  and awaits the turn on the server's loop (`workbench_agent.arun_turn`, workbench-agent
  2.1.0); each tool call, the chat's file and the settings are read and written in worker
  threads. The turn no longer starts a loop of its own in a private thread pool. `run_turn`
  stays for sync code with no loop running, and refuses on one.
- **Ruff checks `ASYNC`**: no blocking call (sleep, open, subprocess, urllib) inside an
  `async def`, where it would stall the loop and every stream on it.
- **The board's chat rises from the foot of the canvas, not the side.** It sat where the
  activity rail slides in. Now it is a sheet at the left of the canvas' foot (420 × 720), the
  dock rises above it while it shows, and a click on the board keeps it open (that is how the
  model is pointed at things). Pinned, it is a band under the canvas with the log at the left
  and the line at the right; the list keeps its height.
- **The dock's *fit* is an icon**, like its zoom buttons.
- **A double-click on a group's frame selects the group**, away from the things it holds; a
  double-click on the empty plane still adds a note.
- **The board's chat is toggled from the board's head and can be pinned.** *talk to the
  board…* left the dock: an icon button beside *saved* (alt+2, or the palette) opens the chat,
  which slides in from the right; the pin in its head docks it as a column beside the canvas,
  remembered for every game, and × unpins it. An unpinned chat hides while a page's sheet is
  open and comes back. The dock keeps the adds and the zoom; the empty board keeps its filled
  button.
- **Every drawer slides.** A drawer slides in from the right (a sheet from below) and away when
  it closes, scrim or not; the catalog's drawers follow the next tile in place.
- **The chat's model chip offers only providers that work.** The connection test in settings ›
  LLM is remembered per provider (`llm_tested` in settings.json): the provider cards say works,
  test failed or not tested, the head shows the last test until a fresh one, and
  `GET /llm/models` lists only providers whose test passed at the URL they are asked at.
  Removing a key forgets its test; with none tested the chip says so.
- **The log dock has tabs: trail, sessions and usage.** The trail is the log as it was.
  *Sessions* lists what each board chat and each agent through MCP did; a row unfolds to its
  turns, a turn's time finds its lines in the trail, and each turn's calls and transcript open in
  a dialog. *Usage* shows the tokens every model used today, over 7 and 30 days, per day on the
  activity calendar, split by provider or use, and in a table by model, use, game or provider,
  with a cost estimate where the model has a price. Today's token count on the bar opens it.
- **Every call to a model is a line in the trail with what asked it.** Writing and improving
  prompts, sorting tags, likeness and looks, story steps and the build's likeness now reach the
  model the way the board's chat does (PydanticAI, ADR 0001), so each request is filed with its
  provider, its use (`prompts.write`, `tags.sort`, ...), its tokens and a cost estimate, and
  `/audit/usage.json?by=use` counts them.
- **A note on the board never scrolls.** A sticky longer than its frame showed a scrollbar
  all the time; now its text fades out at the foot with how many words are left, and the
  wheel over a note zooms the board. Long or formatted text is a page's. The agent tools
  (`add_note`, `edit_note`) and the chat's model are told the same: a note is a short
  comment, a page a document.
- **The board's chat works on a model that cannot call tools.** Where the backend refuses
  tools, the model is told them as text and writes the calls it wants as JSON, which are
  made for it like any call (checked, one undo each, proposed under ask first); the turn
  says its calls were written. Before, such a model ended the chat with "choose a model
  that can". `libs/workbench-agent` 1.1.0 holds it (`Written`, `Fallback`).
- **The agent tools and a chat's turn are a library** (`libs/workbench-agent`, 1.0.0,
  `jsonschema` only): the registry that checks a call against its tool's schema, a model's
  turn with the tools (its limit, a stop, a row per call) and the chat kept of it, knowing
  nothing of boards. A tool names the part of the workbench it acts on and a caller is
  offered only the tools whose parts it carries (`agent.no_part` otherwise), so a tool of
  another place reaches agents and chats the same way. Each tool's description now says what
  a call to it is called on the page (`says`) and whether it only reads (MCP's
  `readOnlyHint`, which workbench-mcp passes on); the board chat's rows are worded from
  that, so a new tool needs no page code.
- **The page is moving to TypeScript** (asset-workbench): a module may be `.ts` or `.tsx`,
  strictly type-checked with its props checked where it is used. esbuild compiles each one
  alone (no bundle) into `ui/compiled/`; the server compiles on start when a source changed,
  `task workbench:page:watch` on every save, and the installer before it packs, so an install
  still needs no node. The switches, tick boxes, tabs, setting rows, the check grid and
  settings › programs are the first converted; the rest stay `.js` until touched.
- **What the server sends a model is kept as files** (asset-workbench, *model prompts*): the
  board writer, chat edit, the story writer, the clip-from-a-picture writer, the song modes, the
  palette's words, the refine loop's improve step, the likeness check, looks, the tag
  suggestions, describe's built-in questions (still editable as presets) and prompt-forge's
  method, axes and model rules are `.md` files under
  `src/asset_workbench/model_prompts/`, each with its variables declared and checked when the
  server starts. Nothing a model reads has changed (a golden test pins every message byte for
  byte). New library `libs/workbench-prompts` (1.0.0, standard library only): the registry, the
  template checks, variants and override layers (not wired to settings yet). prompt-forge's
  `system_prompt`, `build_messages` and `generate_variations` take `parts=`, a caller's own words
  for its embedded pieces.

### Fixed

- **The board chat's *web* chip stays on.** It went off after every line sent; now it is on
  until it is turned off, and remembered.

- **A picture dialog of hundreds opens at once.** The picker (the board's *a picture*, and every
  other) drew all of a place's tiles on open; it now draws 96 and the next batch as you scroll.
- **Compare methods no longer shows *internal error* on frames that were never on a
  checkerboard.** The checker tile said `internal error: ValueError: …` (a logged 500); a
  border of one colour is now refused with `edit.not_a_checkerboard` (400), and the tile
  says so in the page's language.
- **What is made from a library picture keeps it in its history.** Change view, make moves, edit
  with a pipeline, a generate source or a character's references from a picture of the assets
  load a copy in the project's `references/`, and the render made from it had no parent: the
  copy was not a render, so the link was dropped. The copy now remembers its entry
  (`.asset-workbench/references.json`), and the render is linked to the render the entry was kept
  from while the project holds it, else to the library entry, with the role it played.
- **Importing a pipeline twice no longer makes a `-2` copy.** An import (or a copy between this
  game and everywhere) of a graph the scope already holds, under any file name and in any key
  order, is refused with `pipeline.exists` naming the file that has it (409). Only the scope
  imported into is compared. A UI-format export answered a 500; it is refused with
  `pipeline.not_api_format` (400), naming ComfyUI's Save (API Format).
- **A thing added from the board's dock no longer lands on top of what is there.** A note, a
  page, a picture or colours from the dock (and from N, the palette or a paste) went to the
  middle of the view, covering what was there and joining the group there. It now goes in
  the nearest free space, outside any group, and the view moves to show it; a double-click, a
  drop and the board menu's *… here* still put it under the pointer.
- **The optional parameters no longer say *ComfyUI offline* while it runs.** comfy-batch asked
  ComfyUI to close each connection (urllib's `Connection: close`); where an antivirus filters
  HTTP on loopback (Avast, AVG), the end of ComfyUI's 2 MB node info was then lost three times
  in four, after a wait of some 20 seconds. So the fold opened late with sampler and scheduler
  as free text, and the pipelines' check of missing nodes said nothing. The client now closes
  the connection itself, as a browser does.
- **A JSON file saved with a BOM, or not as UTF-8, is no longer lost.** workbench-core and
  workbench-sync read UTF-8 with or without a BOM; before, such a `settings.json` was set aside
  and every setting went back to its default, and a board saved so was emptied. Text in another
  encoding is set aside like broken JSON instead of answering 500 on every read.
- **A board's rev never goes back.** After a file was set aside or edited by hand to a lower
  rev, open pages ignored the next changes until they reconnected.
- **The model list no longer answers 500 when two providers list at once** (a dict read while
  another thread wrote it), and a truncated or non-HTTP answer from a provider or from Tavily is
  a failed listing or search, so the board chat's web tool tells the model instead of ending the
  turn.
- **Refusals instead of 500s:** a file that is not a video (`frameset.video_unreadable`) and
  contact sheet settings out of range (`export.sheet_settings`).
- **Levels:** changes to several layers in quick succession are all saved, not only the last;
  level saves land in the order they were made; Enter in *new level* makes one level.
- **Pick, sheet, animate and compose show the answer for the knobs as they are now**; a slow
  answer to an earlier turn no longer overwrites it.
- **Prompts:** an autosave that failed is sent again on the next change or when leaving.
- **Czech:** the catalog's toasts and buttons, edit's frame and layer words, animate's run row,
  change view's sides, catalog directions, roles, layer types and a slot's status.
- **Edit's *work not kept* says the error in the page's language**; compare and the background
  method tiles no longer leak pictures when closed early.
- **Work lands in its own game, also after switching games.** A build save (pick, edit, pack,
  animate, a recipe's pack) writes its log, library and catalog slots to the game whose set it
  ran on; a game closed meanwhile is refused, not a server error. A refine loop's describe step
  reads its own game's library, and the assets place and its keeps write to the game the request
  began on. An animate save's catalog slot names the library sheet only when that copy was
  packed from this set.
- **Disk and the frame sets read what uses a set from each game's own catalog**, so a
  prune with no game open never offers a set a game links to.
- **Keeping a picture whose copy is still in the library folder** from a forgotten entry keeps
  it again instead of refusing for good; another picture under that name is left alone.
- **A new act, quest, step, dialog line, area, asset type or animation type goes after the
  last one**, even after others were removed.
- **Cancelling an update download and downloading again** no longer runs two downloads into one
  file.
- **Audit trail:** a stream its reader lets go is recorded as abandoned, and one stopped as asked
  as stopped, not as an error.
- **A frame set called `x.removing` is refused**, since removing `x` deleted it; the main make
  tab never drops off the closed list, so it can always be reopened.
- **Sheets and exports:**
  - an animation of the whole sheet no longer plays the mirrored copies a flip added;
  - a flip can no longer take the name of an animation kept in parts;
  - a sheet packed again, or given a flip, replaces its own copy in the library (picture,
    atlas, engine files). Before, the copy kept the old picture and its exports pointed past its
    frames, so Godot could not load the `.tres` and Aseprite and Tiled exports failed. A library
    file of the same name from another project is never written over;
  - the game export finds the open set's animation on a sheet where other sets were packed
    before it;
  - a level sprite whose animation runs until the game says plays its loop, on the level page
    and in the exported Godot and Tiled levels, not the sheet's first animation;
  - a game-folder export that fails halfway still records the files it wrote.
- **Tools:**
  - animation-builder: `--loop N` counts plays in every format (0 forever); a GIF no longer
    plays once more than asked. The manifest beside `-o` never replaces the input sheet's atlas,
    and replaces another `.json` only with `--force`. The GIF palette is built from drawn pixels
    only, sampled across the whole animation;
  - contact-sheet: captions come from a comfy-batch `manifest.json` too (`saved_as`,
    `filename`); a word wider than the tile is cut short with "…";
  - frame-extractor: frames after a `--start` seek keep their frame number in the video;
    `--max-frames` below 1 is refused;
  - frame-picker: a pick's `index` is its place in the folder before `--every`; `--recursive`
    lost its `-r`, which sprite-packer uses for `--rows`;
  - background-remover: two images of one name (`idle.png`, `idle.jpg`) are refused instead of
    the second cutout overwriting the first;
  - prompt-forge: `@path` files are read as UTF-8 with or without a BOM, another encoding is an
    `error:`; a block right after another no longer takes its label from the previous block.
- **`affected-tests.py` keeps ruff.toml's excludes** for a changed file it names
  (`--force-exclude`), so `site/build-docs.py` is no longer checked.
- **workbench-mcp keeps its tool list in step with the workbench's.** It asks for the list
  every 5 seconds for as long as it runs, also when the workbench answered at start: a tool
  added there is offered, one no longer listed is removed. Before, the list was only added to,
  so the built-in copy's `web_search`, which only the board's chat is offered, stayed offered to
  an agent and was refused when called. A tool only the chat is offered is marked `chat_only` in
  workbench-api's `tools.yaml` (`chatOnly` in `agent_tools.json` and the `AgentTool` schema), and
  the built-in copy leaves it out. A refusal's text names every problem in its `errors` (each
  bad argument of `agent.bad_args`), not only the first. A binary built off Windows is ignored.
- **Docs that had fallen behind.** workbench-mcp's README and spec list `list_recipes` and
  `run_recipe`; the agent tools are 17 with `web_search`; the next steps drop what is built (the
  coded refusals, the recipes' *then…*, C2 band and runs on a clip) and say phase 9 waits on
  recording the planner's turns; the site's tools are nine with palette-extractor, which has its
  docs page; the root README's tree names workbench-mcp and the export adapters.
- **Words, questions and focus the review of 2026-11-10 found off.** Emptying a selection is
  *deselect* everywhere (the selection bar, pick, edit's filmstrip and selection tab, the looks,
  the prompts table); edit's layer and mark menus and the viewer's key say *remove*, not
  *delete*; a label that goes elsewhere ends in `→` in its words instead of an arrow icon; the
  prune sheet, a mark's tip, the catalog's banners, a character's directions and the sources
  dialog's title are translated; the empty board asks *what is the game about?* in lower case.
  A question's yes is red only when it destroys (`ConfirmDialog`'s `danger`): resetting keys,
  knobs or prompts keeps the filled yes. A dialog line is removed through *remove line 3?* like a
  quest's step. A drawer that took the focus gives it back as it closes, as a dialog does. The
  features' and model prompts' read errors are red notes; generate's *in this project* line is
  an inline empty state.

- **Styles the review of 2026-11-10 found off.** The model prompts' list rows, the moves' rows
  and the seam pill had corners from tokens no theme declared (square); they take 4px, 6px and
  999px. The build steps' lightbox sits on the viewer's rung (30), over the rail and its scrim.
  A kept frame's mark is `--accent-ok` (`--ok-mark` is gone), plum dusk has its own six identity
  colours, light its own rail wash, every chevron turns at .12s (the level list's too, now a
  turn rather than a swap), a card's upper-case label is 11px, and dead rules (build.css's
  second toast block, `.bd-make-pictures`, the recipes start page's list gap) are gone. The
  shared wait band is `.wait-band`; a question dialog's 400px is listed among the sizes.

- **Review 2026-11-10, backend.** *Improve again* on one refine loop no longer takes the studio
  from another loop between its rounds. While the board's chat answers a turn, *clear*, *ask
  first*, the model, *apply* and *discard* are refused (`board.chat.busy`) instead of being
  undone when the turn ends; an apply the board refuses partway keeps what it sent (`applied`)
  and leaves the rest waiting. A running refine loop's refusals are 409s (`Conflict`).
  `/audit/stream` goes on from a reconnecting browser's `Last-Event-ID`. A board picture's and a
  board zip's base64 `data` is refused past its size cap before it is decoded. A failed web
  search's audit entry names its provider, model and use.

- **A run that waits for you says why in your language.** A parked run carries a `code`
  (`recipe.wait.keep`, `recipe.wait.look`, `recipe.wait.round`) beside its English `why`, and
  the recipes place and the assets band word it from the code, a loop's *round 2 is done* too,
  instead of matching the English.

- **A recipe is checked against what it is made on.** A run of a recipe made on a prompt
  (*refine a picture*) is refused (`recipe.takes_prompt`; the prompts step runs it), as is a
  clip recipe with no kept render (`recipe.needs_render`), over HTTP and from the agent tool
  alike; `run_recipe` takes a `render` for a clip recipe and answers `run_id`. The refine
  loop's `refine.*` steps are no longer listed, offered to the planner or accepted in a plan of
  one's own. A plan with `"loop": null` or a `step` that is not a name is refused with its
  problems instead of failing with a 500. Removing a recipe or a run answers `{removed: id}`.

- **A recipe's steps keep to their own work.** *Extract* and *remove the background* no
  longer change the frame set the person has open; a sheet recipe run twice on one clip makes
  `<name>-2` instead of failing; a step's render is named after the run, the step and the
  round, so another round renders anew and a resumed run finds the render it had made; *write
  prompts* closes the tab it opened when the writing fails or the run is stopped.

- **The recipes line can be resumed after a restart.** A restart that left runs on it opens
  the line paused, as the render line does, and nothing let it go on: every run and refine
  loop waited for good. `POST /recipe-runs/resume` and `/pause` do now (the place's control
  is still to be drawn). Stopping a run stops the render it waits on; a run that fails is a
  `failed` line in the activity; a line whose file cannot be written goes on in memory and
  logs it instead of its worker dying. `line.not_parked`, `line.running` and
  `line.not_running` answer 409, as a state refusal should.

- **The board's chat sits centred at the canvas' foot**, its button is in the dock (after the
  zoom; the head no longer holds it), the dock rises with the chat's state rather than with the
  sheet's mounting (so it no longer drops and rises as a page or a swatch sheet passes over), and
  the pinned band grows in instead of appearing at once.

- **The board chat's band and sheet sit where they should, and move smoothly.** Pinned, the
  band had kept the sheet's 720 × 420 box, rounded corners and rise (a rule for the sheet
  outweighed the band's); it is now as wide as the canvas and 260px tall, drawn in place. The
  dock rises and drops with the sheet on `translate`, in the sheet's own timing both ways,
  instead of animating `bottom` with another curve.

- **The audit trail never fails the call it records.** An entry with an unknown source or
  level, or a `scope` lambda naming a field the context has none of, is left out instead of
  raising; a batch the store cannot write is said once on stderr (workbench-audit, the app).
- **An event upgrader that fails on an odd row leaves the row as it was** instead of costing
  the whole log (workbench-events).
- **An edit to a `describe.preset.*` model prompt is used.** The presets were read once at
  start, before the edits were.
- **prompt-forge prints the prompts when it cannot save them**, so a paid answer is not lost.
- **comfy-batch keeps a manifest for what a failed batch saved**, with the error under
  `failed`, so the next run is refused without `--force`; ComfyUI gone during a fetch or an
  upload is `Unreachable` everywhere.
- **A file the workbench serves is shown, never run.** Renders, library entries and lineage
  files come with `nosniff` and a sandboxing policy, and a file that is no picture, clip or
  track (an `.html` a pipeline wrote) is a download, so it cannot run script as the app.
- **Another site cannot reach the server with a GET either.** A request the browser marks
  `Sec-Fetch-Site: cross-site` is refused whatever its method (a link may still open the page
  at `/`), so an `<img>` elsewhere cannot make the server look at a path (workbench-core).
- **An update backs each game's catalog up too.** `backups/<from>-before-<to>/games/<id>/`
  holds every listed game's `catalog.sqlite3` beside the home's databases.
- **One request, one game.** A request's catalog and its studio come from the project open
  when it began, so a switch in another tab cannot pair one game's catalog with another's files.
- **`assets.json` is written through the game folder.** Its ledger now knows it like the sheets.
- **Unity sprite names stay unique** when a counted name (`a_1`) is one a later frame holds.
- **No more 500s from a file read while it is saved (Windows)**: a page polling a file the
  server was rewriting (the render recipe, while renders ran) could be refused for a moment,
  and the save, refused while the file was open, could fail after its retries. Reads now open
  sharing delete and writes rename the POSIX way, so neither waits on the other.
- **A refine round says when it waits for the render line**: its render waits behind a render
  already running, but the panel said *rendering…* unless the line happened to be read before
  the panel followed the step. A step the page follows now waits when its render waits.
- **A character's form keeps what is typed right after a save**: the form is made afresh when
  the catalog is read again after the save (when the saved time moved on a second), and a value
  typed in that moment went with the old form. The form is busy, its save held, until that read
  is in.
- **No false "ComfyUI offline" while ComfyUI is up**: ComfyUI builds its node info on its
  one event loop, seconds on a big install, and answers nothing else meanwhile. The generate
  step asked for it two or three times at once as it opened, and a health check sent then
  timed out, so the title bar or the render panel said offline. The node info is now asked
  once at a time and shared, and the check keeps its last answer while it is being sent.
- **Saving picks or an edit over an earlier save asks again**: the *replace?* question only
  came for a sheet or an animation; pick and edit, whose folder an earlier save filled, showed
  the refusal as an error instead. The page now asks on the refusal's code (`save.exists`,
  `save.not_empty`), which the server kept when it reworded the sentence, not on its words.
- Every dropdown and number field shrank to a 14px box (the render step's size, seed, seed strategy and scope looked empty): the show… menus' tick box had taken the controls' own class name; it is `.dd-tick` now.
- Kept tiles no longer wear a green outline; the green keep mark in the caption says it.
- The render step's picture slots offer "choose from assets" and "add to assets", no longer the gallery.
- **An address typed or followed keeps its query**: going to `#/assets?state=kept` from the
  catalog could land on `#/assets` with the state lost, when the page wrote its own place (a
  catalog tab read late) just before it took the new address in. The page now writes the address
  only over one it wrote or took in itself.
- **The source pictures panel lays out again**: its heading shared a class with the clip
  player's playhead, so on a picture-to-video tab it shrank to a 2 px orange line with its hint
  running down one word a line.
- **No stale refusal after a new set on edit**: removing the background (or resizing) on a big
  set could end with *the frames edit reads have changed since this page opened*, since the
  size survey went out for the old set before the new one's stage came back.
- **Animate writes a preview file again**: *write gif file* (or apng, webp) refused every
  animation with *loop must be a number*, since only the file's settings were sent. The timing
  still comes from the sheet.
- **The compose badge counts only sets that wait for a pick**: *N frame sets not picked yet*
  counted every set with no `picked` event among the latest 50, so sets made from another
  (resized, background removed, mirrored, copied, edited) never left it, and a set picked long
  ago came back. The server now says it per set (`waits_for_pick`, with `kind`, on
  `/state.json`'s and `/build/frames/sets`' sets; API 1.4.0): not made from another set, no picks
  saved, nothing cut out or packed.
- **Save kept finds renders kept one by one**: the kept marks lived only in the server's
  memory, so after a restart (or a project closed and opened again) *save kept* found nothing
  while the page still showed them kept, and only *keep shown* helped. They are kept in the
  project's `.asset-workbench/kept.json` now.
- **The gallery's pipelines fit the filter bar**: they were a chip each and ran off the bar once
  a project had used a few; now one *pipeline* chip opens a list to tick (*any pipeline* clears).
  `SelectBox` gains `multiple`. The *run* chip, and every chip-styled select, no longer sits in a
  raised square while nothing is chosen.
- **The catalog's reel plays a sheet assigned by hand**: a slot linked to a sheet and one of its
  animations, with no animation file of its own, showed under *sheets* but read *nothing linked*
  in the reel, the line-up and the player. They now cut the named animation from the sheet. An
  anim type the character requires but has nothing for says *required, not made yet*.

### Fixed

- **A sheet closes on a press the moment it appears**: the board's page drawer and swatch sheet
  listened for a press on the board only after their first paint, so a press in that frame was
  lost. They listen from the commit that shows them.

### Added

- **Usage by one day, and transcripts kept or not.** A day clicked on the log dock's usage
  calendar narrows the split and the table to it (`day` on `GET /audit/usage.json`). Settings ›
  log › *keep what agents said* (`keep_transcripts`, on by default) stops keeping a chat turn's
  transcript; its line, calls and tokens are kept either way.
- **The board chat searches the web** (ADR 0001, phase 8): a *web* chip by *send* lets the
  next line look things up through Tavily (`web_search`, an agent tool only a chat's turn is
  given; MCP agents are not listed it). The turn is proposed, as with ask first, its search is a
  row and the pages it found are links under it. The key is *web search key (Tavily)* in
  settings › LLM, kept in the keyring; the experimental feature `web-search` is off by default.
  Each search is counted in the log dock's usage and in its agent session. API: `web` on a chat
  turn, `web` on a chat message, `search_api_key` / `search_key_set` in settings,
  `key` on `POST /settings/clear-key`, `GET /agent/tools?for=chat`, codes
  `board.chat.no_search_key` and `web.search_failed`.
- **The board chat reads a picture's colours** (`read_palette`, an agent tool, so the MCP
  server has it too): up to 16, the most important first, each with its role (dominant,
  secondary, accent, detail) and share, read by palette-extractor; eyes or a gem are kept
  unless asked to fold them. *read the colours of …* in the chat.
- **Keep accents or fold them** beside the generate palette's *from an image*, and
  `extract-palette --accents keep|fold`.
- **An experimental place says so wherever it is met** (experimental tag canvas, 1A + 2C + 3A
  on 4A): the levels and the story carry a warn flask in their rail corner (the tooltip ends
  *· experimental*), a badge *experimental* after their page title that opens a menu saying
  what it means, the version it came in and *settings › features →*, and a mini badge on their
  ctrl+K row. One shared part, `ExperimentalMark`, draws all of them and settings › features'
  badge, now with the flask; the marks come from the features the server lists, so a place
  turned off takes them with it.
- **Places can be turned off** (settings › features, canvas F1): the section lists every place of
  the rail with the version it came in; the catalog, the levels and the story (the last two
  marked *experimental*) have a switch, the others a locked one, *always on*. A switch turned
  there (or `POST /features`) reloads the page, and a place that is off is gone from
  the rail, the router (its address is an unknown one), the palette (its commands, and the
  catalog's characters and assets from its search, whose hits now name their `feature`) and
  settings › keys and › behaviour. Every other place is locked on. `GET /features.json` answers each with its switch.
  The switches are `settings.json`'s `features`, only what differs from the default. New
  library `libs/workbench-flags` (1.0.0, standard library only): the registry, the state a
  settings file holds, and what is enabled.
- **The board lists everything on it** (board sidebar canvas, A): a strip at the board's left,
  edit's layers strip, with every thing in reading order, each group's things under it (a group
  folds), a thumbnail or the kind's icon, and what it is (a note's words, a picture's relations).
  A row and the board are one selection: click (shift or ctrl to add), the pointer over a row
  rings the thing, a double-click names a picture or a group and frames the rest, right-click is
  the thing's menu with *show on the board*, *send to back* and *take out of <group>*. Drag a row
  onto a group to put it in the group's frame. *find on the board* narrows the rows. The selected
  thing's relations are the strip's foot. alt+1 folds it, F2 names what is selected. The dock
  keeps to one line beside it. The layers strip moved to `shared/` and its look to `style.css`.
- **Compose's layers are one list with the base a row in it** (canvas 5B): edit's layers strip,
  now one shared `LayersStrip`. Drag any row, the base included; a layer above the base stands
  in front of it, below it behind. A layer has a name of its own (double-click or F2; the id
  stays its key) and a lock that keeps a drag on the preview and the arrows off it. The eye
  hides a layer (the base's only in the preview), alt+click shows one alone; the foot has the
  selected layer's opacity, *+ layer*, *+ shadow* and ⋯; right-click a row for rename,
  duplicate, replace the picture, bring to the front, send behind the base, show only this and
  remove. `compose.json` keeps the stack as the list's order (the behind layers first; an older
  file is read so) and takes `name` and `lock`.
- **A reference picture is optional**: on a pipeline whose encoder takes several pictures
  (Qwen-Image 2.1 edit), the render step asks for the *picture to edit* and keeps the others
  behind *+ add a reference picture*; added, one is named *reference · image N in the prompt* and
  can be taken out again. A render without it leaves that `LoadImage` and its wires out of the
  graph. `/generate/sources` gives each source a `role` (`edit`, `reference`) and `position`;
  comfy-batch's `find_source_images` reads them from the wires and `drop_nodes` takes a node out.
  A character's references fill only the picture to edit.
- **Add references… picks several at once**: a character's references are chosen in the
  shared picker laid out in three columns: where to look (its board's pictures and its
  references first, then renders, library, frame sets, every board and a file from disk), the
  pictures (click picks, shift-click a range, one it has is greyed), and what is picked, in
  order, where a star makes one the new portrait. `POST /catalog/characters/add-references`
  takes `pictures` (render, library, board or frame set links) and `portrait`; renders and
  board pictures are kept in the library first. `PickerBody` gains `custom`, `side`, `first` and
  `aside`, and a `board` source.
- **A character remembers the board it came from**: made on the board, it links the board and
  the group or things it was made of (`character_boards`, catalog revision 0017). Its form shows
  them under *from the board*, with *open on the board →* (the board opens with them selected)
  and *link a board…* for one made elsewhere. `CharacterBody.boards`,
  `CharacterFromImagesBody.board`, and each character's `boards` in `/catalog.json`.

### Changed


- **Generate's prompts step is the list** (prompts canvas 2026-10-31, P1B2): the writer is one
  line over it (idea with *from an image* inside, target model, how many, and a split write button
  that says *add 8*, *refill 2 culled* or *replace all 8*, its caret switching the way), the rules
  and axes folded under it with their values. The batch is a table: a select column, number,
  label, the text on one line, small takes, a state (new, yours, rendered, edited, kept, culled)
  and the row's actions on hover. Selected rows render, go to saved prompts, copy to a tab or are
  removed from a selection bar; a row is edited in place (Enter keeps, Esc leaves); ↑ ↓ x Enter r d
  are a new `prompts` key scope. The list saves as it is edited: `POST /prompts/edit` writes the
  tab's prompts.json, and *apply edits* and *save prompts* are gone. `SplitButton` joins the
  shared components.
- **+ my own is one dialog** (O1B2): one field reads braces as a matrix and a pasted list as one
  prompt an item, lists what it will add with a box to leave each out, takes a label, tags and
  *also add them to the game's saved prompts*, and has a hideable *ways to write several* card with
  examples to try. A matrix row's label is its words joined by ` · ` (`fire · fox`). The composer
  at the end of the list and the paste dialog are gone.
- **Keeping a render saves it** (assets, step 1): whether a render is to review, kept or
  dropped is held in the game's catalog (revision 0021), and keeping one writes it to the
  library at once; *save kept* and `kept.json` are gone (what a project's `kept.json` held is
  kept once). One paged listing, `GET /assets.json`, finds renders and library pictures alike,
  with `GET /assets/facets` and `POST /assets/{state,mark,remove}`; the search reads `state:`,
  `pipeline:`, `tab:`, `run:`, `seed:`, `busy:`, `date:`, `size:`, `w:`, `h:`, `bytes:`,
  `used:`, `from:`, `like:` and `character:`. API 2.0.0: `gallery/keep`, `keep-all` and
  `save` are removed.
- **Show… and settings › gallery** (assets, step 4): the assets and every picker have a
  *show…* menu (an eye) of what the tiles say: title, seed, kind, date, size, file size,
  pipeline, tab, keep and star. Each place remembers its choice; *reset to defaults* goes back
  to settings › gallery, a grid of those parts by place, with one for the viewer's sections.
  The viewer is one for every asset: a *file* section (size, file size, kind, saved), a *made
  from* tab, and an eye in its head that hides sections; an empty prompt is left out.
  `tile_parts` and `viewer_sections` in `/settings`, and a `check grid` row kind.
- **Review one at a time** (assets, step 3): *review N →* in the assets' head opens what
  waits for review one picture at a time, its prompt and facts beside it and the queue as a strip
  at the foot (kept, dropped, skipped, now, to do). `k` keeps, `x` drops, `s` stars, → skips,
  ← goes back, Esc returns (the `review` key scope, rebindable); *side by side* shows the next
  one too. A finished render's toast offers *review N →* for its run.
- **One assets place** (assets, step 2): the gallery step and the library place are one place
  in the rail, *assets*, with a count of what waits for review. It opens on what waits, grouped
  by run; *to review*, *kept*, *dropped* and *all* switch the state, and a dropped render is
  restored from its menu. The search is one box whose terms stand as chips, offering keys and
  then values with their counts; *filters* lays the terms out as chips and *saved* holds
  searches. Generate ends on *review N in assets →*; *build sprites →* there opens the new set.
  `#/library` and the gallery step's address open the assets. The *as rendered* sort, the slim
  filter row and the library's drawer are gone (the viewer's history tab stands in), and the
  `gallery` and `library` key scopes are one `assets` scope: keys rebound in either go back to
  their defaults.

- **Add to the catalog… makes any kind**: *make character…* in the gallery, its viewer, the
  selection bar, look groups, the library and the board (*character in the catalog…*) is now
  *add to the catalog…*, one dialog laid out as settings: the kinds on the left (character, each
  asset type, each background layer), the kind's form beside them. An asset or a background
  takes one picture as its source, its size and priority; a background an area, or a new one.
  Describe fills the look and suggests the kind. New routes `POST /catalog/assets/from-images`
  and `POST /catalog/backgrounds/from-images`; all three refuse with `catalog.no_images` and
  `catalog.portrait_not_chosen` (were `character.*`).
- **Every setting is described once** (`settings_registry.py`): its default, its check, and
  whether it is kept in `settings.json` or the OS keyring. Loading, validating a save and the body
  `POST /settings` accepts read it, and a test fails when the API schema names a different set.
  The LLM key is the registry's keyring setting; its entries keep their names, so a stored key is
  still found. The settings page draws those rows from it too (`described` in `GET /settings.json`,
  API 1.1.0), looking exactly as before: a new text, folder, choice or switch setting is a registry
  entry and its Czech words.
- **A gallery tile names the pipeline that made it**, not its generate tab: the badge read `tab 1`
  on every render of a tab never renamed. It shows while the renders came from more than one
  pipeline, as the pipeline's model and task (`qwen image · text to image`).

## 1.0.0 — not tagged yet

The first release; nothing before it was published. Versioning starts here for every
project and for the API schema, which counts its own versions from here on. What it holds:

### Tools (`tools/`)

- **The sprite chain**: `extract-frames` (an mp4 to PNGs), `pick-frames` (thin frames
  down by pipeline or by hand), `remove-background` (key a flat background out, with
  hard-edged methods for pixel art), `pack-sprites` (a sheet and an atlas, engine
  formats included) and `build-animation` (gif, apng or animated webp). Each stage
  writes a folder the next reads, plus a manifest.
- **The generation lane**: `prompt-forge` (variation prompts from an LLM),
  `comfy-batch` (render them through ComfyUI: images, clips and tracks) and
  `contact-sheet` (one sheet of what came back).

### Smidja Studio (`apps/asset-workbench`)

- A localhost page that drives both lanes, called **Smidja Studio** (the asset forge);
  `asset-workbench` stays the code name of the folder, package, command and data folders.
  A project is a **game**: its folder, the footage folders it reads, and its own
  `catalog.sqlite3`.
- The rail's places, in three runs: *make* (board, generate, compose), *kept* (prompts,
  library, frame sets) and *plan* (catalog, levels), plus the **game** place (disk and
  prune, pipelines, footage sources).
- The **board** of the game's ideas (several boards, as tabs): notes, pictures, pages that
  rise from the board's foot as a document, swatches with named colours (`#` in a page lists
  them), relations with a note, and make dialogs. *Start from a sentence…* reads what is
  picked on the board (pictures described first) and lists what the writer wrote before it
  lands. A board exports as a zip it can be brought back from, or as Markdown.
- **Generate** (pipeline, prompts, render, gallery) with named run tabs, several on one
  pipeline, and the refine loop. Image, video and audio pipelines, each kind shown,
  collected and played; a pipeline is checked against the ComfyUI it runs on, nodes and
  files both; describe from an image; an LLM writer for prompts, songs and edits.
- **Rotate a character** and **make character…** from a picture in the gallery, the library
  or the catalog: its other sides from one Qwen edit, picked from seeds.
- **Compose** (pick, edit, sheet, scene) on sprite-workbench's stages; **frame sets**; the
  **library**; **prompts** (saved prompts, styles, variations, versions); the **catalog**
  of what the game needs against what exists; **levels** drawn from the catalog's areas,
  exported to Godot.
- Game export through `workbench-export` (keeps what was edited in the game folder), the
  activity log (`workbench-events`), the audit trail and log dock (`workbench-audit`),
  ctrl+K, three themes.
- **Settings** as a side list with a search. Every key is in one keymap and can be rebound;
  the places' knobs (nudges, steps, delays) are settings too.
- **English and Czech**: settings › appearance › language. Every refusal names its own code
  (`board.limit_reached`, `catalog.slot_taken`, …) in one error shape, `{code, message,
  params, errors}`, and is said in the page's language. See `docs/spec/errors.md` and
  `docs/spec/i18n.md`.
- **A Windows installer** (embedded Python, a launcher, Inno Setup, a tray icon), and an
  **update check**: settings › updates asks the GitHub release feed whether a newer version
  is out, shows its notes, and on Windows downloads the setup, checks its `.sha256`, backs
  up the home's databases and installs it quietly, starting the app again.

### Libraries and schema

- `sprite-workbench`: the pick, edit, pack and compose stages as a library.
- `workbench-core`, `workbench-events`, `workbench-audit`, `workbench-export`,
  `workbench-flags`: the server scaffolding, the activity events, the audit marks, the export
  writer and the feature flags.
- `workbench-api`: asset-workbench's HTTP API as an OpenAPI 3.1 schema (1.0.0), tested
  against the running app.

### Working on it

- All the Python is linted and formatted by ruff (0.17.3, the root `ruff.toml`); every
  project's `tests/test_style.py` fails otherwise. See CONTRIBUTING.md, *Style: ruff*.
- asset-workbench's import rules are a test (`tests/core/test_boundaries.py`), and
  `scripts/affected-tests.py` runs what a change can break.
