# Catalog

Status: built (asset-workbench 4.0); one per game since the games refactor. This is the spec the implementation follows;
[`asset-workbench/README.md`](../../apps/asset-workbench/README.md#the-catalog) says how it is used.

asset-workbench makes assets (prompts, generate, gallery) and builds them
(pick, edit, pack, animate). It could not say what is **missing**. The catalog is
a tracker, one per game (kept in the game's own `catalog.sqlite3`), that answers:

- What characters do I have, and which animations does each have or lack?
- What backgrounds exist for each level or area, and what is missing?
- What props, items, UI and effect sprites exist, and are they finished?
- What should I ask the artist for next?

Nothing in the app modelled a character, an animation set or a status before. The
nearest things were a "look" group (`features/gallery/looks.py`, a tag plus a list of render
ids), frame sets (the source of an animation) and library entries of
`kind: "animation"`. The catalog does not replace them; it points at them.

## Decisions

| Question           | Decision                                                                                         |
| ------------------ | ------------------------------------------------------------------------------------------------ |
| Where in the app   | A place in the rail of its own, beside the library and prompts. It is the open game's.           |
| How it is reached  | The rail's **catalog**; its tabs sit in a row where a project's steps would be.                  |
| Storage            | One SQLite file per game: `<game>/.asset-workbench/catalog.sqlite3` (the home's with none open). |
| How it is built    | SQLModel entities, a repository over a session, Alembic migrations (as `novel-codex-service`).   |
| Link to real files | Manual. The user attaches a library entry or frame set. Status is set by hand.                   |
| Status automation  | None. Building a sheet does not move a status; the drawer only offers "mark approved".           |

It was first a per-project view, chosen from eight placements drawn on a Claude Design
canvas. It became global in 5.0, because a game was made across several projects, and then one
per game when a project became a game (its footage folders are the game's sources); both moves
are in [`design/decisions.md`](../design/decisions.md).

## Concepts

### Status and priority

Status is a fixed, ordered enum shared by everything that can be finished:

| Value          | Shown as    | Meaning                                                       | Done |
| -------------- | ----------- | ------------------------------------------------------------- | ---- |
| `missing`      | missing     | Required, and nothing exists. The default when no row exists. | no   |
| `planned`      | planned     | Agreed, not started.                                          | no   |
| `in_progress`  | in progress | Someone is working on it.                                     | no   |
| `needs_review` | to review   | Delivered, awaiting a decision.                               | no   |
| `approved`     | approved    | Done.                                                         | yes  |

Priority is `must` or `nice` (default `must`). It only orders the gap list; it never
changes a percentage.

### Character

Name, description, role (`player`, `npc`, `enemy`, `boss`, `other`), tags, notes, artist,
licence, an optional portrait link, an optional `variant_of` (the base it is a variation of:
a fire form, a winter coat, a recolour; see [Variations and items](#variations-and-items)), a
`variation_label` (what a base is called among its variations, "court robe"; null is "the base"),
`directions`: 1, 2, 4 or 8, and `standing_height`: how tall it stands in
the game's pixels (1 to 4096, null when not set). A variation of a variation is refused, and so is
making a base with variations a variation (`catalog.variation_has_variations`); the
variation points at its base and, with no height of its own, stands as tall as it
(`effective_height` in the answer). `GET /catalog/characters/{id}/sizes.json` measures the frame
sets its animations link to; `GET /catalog/standing.json` answers for the open set, and pick,
edit and normalise offer that height as a target.

A character also keeps `references`: the pictures it is drawn from, in order, each a link
like the portrait (a library entry, or a frame set with its project). They live in their own
table, `character_refs`, and go with the character when it is removed; the files they point
at are never touched. A save that sends `references` replaces the list, one that leaves them
out keeps it. `POST /catalog/characters/from-images` makes a character from renders: it keeps
each render in the library first (one already kept there is reused, found by its `render_id`),
then links the library entries as the references and one of them as the portrait. The save is tried first and taken back, so one that is
refused (a name taken) keeps no picture; making an asset or a background from a picture and
`add-references` work the same way. Library
entries and board pictures (`board_pictures`, kept in the library by way of the project's
`references/`) can be among them. The
`description` holds what it looks like, for the prompts that will draw it.

The list is the character's **gallery** (canvas 2026-11-17, G2a): each picture has
an `id`, a `role` and a `caption` (at most 120 characters, spaces folded). `role` is `reference`
(the default, and what a picture saved without one is), `promotional`, `concept` or `other`.
Only a reference is drawn from: generate with a character (`features/make/character_use.py`
leaves out any other the page names), a board's character card and make… on it, and the board
tools (`list_characters`, which the recipes planner reads too) are given the references alone
(`catalog/repository/refs.py`, `is_drawn_from`; the page's `shared/character_refs.ts`). The
`character:` search of the assets still finds every picture of the gallery. A save whose links
leave out `role` or `caption` keeps what each picture it already has says, so dropping one keeps
the others as they are; `add-references` takes a `role` for every picture it adds (one it has
keeps its own). `POST /catalog/characters/refs/update` sets the role, the caption or both on one
or many pictures by their ids (`catalog.reference_role`, `catalog.reference_caption`,
`catalog.reference_missing`, `catalog.reference_no_change`). `refs/remove` takes pictures out by
their ids and `boards/add`, `boards/remove` link and unlink one board, so a change made on a page
read a while ago touches nothing given to the character since. `add-references` writes only the
new rows: the others keep their ids, and one whose frame set was removed since refuses nothing.

Direction names are fixed per count, so a cell means the same thing everywhere:

| Directions | Names                                                                |
| ---------- | -------------------------------------------------------------------- |
| 1          | none, stored as the empty string                                     |
| 2          | `left`, `right`                                                      |
| 4          | `up`, `down`, `left`, `right`                                        |
| 8          | the four above plus `up_left`, `up_right`, `down_left`, `down_right` |

A variation always has its base's template, directions and role (the server sets them, whatever
the body says), and saving a base sets them on its variations too.
Edit's *recolour · new set…* makes one too (`features/catalog/variations_made.py`): a variation named
*<look>* (the recolour's name; one made from a look before variations, as *<character> · <look>*, keeps its name and
is found by it) of the character whose animations use the recoloured sets (a variation answers
for its base), with an animation per recoloured set pointing at the new set, in progress and with
no sheet until one is packed. Made again under the same name, it is updated, not doubled.
*recolour…* on a picture the character shows (its portrait or a reference) makes the same
variation with the recoloured picture as its portrait (`make_variation(..., portrait=)`), with or
without recoloured sets ([assets](sections/assets.md)).

### Animation type (the master list)

Shared by every character: name, category (`movement`, `combat`, `reaction`,
`interaction`, `emote`), whether it loops, a suggested frame count and FPS. A new catalog
is seeded with `idle`, `walk`, `run`, `jump`, `attack`, `hurt`, `death`. The suggestions
fill the form; they are never enforced.

### Requirement template

A named set of animation types ("Basic Enemy = idle, walk, attack, hurt, death"). A
character points at one. Templates are **live**: editing one changes what every character
using it requires. A character adds or removes single items (`character_req`: `add` or
`remove`):

```
required(character) = template.anim_types + added - removed
```

"Missing" is derived, never stored: a required slot is missing when it has no row, or its
row says missing. A removed requirement does not delete a row that already exists; the row
stays in the matrix, marked `extra`, so work already done is not hidden.

### Animation (a slot)

One row per (owner, animation type, direction): status, priority, source link, frames,
FPS, frame size, notes. The owner is a character or an asset. A slot is an animation type
in one direction, so an 8-direction character has 8 slots per animation type.

- A matrix **cell** is the roll-up of its slots: the lowest status among them.
- A row's **percentage** counts slots (approved over required), not cells, so a half-drawn
  walk cycle reads as half done.

A change of status is written to `status_log`, shown in the slot's drawer.

A slot also names the files it is made of: `sheet_ref` and `anim_ref`, library entry ids (a
sheet, an animation). They are pointers like a link: no foreign key (the library is not in a
dump), and a removed entry shows as a broken link (`sheet_ok`, `anim_ok` on a read). Blank takes
one away. A pack or animate save of a frame set fills the empty one of every slot whose source is
that set, in that project (`BuildFlow._fill_catalog`, `features/frames/build_flow.py`); a link set by hand stays, and the status is
not moved. The sheet and animation stages read these links first: set, the stage is done when the
entry is there; unset, it is guessed from the library's provenance as before.

A real file is assigned to an anim type with `/catalog/animations/assign`
(`features/catalog/catalog_assign.py`): a library sheet or animation becomes the slot's `sheet_ref` or
`anim_ref` for each direction named. A missing slot is made, and a character that does not
require the anim type is made to (an `add` against its template). What the file says about itself
(frames, fps, frame size, the frame set it was built from) fills what a slot leaves blank, never
what it has. A slot that already points at another file is a 409 unless `replace` is on; the
status is not moved.

### Scene

Several sprites animated together, with sound cues along the way (a sword swing with its
swoosh): one row per (owner, name), owned by a character or an asset like a slot, with status,
priority, `length_ms`, a source link (the composed file), notes, and two ordered lists:

- **layers**, bottom to top: a slot (`animation_id`, null once that slot is removed) or only a
  label, for a sprite that is no slot of its own.
- **cues**: a library track (`track_ref`) or a label, `at_ms`, the composed `frame` it falls on,
  `gain_db` (-60 to 24). Read back by time.

The composed file is the truth; the layers and cues kept here are a copy. A save that sends
`layers` or `cues` replaces that list, one that leaves it out keeps it. A change of status goes
to `status_log` with owner kind `scene`.

### Character sound

One sound a character makes (`character_sounds`, cascading with the character and
with the animation type): on one of its animations (`anim_type_id`) or one of its own that the game calls
by a name (`voice`, up to 48 characters; check `one_action`: exactly one of the two), a library
track (`track_ref`), the animation's `frame` it starts on (from 0; null: as it starts; one of
its own has none) and `gain_db` (-60 to 24), in `position` order. Several on one action and frame
are takes the game picks between. A character save's `sounds` replaces the list, one that leaves
it out keeps it (`catalog.sound_action`, `sound_no_track`, `sound_not_number`, `sound_frame`,
`sound_gain_range`). In `TABLES`, so a dump carries them; a track one names is *used:catalog*.

### Sound

A sound of the game nobody says, made by the voice server from what is heard in it
([ADR 0015](../adr/0015-sound-effects-from-smidja-voice.md)). `sounds` has its `name` (what the game
calls it by), its `description`, its `seconds` and, only when it is a character's, whose it is
(`character_id`) and on which animation (`anim_type_id`; none: the game calls for it by its name), and
its `processing`: as far as somebody chose it, `trim`, `loop`, `fade_in`, `fade_out` and `level`. So a
door, rain or a menu click is nobody's. A name is there once per character, and once among nobody's.

`sound_takes` are the times it was made: what each was made from (`description`, `asked_seconds`,
`seed`), how long it came out (`seconds`, its silence taken off), what was measured in it (`checks`),
its wav in the game's `sound-takes/` (`file`), the wav as the model made it beside that (`original`,
and how loud that is, `original_level_db`), what was done to that to make `file` (`processing`), its
track once it was used (`library_id`), and whether it was put aside (`dropped`). Both go with the character and with the animation type.

- **Its state** is worked out (`features/catalog/sound_states.py`), as a spoken line's is: `to_make`,
  `to_pick` (takes that fit, none of them in use), `ready`, or `stale`, with `why` (`description`,
  `seconds`), when what it has was made from something else.
- **Writing** (`POST /sound-effects/write`) adds, changes and takes out sounds, all or none
  (`sound.refused`, a problem per sound). A character's sound may come without its name or
  description: it is named after its animation and described by the model prompt `sound.effect`, which
  leaves out who the character is and how long the sound is, as the audio model can use neither. With
  no length either, it is as long as the animation plays once (0.5 to 30 seconds). A sound given to another character or animation takes the takes it uses along.
- **Another processing** (`features/catalog/sound_processing.py`) comes with the writing: an option
  left out stays as the sound has it, null is nobody's choice any more. It makes nothing stale and
  needs no model: each take of the sound whose own `processing` is another one, those put aside too,
  is made anew from its original by the voice server (`/v1/effects/process`) within the request, a
  few milliseconds each, so there is nothing to wait for after it. The answer names them
  (`processed`) and says what changed of each sound, as it was (`before`, null for what was not
  chosen): one write sets several sounds, and writing `before` undoes it whole. A take with a track
  has that track's file replaced under the same id, so what uses it plays the new sound (a track's
  `/library/image/{id}` is asked about each time, a 304 while it is the same file). Everything
  is asked of the server before anything is written: `voice.server_down`, or `sound.take_gone` for a
  take whose original is gone (one put aside is passed over), leaves the files and the catalog as
  they were. A job catches up at its end with a processing chosen while it ran.
- **Reading** (`GET /sound-effects.json`) answers the sounds and, beside them, every character
  (`characters`), and what characters do that no sound is written for (`actions`,
  `features/catalog/sound_actions.py`): each animation a character has or requires itself, a
  variation's own only, and each name its sounds are called for by, with what a sound written there
  would say. A sound and an action both say the `tracks` the character makes there that no take is
  (chosen from files or the assets), and how long the animation plays (`plays_seconds`).
  `GET /sound-effects/ready` asks the voice server whether one can be made now; it is apart because a
  server that does not run takes about two seconds to be sure of.
- **Making** (`POST /sound-effects/make`) is a job of the render line, kind `effect`: up to 100
  sounds, by their ids or by state, 1 to 4 takes of each, the sound's id being each item's `line`. The
  job reads the sounds when its turn comes. How it goes, is held, stopped and resumed is
  `features/catalog/server_jobs.py`'s, shared with the voice jobs. `sound.server_old`,
  `sound.model_missing` and `voice.server_down` are said before it waits in line, `sound.gpu_full` as
  it fails. A voice server that is degraded still makes effects: its `status` speaks of the voices.
- **A take made again**: each has its own `seed`; its sound alone, one take, with that seed is the
  same one, or one alike at another length.
- **Used** (`POST /sound-effects/mark`, `use`), a take becomes a track in the library named *Fox ·
  jump*, or *door creak* when it is nobody's. Several may be in use on one sound, and the game varies
  between them; using one that fits lets go those that no longer do. One whose track was removed from
  the assets since gets a new one. `unuse` leaves the track; `drop` does that and puts the take aside;
  `undrop` and `use` take it back.
- **In use, for a character's sound,** is not a column. It is read off `character_sounds`: a row of
  the same character, action and track, with the frame it starts on. So a sound removed in the sounds
  view, or a list saved without it, takes it out of use with nothing to keep in step. For a sound of
  nobody's it is `picked` on the take, whose track then counts as used (`library_uses.py`).
- A character's removal counts them (`made_sounds`, `sound_takes`) and leaves the files, which
  *disk*'s rule `sound-takes` offers.

On the page they are the sound place's *effects* ([sound](sections/sound.md#the-effects-what-the-person-sees)), behind the
feature `sound-effects`, and a character's own are among its *sounds* in the catalog once they are used.

### Area and background

An area is a level, a biome or a screen. A background belongs to one area: name, type
(`parallax`, `scene`, `tileset`, `skybox`, `overlay`), depth (parallax order), size,
tileable, a variant (`night`, `rain`; a row of its own), status, priority, source, notes.

A background has no virtual requirements. A **layer preset** ("Parallax forest = sky, far
hills, mid trees, near trees, foreground") is *applied to an area* and creates one real row
per layer, status `missing`; layers the area already has are left alone. The grid then shows
rows that exist. This is the deliberate difference from characters: a character needs a
requirement for every animation type, whereas an area's layers are few and often edited by
hand.

A background's `scroll` is how fast that parallax layer moves with the camera (1 with the ground, 0
not at all), null until set. An area drawn as a level of the game, with what stands in it, is not
the catalog's: levels are made in an app of their own
([ADR 0016](../adr/0016-levels-in-an-app-of-their-own.md)).

### Relationships

Characters are tied to each other (TODO canvas 2026-11-17, https://claude.ai/artifact/SmEEXN2MouBnJ7btxh9LR5,
row R: R1 + R2 + R3 picked). The catalog owns the ties; the board only shows them. A **tie**
(`character_relations`, `CharacterRelation` in `catalog/db/character.py`) is:

| Field      | What it is                                                                                     |
| ---------- | ---------------------------------------------------------------------------------------------- |
| `from_id`  | the character it reads from (a foreign key, cascading)                                         |
| `to_id`    | the other one (the same)                                                                       |
| `kind`     | `family`, `friend`, `ally`, `rival`, `enemy`, `mentor`, `serves` or `other` (checked)           |
| `label`    | free words, at most 80: `mother`, `older sister`, `rival since the frost festival`             |
| `mutual`   | both ways (sisters, rivals); false is one way (a mother, a mentor, who serves whom)            |
| `note`     | markdown, at most 4000: what the writer is told about the two                                  |
| `created`, `updated` | as everywhere                                                                        |

It reads **"from is to's label"**: Ember Matron → Fire Mage, `family`, `mother` is *Ember Matron is
Fire Mage's mother*. `mentor` reads from the teacher, `serves` from the one who serves. The kind
says how it is drawn and grouped; the label says the rest, so `other` is a tie only its label
names.

- **One per ordered pair** (`uq_character_relations_from_id_to_id`). A tie both ways is also the only
  one of its reverse pair: saving A → B when B → A exists and either is mutual is refused
  (`relation.exists`, 409, naming both characters), as is turning a tie mutual while its reverse has
  one of its own. A constraint cannot say that, so `RelationRepository._check_pair`
  (`catalog/repository/relations.py`, a mixin of `CatalogRepository`, as the story is) does.
- **Never to oneself** (`relation.same_ends`, and a check `two_ends` underneath). An unknown kind is
  `relation.kind_unknown`; a label or note too long `relation.too_long`; a new tie without both
  ends and a kind `relation.incomplete`; an end that is no character `catalog.missing`.
- **A save with an id** keeps what it leaves out; sending `from_id` and `to_id` swapped turns the tie
  round (the page's *reverse*).
- **It goes with either character** (both keys `ON DELETE CASCADE`); the removal table counts the
  ties a character takes with it (`goes`, `relations`).
- In `TABLES`, so a dump carries the ties and a restore puts them back. `/catalog.json` answers them
  as `character_relations`, in the order made.
- **The board** shows a tie between two character cards of the catalog as an edge of its own,
  read from the catalog and never written into the board's document (the board's sync carries only
  what the board holds; [board](sections/board.md)). An edge drawn on the board between two cards
  can be saved to the catalog as a tie; after that the two are separate things.
- **A model** ties two characters with the agent tool `relate_characters` (by their ids), which
  changes the tie they already have rather than refusing ([agent tools](agent-tools.md)).
- **A model** makes a character with `create_character`, a variation with `add_variation`, and
  tags characters, backgrounds, assets, saved prompts and library entries with `tag` (adds and
  removes, or with `set` replaces; `list_tags` first). A name the catalog has among the bases, or among a
  base's variations, is refused (`catalog.name_taken`), as it is for the page: the check is the
  repository's (`refuse_name_taken`: spaces folded, any case, cut to `VARIATION_NAME_MAX`)
  ([agent tools](agent-tools.md)).

### Story: act, quest, step, relation

The story place ([sections/story.md](sections/story.md)). An **act** groups quests, in order. A
**quest** (`main`, `side` or `barks`) has a name, a summary, its place in the act and, once dragged
on the map, `map_x`/`map_y`. A **step** is one beat of a quest: a `goal`, the `area_id` it happens
in (set null when the area goes), its `staging` (`overlay`, `in_world`, `bark`), its `state`
(`todo`, `begun`, `done`), and `needs`/`gives`, JSON lists of flag names; `quest_step_who` lists
the characters in it, in order, cascading with them. A **relation** is a hand-drawn tie between two
quests, one per pair in that direction, with a label. Flags are names, not rows: a quest's status,
what a step owes the catalog and the map's edges are derived from these rows by
`features/catalog/story.py`, never stored.

### Asset type and asset

Asset types are a tree you edit (`Sprite › Prop › Furniture`), each with the status a new
asset of that type starts as. An asset is anything that is not a character or a background:
name, type, status, priority, size, source, tags, notes, and optional animations, which are
`animations` rows with an `asset_id` (a chest opening is the `open` animation of "Lantern").
A type cannot sit under itself or under one of its own children; deleting a type deletes the
ones under it and leaves its assets untyped.

### Variations and items

A **variation** is a character of its own whose `variant_of` is its base: a fire form, a winter
coat, a recolour, the same body holding a staff. It shares its base's role, directions and
template (the server keeps them equal), its ties and its story, and has its own name, portrait,
gallery, items and animations. Its full name is *<base> · <name>* (a name that already starts with
the base's is not prefixed twice; `catalog/family.py`). A variation of a variation is refused.
`POST /catalog/characters/variation` makes one (`base_id`, `name`, `own`: the types it owns from
the start, each with a planned row in every direction, and an optional `portrait`).

For each animation type its base requires, a variation is one of three, said by its own rows and
requirements only:

| State      | When                                                       | In coverage and gaps                                   |
| ---------- | ---------------------------------------------------------- | ------------------------------------------------------ |
| own        | it has any `animations` rows of that type                  | its own cell, counted in its `done / total`, gaps list |
| follows    | it has none                                                | the base's cell marked `follows`, counting nothing     |
| not needed | its requirement of it is removed (`/catalog/requirements`) | a `not_needed` cell, counting nothing                  |

A type only the variation requires (added) is its own from the start. Removing a base leaves its
variations as characters of their own (`variant_of` set null).

An **item** is an asset, usually filed under `Item › Weapon`, `Accessory` or `Outfit` (seeded
under Item), with four fields of its own, all optional:

| Field             | Holds                                                                                  |
| ----------------- | -------------------------------------------------------------------------------------- |
| `grip`            | `{x, y}`, fractions of its picture: where a hand holds it (the hand point meets it)    |
| `slot_id`         | the slot it usually goes in                                                            |
| `usually`         | `attached` (rides a point of every animation) or `drawn_in` (drawn into her frames)    |
| `layer`           | `front` or `behind` her body (a cape is behind)                                        |

**Slots** are the game's list (`item_slots`, edited in Setup), each with the point of the base
animations an attached item rides, the layer its items are drawn on, the asset type its items are
offered from, and whether what goes in it is always drawn in:

| Slot      | Point     | Layer  | Items of  | Always drawn in |
| --------- | --------- | ------ | --------- | --------------- |
| main hand | hand      | front  | Weapon    |                 |
| off hand  | hand_off  | front  | Weapon    |                 |
| head      | head      | front  | Accessory |                 |
| shoulders | shoulders | behind | Accessory |                 |
| back      | back      | behind | Accessory |                 |
| waist     | waist     | front  | Accessory |                 |
| outfit    |           | front  | Outfit    | yes             |

What a character (a base or a variation) holds is `character_items` (`catalog/db/items.py`, read
and written by `catalog/repository/items.py`): one item per slot per character, `attached` or
`drawn_in`, `front` or `behind`, and an optional loop of the item's own (a library sheet or
animation, played wherever it is attached), answered as the character's `items`. Left out, how and
layer are the item's usual, else the slot's. An outfit (a slot that is always drawn in) refuses
`attached` (`catalog.item_drawn_only`); making a slot always drawn in sets what every character
holds in it drawn in. How an item sits is information: what a variation owes is said by its rows,
never by its items. `POST /catalog/characters/items/save` fills or empties a slot; the board's
`give_item` tool does too, on a variation it names. It refuses as `item.ask_first` in a turn that
only proposes, `item.missing` for a slot or item the catalog has not, naming those it has, and
`item.variation_missing` (params `character`, `name`) for a variation the character has not,
naming `add_variation`: only that tool makes one, with its name check and its own animations
(until 2026-12-20 `give_item` made it, and said `item.not_found`; `look.ask_first`,
`look.not_found` and `item.not_found` stay registered).

**A variation's picture.** An edit render (`kind: edit`) with `portrait_of` (a character id) gives
its first result to that character as it lands: kept in the library, made its portrait while it has
none, and added to its references, with no page open; the render's result says so
(`portrait_of`: `character_id`, `picture`, `portrait`). An unknown character is refused when asked
(`catalog.missing`).

**Removing.** A character takes its items (`ON DELETE CASCADE`); its variations stay, unlinked. An
item removed empties every slot it filled (`character_items.asset_id` is `ON DELETE CASCADE`). A
slot removed empties every character of it, and items whose usual slot it was keep none.

**Exports.** A variation's sheets go under its own folder (`{variation}`, see [Export](#export)); an
attached item is not exported yet (an attachment per frame needs export-model to carry points;
`docs/next-steps.md`).

### Links

A link is a pointer, never a copy.

| Kind       | Ref              | Project                   | Resolved by                                   |
| ---------- | ---------------- | ------------------------- | --------------------------------------------- |
| `library`  | library entry id | none (the game's library) | `GalleryService` (a file still on disk)       |
| `frameset` | the set's id     | none (the game's set)     | its row in `frame_sets` ([ADR 0007](../adr/0007-frame-sets-are-catalog-rows.md)) |
| `frameset` | frame set name   | the project's folder      | `studio.project_sets` over `Registry.known()` |

A frame set of the game's is kept by its id (`<prefix>_set`, and `<prefix>_version` when a version
is meant; a gallery picture's `set_id` and `version`): read, the link answers `set_id`, the set's
name and folder as they are now (`ref`, `project`) and `removed`. A rename changes nothing here; a
removed set's link reads `removed` and `ok: false`, whatever set has its name since. A link sent
by name and project folder is kept by id when the game has that set (one release of grace for the
page, `SetLinks.columns`); only a set the game has no row for (one built in a footage folder that
was a project of its own) stays a name and a folder. Such a link without a project is refused.
A project that has left the projects list counts as gone, so its sets' links read `ok: false`.
A set linked from a character's slot, portrait or gallery becomes that character's when it is
nobody's yet (see *Frame sets* below).

A frame-set link that resolves also carries `stages`, read on every catalog read and never stored: whether
the set has `frames`, a non-empty `picked` or `cutouts` folder under the project's output root (or a set made
from it by removing the background), and a library `sheet` or `animation` whose provenance names the set and its
project (`features/catalog/catalog_links.py`, `stage_check`). The matrix shows them as five marks on a cell (a stage
counts when every linked slot of the cell has it), the cell drawer as a strip with the next stage, "open in
pick/edit/pack/animate" and, once every stage is reached, "mark approved". Status is still set by hand: the
button is a suggestion you press. The gap list says "next: cutout" on a line whose slots are linked.

A link whose target is gone comes back with `ok: false` and the page shows it as missing.
It is not removed on its own.

A link is shown as a picture: a library entry's thumbnail, a frame set's first frame
(`GET /catalog/frameset/thumb?project=&name=`, which reads only from known projects). A character's portrait is a 240px tile with the entry's
star (read from the library; a frame set has none) and a full-size button that opens the shared
viewer. The picker is a grid of large pictures, starred first, nothing linked until "use".

### Shared on everything

Tags (the rules of `marks.clean_tags`: 24 characters, 12 per item), notes, artist, licence,
`created` and `updated`. Collections are not a separate concept; tags cover them. A tag is the
game's, one vocabulary across the catalog, the assets, the saved prompts and the renders (the game
place's tags tab): the catalog's tag field offers it, and a tag saved under an old
spelling is saved as the kept one.

## Storage

File: `catalog.sqlite3` in the open game's `.asset-workbench/` folder (`GameDatabase` in
`services/catalog_database.py` picks it per call: the request's game, the one its address names,
else the home's ([ADR 0009](../adr/0009-a-window-per-game.md)); work that outlasts a request pins
its own game's file). Outside any game it is the one in the workbench home
(`~/.asset-workbench`, or beside the library a test points the server at), which also keeps every
game's activity log for the landing calendar. Every file runs the same migrations. It is the one
state file that is not JSON, because the data is
relational and edited a cell at a time. It follows `novel-codex-service`'s way of using a
database, with the differences a local file needs:

| `novel-codex-service`                | here                                                                                                                                                                     |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| PostgreSQL, one `DATABASE_URL`       | SQLite, one engine per file: `GameDatabase` on `app.state` hands each call the open game's `CatalogDatabase`                                                             |
| `get_engine()` cached globally       | `CatalogDatabase` owns the engine; `close()` lets go of the file                                                                                                         |
| `Depends(get_session)` per request   | `Depends(get_read_session)` / `get_write_session` (`web/deps.py`); a write session is one transaction per request, so the catalog and the prompt library commit together |
| `alembic upgrade head` from a script | the same migrations, run in code when a file is first opened                                                                                                             |
| `uuid.uuid7` ids                     | `uuid4().hex[:8]` (this app targets Python 3.11)                                                                                                                         |

Rules:

- The file is created on the **first write**. With no file, a read answers the seeded lists
  from memory (`seed.empty_catalog()`) and makes nothing. The seeds have ids derived from
  their names, so the first migration writes exactly the rows an empty read showed.
- `PRAGMA foreign_keys = ON` and WAL mode on every connection; cascades depend on them.
  `synchronous = NORMAL`, safe in WAL mode: a power cut may lose the last commit, never the file.
- Opening a file tidies it (`sqlite_upkeep.py`, the audit file too): compacted (`VACUUM`) when a
  fifth or more of it is free pages, analysed when it has no statistics; closing it runs
  `PRAGMA optimize`. A file that cannot be tidied is used as it is.
- Every foreign key's column has an index (SQLite makes none, and a cascade or a `SET NULL`
  scans the child table without one), except where an index or a key leading with it already
  is; so has every frame-set link column. An index over an expression (the library's
  `lower(coalesce(project, ''))`, `lower(prompt)`) is used only when the query writes the same
  expression, a literal written into the SQL rather than bound; `compare_metadata` skips those,
  so a test reads the query plans instead.
- A file that is not a database, or whose Alembic head is newer than the app's, is refused
  with `409` naming the path and is **never replaced**.
- An upgrade is one transaction, on an engine only it uses (`sqlite_upgrade.py`, the audit file
  too): cut off or failed, the file is as it was and the next open tries again. Before it, the
  file is copied to `backups/<name>-<revision>.sqlite3` beside it, one copy per revision; a file
  from a newer app is refused naming the newest copy this one can open, which lacks what changed
  since. This holds for a branch run once on a real game too.
- A new revision is written by `task workbench:revision MSG="what changed"` (`AUDIT=1` for the
  audit file's).
- `render_as_batch` is on, because SQLite cannot `ALTER` most things; every constraint is
  named (`catalog/db/base.py`).
- The model and the migrations must describe the same schema; a test compares them with
  Alembic's `compare_metadata`.
- Stopping the server disposes the engine (Windows will not delete a folder whose SQLite
  file is open).
- 2026-11-19: the history (catalog 0001-0030, audit 0001-0004) was flattened into one `0001`
  each, building today's schema and seeds; the files then at the old head were restamped `0001`
  and their tables left as they were. A change to an entity is a new revision, `0002` onwards.
- 2026-11-23: catalog `0002` makes frame sets rows (*Frame sets* below); it is the first revision
  that reads the game's disk, once, inside the migration.
- 2026-11-23: catalog `0003` adds `frame_sets.fold_kept_at` (a set kept apart is offered to be
  folded once).
- 2026-12-16: catalog `0004` adds `picture_sides`, the take chosen for each of a picture's sides.
- 2026-12-20: catalog `0005` adds the foreign-key and frame-set link indexes that were missing,
  the library's list index (`state, created, position`) and its two search expressions, and
  drops four owner indexes a unique constraint already covered. Indexes only, no table rebuilt.
- 2026-12-28: catalog `0007` adds `sounds` and `sound_takes` (*Sound* above).

### Layout

```
src/asset_workbench/catalog/
  vocab.py             statuses, roles, direction names, the seeded lists
  seed.py              the seeds with stable ids, and the empty catalog
  coverage.py          pure arithmetic over a loaded catalog: required, matrix, gaps
  db/                  SQLModel entities, the engine, `upgrade`
  models.py            the request bodies of the catalog routes (prompt_models.py: the prompt library's)
  repository/          CatalogRepository: reads, validated writes, dump and restore (library.py, lineage.py, ...)
  prompt_query.py      the prompt library's search string, parsed
  library_query.py     the assets' search as typed, read into terms (repository/library_search.py runs it)
  tag_rules.py         auto-tag rules: which tags a new library entry gets
  migrations/          env.py, script.py.mako, versions/ (0001_schema.py the schema and the seeded lists, then 0002 on)
  alembic.ini          for `task workbench:revision` (autogenerate)
services/catalog_database.py  the file's lifetime, reading and writing sessions
features/catalog/catalog_service.py   the catalog over a request's repository: one method per save/remove, snapshot, export
exports/handoff.py            the hand-off as Markdown or CSV
features/catalog/catalog_links.py     whether a link's picture or frame set is still there
features/catalog/routes/catalog.py          the routes below: parse the request, call the service, shape the answer
```

### Schema, version 1

Tables: `anim_types`, `templates`, `template_anims`, `characters`, `character_req`,
`animations` (a character's or an asset's, a check that exactly one owner is set),
`areas`, `layer_presets`, `layer_preset_layers`, `backgrounds`, `asset_types`, `assets`,
`tags` (a tag is a row, with a join table per kind of owner: *The game's tags*, below), `status_log`. Parents cascade to children that mean
nothing alone (a character's animations, an area's backgrounds, a template's links);
`template_id`, `variant_of` and an asset's `type_id` become null when what they point at is
deleted. `status_log.owner_id` is deliberately not a foreign key: history outlives what it
was about.

The unit of work cannot order inserts across tables with no ORM relationships, so a restore
flushes each table whole, parents first. Every row is validated against its model before anything
is deleted: a wrong type or a table that is not a list is `catalog.dump.bad_row`, a document of a
later `version` is `catalog.dump.newer`; a table the document does not have is empty.

### Prompt library

The prompts worth keeping live in the same file, beside the catalog but not
part of it: `saved_prompts`, `prompt_tags`, `prompt_styles` and `saved_searches`
(`catalog/db/prompts.py`, `catalog/repository/prompts.py`). They are outside `TABLES`, so a
catalog `dump` leaves them out and a `restore` leaves them alone. The server reaches them
through `PromptLibrary` (`services/prompt_library.py`), built over a `PromptRepository` on
the same request session as the catalog.

- A prompt is unique by its text with case and spacing folded (`key`), enforced by the
  database. `position` orders newest first; `created` keeps the JSON library's microsecond stamp.
- A prompt's tags are rows of the game's `tags`, linked through `prompt_tags` (cascade on delete;
  *The game's tags*).
- Search is `catalog/prompt_query.py` turned into SQL, no full-text index: words must all
  appear in the prompt, label, project or a tag; `tag:`, `project:` and `label:` terms match
  those fields, `-tag:` and `-project:` leave matches out, double quotes keep a phrase. Thousands
  of prompts answer in milliseconds on an indexed `LIKE`.
- The flags `is:root`, `is:variation` and `has:variations` pick prompts by where they sit in a
  family of variations.
- `saved_prompts.parent_id` is itself a saved prompt (`ON DELETE SET NULL`,
  so removing a prompt turns its variations into roots). The parent comes from where a prompt
  came: a library prompt inserted into a batch is remembered on the row (`from_library`), the
  variations written from it carry it, and saving them to the library files them under it. A
  prompt cannot be a variation of itself or of its own variations.
- `prompt_versions`: when a saved prompt's text is edited (or an earlier text
  restored) the text it had is kept there, with when it was replaced and whether it was `edited`
  or `restored` over. The current text stays on `saved_prompts`, so a prompt never edited has no
  rows and counts as one version. A text that is already another saved prompt is refused, and
  removing a prompt removes its versions.
- `prompt_outputs`: what was made from each prompt (below, *What was made
  from a saved prompt*).
- A saved search is a name and a query string, listed in the order first saved.
- `library_collections`: a name and a query over the *library's* kept renders
  (`tag:fox -tag:old project:"fox girl" kind:sheet starred:yes missing:yes walk`), in the order first
  saved. It is not a prompt search, so it has its own table, and it stores no count: the server runs
  the query (`catalog/library_query.py`) and counts live. Naming one again replaces its query.
- `tag_rules`: `field op value -> tag`, in the order added (`catalog/tag_rules.py`).
  `prompt`, `label` and `project` contain the value (lower-cased), `kind` is one of still, clip, track, sheet,
  animation, and `size` is a number of pixels the longer side of `params.width`/`height` is over. The
  library's `GalleryService.append` puts the tags of every matching rule on an entry as it is recorded (so
  a keep, a pack and an animation all pass through it) and a failing catalog read never stops a save;
  `POST /catalog/tag-rules/apply` runs them over the entries already there. Tags are only ever added, up
  to the 12 an image may have, and removing a rule leaves the tags it put on. The table is part of a dump.
- Earlier versions kept the library in `prompt_library.json` and `prompt_styles.json` in the home.
  They were imported once and are no longer read.
- The activity log shares the file too: `activity_events` (one row per event, the
  workbench-events row as `data`, keyed by project folder) and `activity_counts` (the days the
  old `activity-days.json` had counted). `catalog/db/activity.py`, `catalog/repository/activity.py`;
  outside `TABLES`, so a restore leaves history alone. See `docs/spec/sections/shell.md`.

### Library

The library, every kept still, clip, track, sheet and animation of the game, lives in the same
file: `library_entries` and `library_tags` (`catalog/db/library.py`, `catalog/repository/library.py`).
Like the prompts they are outside `TABLES`: a catalog dump leaves them out and a restore leaves them
alone, so restoring a catalog never takes the images its links point at. `GalleryService`
(`services/gallery_service.py`) keeps the interface it had over the JSON file.

- An entry keeps the columns the library is searched and joined by (`file`, `kind`, `prompt`, `label`,
  `project`, `created`, `render_id`, `starred`, `position` for the order kept in) and the rest as it was
  recorded in `extra` (JSON: seed, params, provenance, sizes, the game it was made in), so it reads
  back as the dict that was written. A `kind` left out reads as a still.
- The game a render was made in (`extra`'s `project_path`) and the game a sheet or an animation was
  packed in (`provenance.project_path`) are kept as the game's id, as the history names games (see
  [a game's id](#a-games-id), `game_keys.py`), and the repository answers each as the game's folder
  where it is now, so the routes and the page see a folder as before. An id no known game has is
  answered as it is (it equals no folder); a folder kept before ids reads as it is and is matched by
  either form. No revision: it lives in `extra`.
- `file` (and `extra`'s `manifest_file`) is kept as `stored_paths.py` keeps a path: from the game's
  work root (`catalog_root`) when inside it, else absolute with forward slashes (`C:/art/fox.png`,
  never a backslash), so a game moved to another drive, machine or system finds its files. The
  repository answers this system's absolute path; a row kept before (native and absolute) reads as it
  is, is found by either form, and takes the new one when next written. No revision: the column's
  type is the same. A drive path read on Linux (or a POSIX one on Windows) stays that path, missing.
- Every entry records its file's size in bytes (`file_size`) and a picture's `width` and `height`,
  read from the disk as it is kept (`services/file_facts.py`; a clip or a track has no width). Until
  2026-10-31 only a sheet or an animation did, so a kept render had neither. Those are filled in by
  `SizeBackfill`: a thread per game started as the game is opened (and for the home's library at
  start), fifty entries a batch (`LibraryRepository.unsized`, `json_extract(extra, '$.file_size')
  IS NULL`), resting between batches, writing one short transaction each. It keeps a size or width
  an entry already holds, passes over a file that is gone (tried again at the next start), runs once
  per game per server, and is stopped before the server lets go of the catalogs. No revision: it
  lives in `extra`.
- Tags are links to the game's tags (`library_tags`), in the order given (`ordinal`), gone with
  the entry or the tag; see [the game's tags](#the-games-tags).
- Ids are up to 40 characters: new ones are eight hex characters, entries carried over from
  sprite-workbench are longer. Recording an id already held is refused.
- A file is in the library once (`ux_library_entries_file`; the copies earlier saves
  had made were folded into each file's oldest entry once, by an earlier form of it, which is gone). An
  entry for a file already held updates that entry in place, keeping its id, place, star and tags:
  a sheet packed again to the same name. The save flow skips a kept render already held before that.
- The service is the app's, not a request's: each call opens its own session. Writers go one at a
  time, so a route that keeps images in the library (`characters/from-images`) opens the catalog
  session it saves in only after the library has written, having tried the save in one before and
  rolled it back (`_kept_then_saved`).
- `library.json` of earlier versions was imported once (ids, dates and order kept) and is no longer
  read.

### The assets' search

One search answers the assets place, the library, the pickers, the saved searches' counts, ctrl+K and
the agents ([ADR 0017](../adr/0017-one-search-over-the-assets.md)): `AssetsService.search`, `count` and
`counts` (`features/gallery/assets.py`), which the areas beside the gallery ask as
`services/asset_search.py`'s `AssetSearch`.

- **The language** is one table, `KEYS` in `catalog/library_query.py`: each term's name, what it takes,
  how it is read, and what it asks said twice. `GET /assets/search-keys` answers it. A word must be in
  the name, a tag, the prompt or the name of another game the entry came from. `-` in front means not,
  of any term or word; a comma means any of; quotes keep a phrase together. A term said twice widens
  (`kind:still kind:sheet`), but for `tag`, `label`, `size`, `w`, `h`, `bytes`, `from` and `like`, which
  must all hold.

  | terms                                                                            | what they ask                                               |
  | -------------------------------------------------------------------------------- | ----------------------------------------------------------- |
  | `state:` (`review`, `kept`, `dropped`, `all`)                                    | the review state; every one when none is named              |
  | `kind:`, `media:` (`image`, `video`, `audio`)                                    | what it is                                                  |
  | `tag:`, `project:`, `label:`, `set:`, `id:`                                      | its own words (`set:` the frame set a sheet was made from)  |
  | `starred:`, `imported:`, `missing:`, `busy:`, `sung:` (`yes`, `no`)              | its marks                                                   |
  | `pipeline:`, `tab:`, `run:`, `job:`, `seed:42` or `40..60`                       | how it was made                                             |
  | `date:` (`today`, `yesterday`, `week`, a day, `a..b`)                            | when                                                        |
  | `size:` (`square`, `tall`, `wide`, `>=512`), `w:`, `h:`, `bytes:>2mb`            | how large                                                   |
  | `used:` (`catalog`, `board`, `frameset`, `none`), `character:`, `from:`, `like:` | where it is used, whose it is, made from which, alike which |

- **What cannot be read is said.** `Query.problems`, in every answer, has a code, a message, the term as
  typed and where it stands. An unknown key (`tagg:fox`) is still a word to find, and the problem names
  the nearest key; a value its key cannot take (`state:keptt`) finds nothing, never more than was
  asked. `strict=yes` refuses either (400, each problem in `errors`).
- **SQL** is `repository/library_search.py` (`LibrarySearch`). What only another table, file or the
  disk can say (`OUTSIDE`: `missing`, `sung`, `used`, `job`, `from`, `like`, `character`) is asked first,
  for the terms the search has, and handed in as ids (`features/gallery/asset_facts.py`).
- **Words** go through `library_words`, an SQLite FTS5 index of the names, tags and prompts, split into
  every three letters so `walk` is found in `walking`. Triggers keep it (`catalog/db/words.py`), so
  every write is followed in its own transaction; dropping `library_entries`, `library_tags` or `tags`
  drops their triggers, so a migration that rebuilds one runs `words.DROP` before and `words.CREATE`
  after. A word under three letters, or with letters outside ASCII, is looked for row by row.
- **`busy:`** is measured the first time a search asks it of a picture and kept in its column `busy`;
  another file in its place is measured again.
- **A page** is read from where the last one ended (`next`, sent back as `after`), so a render that
  lands meanwhile neither repeats a row nor skips one. `best` puts a word in the name before one in a
  tag before one in the prompt.
- **`counts`** answers `{count, groups: {<group>: {items: [{value, count}], more}}}` for the groups asked
  for. A group leaves its own term out of the search, so the count beside a choice is what choosing it
  finds; tags and marks narrow, so tags are counted within it.
- **Cards.** `/assets.json` answers a card per row (`asset_card.py`), a fifth of the whole one;
  `rows=full` the whole.

### Review state

The gallery and the library are one place, *assets* (assets canvas 2026-10-31,
https://claude.ai/artifact/Yb8yx3ZZhxehEorkVy9zib), so a render waits for review in the same
table it is kept in: `library_entries.state` (`VARCHAR(12)`, `kept` by default, indexed) is
`to_review`, `kept` or `dropped`. Every reader that was the library's (`entries`, `files`,
`search`, `facets`, the pickers, the catalog's links) reads only `kept` unless asked for more.

- A `to_review` or `dropped` row mirrors a render in a project's `images.json`
  (`features/gallery/assets.py`, `AssetsService.sync`): rows are added for renders not yet held (with the
  render's id when it is free; a picture imported from disk is `kept` at once, pointing at the
  render's file), their star and fields follow the render, and a row whose render was deleted goes.
  One past the newest 500 that `images.json` holds stays, and the render is read from it
  (`features/make/filed_renders.py`).
  Tags are never mirrored: a render's tags are its row's alone, so one added
  while the asset was kept stays when it goes back to review.
  It runs when `images.json` has changed since the last read (by its time, size and count), on
  the first read of the assets after that, not in the background.
- Keeping is saving: a row set `kept` is copied into the library the way a save did (the file
  copied into the game's library folder, the auto-tag rules applied, `kept` recorded in the
  activity), and the row becomes its entry, keeping its id. Kept again it changes nothing; set
  back to `to_review` or `dropped` it only changes state (the file stays where it was kept).
  *Remove for good* deletes the row and, for a render, its file, as removing did.

### The game's tags

The game's tags are one vocabulary (tags canvas 2026-10-31, https://claude.ai/artifact/1XifN6anxgxS2YauT41kdS,
board 10; the [game place's tags tab](sections/game.md)), and a tag is a row
([ADR 0005](../adr/0005-tags-one-store-one-facade.md)). What carries one points at it from a join
table of its own kind, with a foreign key that cascades both ways:

| table                                             | columns                                               | what it is                                                                                |
| ------------------------------------------------- | ----------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `tags`                                            | `id` (PK), `name` (`VARCHAR(24)`, unique), `made`     | a tag of the game; `made` is one made by hand (*new tag…*), kept while nothing carries it |
| `library_tags`                                    | `entry_id`, `tag_id` (PK), `ordinal`, `source`        | an asset's tags, a render's among them (its assets row is where they live)                |
| `picture_sides`                                   | `entry_id`, `side` (PK), `take_id`                    | the take chosen for a side of a picture (the picture itself where it faces)               |
| `prompt_tags`                                     | `prompt_id`, `tag_id` (PK), `ordinal`, `source`       | a saved prompt's                                                                          |
| `character_tags`, `background_tags`, `asset_tags` | `<owner>_id`, `tag_id` (PK), `ordinal`, `source`      | the catalog's, which the one `tags(owner_kind, owner_id, tag)` held before                |
| `look_tags` (0030)                                | `look_id`, `tag_id` (PK), `ordinal`, `source`, `role` | a *by look* group's own tag (`look`), the ones it keeps (`kept`), the ones struck         |
| `tag_aliases`                                     | `alias` (PK), `tag_id`                                | an old spelling, kept by a rename or a merge; every write reads it as its tag             |
| `tag_pairs`                                       | `a_id`, `b_id` (PK, `a_id` before `b_id`)             | two look-alike tags marked *not the same*, no longer offered for a merge                  |
| `tag_rules`                                       | `tag_id`                                              | the tag an auto-tag rule puts on                                                          |

- `source` says where a link came from: `hand` (typed), `rule` (an auto-tag rule) or `app` (the
  app's own words: `edited`, `variant`, `variation`, `rotate`, `moves`, `recolour`, a look's
  `look-*`, a sheet's derived tags). An owner carries at most 12 (`marks.MAX_TAGS`), one cap
  everywhere; when it is full, a `rule` or `app` tag is cut and reported, and never pushes out
  one typed.
- `look_id` is a group's `id` in `looks.json`, which keeps only who is in each group, its summary
  and its name. There is no table of groups, so it is no foreign key, and the app forgets a
  group's links when the group goes.
- Rename is one `UPDATE` of `tags.name` plus an alias; merge points the links at the kept tag
  (an item that has both keeps one, in its place) and makes the others aliases; remove deletes the
  row, and the cascades take every link, rule, alias and pair with it. A tag nothing points at,
  and not `made`, goes after a write (`prune`). A tag is never its own alias: renaming back to an
  old spelling forgets that alias.
- `source` is `app` for the app's words, `rule` where a rule puts that tag, `hand` otherwise.
- The catalog document (`dump`/`restore`) keeps its format: `"tags": [{owner_kind, owner_id, tag}]`
  is a view over the three catalog join tables, and a restore resolves the names, so older dumps
  load. The vocabulary tables are not in it: they speak for every store, as the library and the
  prompts do.

One way in. `TagRepository` (`catalog/repository/tags.py`) is the store and the only code that
names a join table: `resolve` cleans a name (`marks.clean_tags`), reads it through the old
spellings and makes a row for a new one, so no caller can forget the aliases; then `set_tags`,
`add_tags`, `remove_tags`, `tags_of`, the search pieces (`has_tag`, `tag_counts`) and the
set-based `rewrite`. A repository that saves an owner with its tags (an asset kept or imported, a
prompt, a catalog item, a restored dump) hands them to it in the same write. Above the
repositories everything goes through `TagService` (`services/tag_service.py`): `tag(owners, set=,
add=, remove=, source=, strict=)` and `tags_of` for every kind of owner, `renders` and
`render_tags` for the renders' rows, `inherit` for a picture made from another, a look group's
tags, the tags tab's vocabulary and its changes, and the readers `words`, `typed`, `one` and
`carried`. `tests/core/test_tag_boundary.py` holds it: only the store imports `Tag` or a link
model, only the store and `TagService` call `clean_tags`, and only the repositories and
`TagService` use `TagRepository` or call a link writer.

- A render's tags are its assets row's alone: the row is made when the render is held, and
  `images.json` carries none. An older one's tags go onto the row once, when it has none.
- A frame set records no tags. A sheet's or an animation's are derived when it is saved: its
  frames' renders' tags as their rows carry them then, the ones most frames share first, then in
  the order first met, at most 12, as the app's.
- An edit's result (an edit, a variant, a variation, a rotation, moves) carries what its picture
  carries by hand or by a rule, then the edit's own words as the app's (`TagService.inherit`). The
  picture is the render (its row), the library entry a kept `ref:` copy came from
  (`references.origin_of`), or for a frame of a set the render the frame was made from. A word
  too long to be a tag (a long character name) is left off rather than cut short, and the edit
  runs.
- Routes: `GET /tags.json`, `POST /tags/{new,rename,merge,remove,apart,suggest}` (the `Tags` tag of
  the API schema).

### Frame sets

Revision 0002 ([ADR 0007](../adr/0007-frame-sets-are-catalog-rows.md)): `frame_sets`, one row per
set of the game (`catalog/db/framesets.py`, `catalog/repository/framesets.py`): `id`, `name` (unique
among the live rows, a partial index `WHERE removed_at IS NULL`), `folder` (from the work root:
`frames/<name>`; a footage folder outside the game keeps its absolute path, with forward slashes,
`stored_paths.py`), `footage` (the source's
id, `''` for the folder the game was opened on), `character_id` (→ characters, set null),
`made_from_set` (→ frame_sets, set null), `made_from_version`, `made_how`, `source_clip_id`,
`source_render_id`, `removed_at`, `created`. A row is never deleted: removing a set stamps it.
`animations`, `assets`, `backgrounds` and `scenes` gain `source_set` and `source_version`,
`characters` `portrait_set` and `portrait_version`, `character_refs` `set_id` and `version` (no
foreign keys). The table is outside `TABLES`: a dump does not carry it, and a restore keeps each
set's character.

The repository reads a row's folder against the folder the file is in (`catalog_root`: the file is
`<work root>/.asset-workbench/catalog.sqlite3`), so a game moved with its folder keeps every link.
The app's side is `set_rows.py` (`SetRows`): the studio records a set it makes, the set lists give a
row to a set found on disk without one, and the set admin renames and removes rows with their
folders. The migration reads the disk once: see the ADR for what it fills and how it guesses a set's
character.

### Lineage

Item history (what each render, library entry and frame set was made from) lives in the same file:
`lineage_items` and `lineage_links` (`catalog/db/lineage.py`, `catalog/repository/lineage.py`).
`asset_workbench/lineage.py` keeps the interface the makers call (`lineage.default(folder).record(...)`) and
opens a write session per record, outside any request's catalog session; a catalog that cannot be
written reads to them as an `OSError`, so the item stands without its link. `LineageService` walks
from the item instead of loading every link. The `lineage.json` of earlier versions is no longer read
(its import went on 2026-10-24, after it had run on every home).

- An item is one row per `(kind, project, item_id)`, unique; `project` is the game's id, `''` for a
  library entry (as in its key `kind|project|id`, and its ref `{kind, project, id}`, `lineage.Ref`). A frame set's `item_id` is its row's id (its name for an
  item recorded before revision 0002 that matched no set); `/lineage.json` takes and answers a set by its name as it is now. It keeps the snapshot the history shows once the item is gone:
  label, prompt, seed, workflow, media, file, the thumbnail's name, and `at`, when it first took part.
  A newer description wins field by field; a field it lacks keeps its old value.
- A link is child, parent, role, op, at, count, detail; the same child, parent and role is one link, so
  recording it again replaces it. Both ends cascade on delete; `parent_id` is indexed for the walk down.
- Not stored: an item's `origin` (it is its newest links, read back by `origin`) and the parents'
  snapshots inside it (the parent rows hold them). The thumbnails stay files in `lineage-thumbs/`,
  named by content.
- `walk(ref, way, depth)` answers `{nodes, edges}` as `Lineage.graph()` has them, one query a step,
  so `LineageService._walk` reads either.
- Outside `TABLES`, like the library: a catalog restore never rewrites history.

#### A game's id

A link names a game by its id, never its folder, so a game moved to another folder, drive or machine
(Windows or Linux) keeps its history. The id is kept in the game, in its work root's
`.asset-workbench/game.json` (`{"id": ...}`, `game_ids.py`), written once (atomically) the first time
a link needs it: a listed game takes its entry's id in `projects.json`, any other (one opened from the
command line) a new one. A folder that is not there gets no id; its ref keeps the path.

- Back from an id to a folder (a node's state, a set's name, the page opening the item) goes through
  the games the server knows (`Registry.games`: the listed ones and the open ones, `lineage.game_folders`).
  `/lineage.json` and `/lineage/file` still answer `project` as the game's folder where it is now
  (null for a game no longer known, shown from its snapshot) and take a folder or a game's id; an id
  no known game has is refused, `lineage.game_missing`.
- Links written before ids name the folder (`project` holds a path: a `/` or `\` in it). Every read or
  write of a catalog's history first names each such folder that is a known game's, or the catalog's
  own game's, by that game's id (`lineage.upgrade`): compared as the same folder on this system, or
  the same path with either slash. An item named both ways becomes one, its links merged. A folder no
  known game has stays as it is, read as before, tried again on the next read. The keys a game's kept
  recolour looks hold (`recolours.json` `family`) are upgraded the same way on read and written back
  on the next write. Each game's catalog and the home's are upgraded alike.
- The library (`project_path`, `provenance.project_path`) and the prompt pairings
  (`prompt_outputs.project`) name a game by its id too (`game_keys.py`). A row written before holds
  the folder: `game_keys.upgrade` (the history's upgrade, then one query per table for the values
  with a `/` or `\`) names each such folder that is a known game's, or the catalog's own game's, by
  its id, as above, as the assets are read and before a set is renamed. A pairing held both ways is
  kept once. Until then, and for a folder no known game has, every reader matches a game by its id
  and by its folder alike. Reading back, the catalog's own game's id is its work root before any
  other game's, so a copied game (one id in two folders) reads its own rows as its own.

### Sheets and scenes

`animations` gains `sheet_ref` and `anim_ref` (`VARCHAR(40)`, nullable). `scenes` (check
`one_owner`, unique per owner and name, cascading with its owner), `scene_layers` (cascading with
the scene, `animation_id` set null when the slot goes) and `scene_cues` (cascading with the
scene), in `catalog/db/scene.py`. All three are in `TABLES`, so a dump carries them.

### A slot's animation, a prompt's lyrics

0014: `animations` gains `anim_name` (`VARCHAR(64)`, nullable), the name of one of the animations
saved on the slot's sheet (`sheet_ref`); none plays the whole sheet. 0015: `saved_prompts` gains
`lyrics` (`VARCHAR(8000)`, nullable), a song prompt's words kept beside its text.

### Levels, gone

`backgrounds` gains `scroll` (`FLOAT`, nullable). The table `levels` came with it and went in 0008
([ADR 0016](../adr/0016-levels-in-an-app-of-their-own.md)). Before it is dropped every saved level is
written into `levels-kept.json` beside the catalog (`levels-kept-2.json` when that name is taken by
something else): the area's name and every column, `doc` as the JSON it is. The downgrade makes the
table again, empty. A dump from before still restores: its `levels` are read by nothing.

### The story

`acts`, `quests` (cascading with the act; `kind` checked), `quest_steps` (cascading with the quest;
`area_id` set null with the area; `staging` and `state` checked), `quest_step_who` (a two-column
key, cascading with the step and the character) and `quest_relations` (unique per `from_id`,
`to_id`), `dialogs` (one per step, `step_id` unique, cascading with it) and `dialog_lines`
(cascading with the dialog; `kind` checked among say, state, choice, label, jump, end;
`speaker_id` set null with the character; `gives` a JSON list; `map_x`/`map_y` the block's
place on the flow), in `catalog/db/story.py` and `repository/story.py` (a mixin of
`CatalogRepository`); all in `TABLES`, so a dump carries them. A line's fields are read from
one row of text by `features/catalog/dialog_script.py` before the repository sees them.

### Character sounds

`character_sounds`, in `catalog/db/character.py`; see Character sound above.

### Ties between characters

`character_relations` (unique `from_id`, `to_id`; both cascading with the character; `to_id`
indexed; checks `kind` and `two_ends`), in `catalog/db/character.py` and
`repository/relations.py`; in `TABLES`. See Relationships above.

### What was made from a saved prompt

`prompt_outputs` (`catalog/db/prompts.py`, `catalog/repository/prompt_outputs.py`) pairs a saved
prompt with each thing made from it: a render of one of the game's projects (a picture, a clip or a
track; `kind` `render`, `project` its game's id, `item_id` the render's id) or a library entry
kept from one (`kind` `library`, `project` ''). Unique per prompt and output
(`ux_prompt_outputs_pair`); looked up by output (`ix_prompt_outputs_item`). Beside the library and
outside `TABLES`, like it: a catalog dump or restore leaves the pairings alone. `project` is answered
(`/prompt-library/outputs`) as the game's folder where it is now; a pairing recorded before ids holds
the folder and is named by the id as [a game's id](#a-games-id) says. A row keeps:

| Column    | Holds                                                                                                     |
| --------- | --------------------------------------------------------------------------------------------------------- |
| `media`   | image, video or audio, as the render said                                                                 |
| `text`    | the words of the batch row that made it, before a character's or a palette's: an edited prompt keeps them |
| `exact`   | whether those words were the saved prompt's own then, case and spacing folded                             |
| `link`    | `library`: the row came from the prompt (`from_library`); `text`: the row's words were the prompt's       |
| `source`  | `render`, `more`, `edit`, `variant`, or `kept` for an entry kept from a paired render                     |
| `made_at` | when it was paired                                                                                        |

Written by `prompt_outputs.py` (the app's base) as a render ends (`RenderJobs.run`), never by the
page: a row with a `from_library` that still names a saved prompt is paired with it, any other row
whose words fold to a saved prompt's `key` with that one, and a row of free words with nothing. An
edit (a pipeline edit, a variant, make moves) has no row and is paired by its instruction's words
alone; *more like this* takes the pairings of the render it is more of. Keeping a paired render in
the library (`LibraryRepository.add`, or a review row set to kept) pairs the entry too. The prompt
removed takes its pairings (`ON DELETE CASCADE`, and `PromptRepository.remove`); a render deleted
(`GenerateStage.delete`) or a library entry removed (`LibraryRepository.remove`) takes its own. A
render that only drops out of the newest renders keeps them. Nothing is backfilled: renders made
before `prompt_outputs` name no saved prompt, only their prompt number in a batch long since changed.

### A character's gallery

`character_refs` gains `role` (`VARCHAR(16)`, default `reference`) and `caption` (`VARCHAR(120)`,
default empty). In `TABLES`, so a dump carries them; a dump without them reads as references.

### Items and variations

`item_slots` (the game's slots, seeded with seven) and `character_items` (what a character holds,
keyed by character and slot, both `ON DELETE CASCADE`) are in `catalog/db/items.py`; an asset's
`grip_x`, `grip_y`, `slot_id`, `usually` and `layer` say how it is usually held, and a character's
`variation_label` names it among its family. A new catalog is seeded with Weapon, Accessory and
Outfit under Item, and the seven slots. What they mean is [Variations and items](#variations-and-items).

### Coverage and gaps

`catalog/coverage.py` works on the plain data `CatalogRepository.load()` returns, so the
rules are tested without a file.

- **required slots**: the template's types, plus added, minus removed, times the
  character's direction names.
- **coverage**: a row per base (a character that is no variation) and a cell per animation type
  it requires or has rows for; `done / total` slots and the percentage. Each row carries its
  `variation_label` and its variations (`variations`, by name) as sub-rows: a type a variation
  owns (it has rows of it, or only it requires it) is its own cell, counted in its own
  `done / total`; a type it follows is the base's cell marked `follows`, counting nothing; a type
  the base requires and it does not need is a cell marked `not_needed` (no slots, counting
  nothing). A sub-row also says how many types are `own`, `follows` and `not_needed`. A base's
  `done / total` leaves its variations out.
- **gaps(scope)**: every required slot, background and asset not approved, ordered must
  before nice, then by status (missing first), then by owner and animation order. `scope` is
  `project` (the whole catalog; the name is kept from when it was a project's),
  `character:<id>`, `area:<id>` or `assets`. A variation's own slots are items of kind `slot`
  whose owner is its full name and whose `variation_of` is the base, in the base's scope too; a
  type it follows or does not need owes nothing.

## Routes

Verb-noun, bodies are pydantic models, failures are `KeyError` (404), `ValueError` (400),
`FileExistsError` (409), `CatalogUnreadable` (409), answered in the one error shape,
`{"code", "message", "params", "errors"}` (`docs/spec/errors.md`). A save
with an `id` updates and keeps every field the body leaves out; without one it creates.

The routes, their bodies and answers are the API schema's `Catalog` and `Story` tags
([`schemas/workbench-api`](../../schemas/workbench-api/README.md)), and its tests run the real app
through them. `/catalog/animations/save` takes `directions` to set a whole cell at once.

### Export

*Game assets* (coverage tab, export ▾ → game assets…) are the other export: every animation whose
source is a frame set, at the chosen statuses, becomes a sheet in the game's folder. The id of a
sheet is `pattern` (default `{character}/{variation}/{animation}_{direction}`) with each token
slugged, and is also its path. `{character}` is the base's name, for a variation too; `{variation}`
is a variation's name, or for the base its `variation_label` or `base`, and is empty for a
character with no variations, so a lone character's id is `moss_imp/idle` as before. A slug is
ASCII (`workbench_export.slug`): accents come off (`Liška` is `liska`), Cyrillic and Greek are spelled
out, and a name in another script ends in a mark made from the whole of it, so two never share an id.
Until 2026-12-25 such letters were dropped (`li_ka`). A name that had any is exported under its new id
once, as new files; the old files and their entries in `assets.json` stay, since an export deletes
nothing in a game, and are the person's to remove once the game loads the new ones.
`variations` is `each` (default: every base and every variation) or `base_only`. A type a
variation follows is written only when `write_followed` is on (a copy of the base's sheet under
the variation's folder, its row `follows`, its `animation_id` `<base slot>:<variation id>`); else
the base's row names the variation in `followed_by` and the manifest points the variation at the
base's sheet. A type it does not need is never written. `features/catalog/exports/game.py` plans (`POST /catalog/export/game/plan`, writes nothing)
and writes (`POST /catalog/export/game`): each sheet is packed with `PackStage(...).save(force=True)`
into a temporary folder under its own name, with `.tres` (Godot) or `.png.meta` (Unity), then written
through workbench-export's `GameFolder` (a `.workbench.json` ledger at the folder's root): a file
with the same bytes is not written again, and one changed in the folder since (or never written by
the workbench) stops the export (`conflicts: ask`), is left (`keep`) or is written over (`replace`).
Into the open Godot game's art folder (made when it is missing), each `.tres` names its png by
`res://` path, as the Godot tab's sync writes it (`godot_sync.sheet_path_for`, ADR 0006). A Unity
`.meta`'s GUIDs come from the sheet's path under the game folder, so same-named sheets differ.
`assets.json` is merged after (owner → animation → direction → entry; direction is `default` when
the cell has none). A base with variations keeps its animations under its name as before, plus
`base` (its label's slug) and `variations`: by label, each with its `portrait` (a library entry id),
`own` (animation → direction → entry) and `follows` (the base's entries it uses). Rows are held back, not dropped: height drift over 10% of the character's
standing height (or the set's median) when its type loops, an id another row has. A gone set or an empty one cannot be
ticked.

**Sounds** go along when the body says `sounds` (off unless asked; the export's dialog asks unless the game says no).
`features/catalog/exports/sounds.py` plans and packs what `sounds_found.py` finds, and they are written in the same
`GameFolder` write as the sheets, so a file changed in the game stops both. Only what is in use goes:
what a character makes (`character_sounds`), the used takes of nobody's sounds and the picked takes of
spoken lines; `to_pick` counts the `sounds` and the `lines` that have takes and use none.

| In the game's folder                              | What it is                                               |
| ------------------------------------------------- | -------------------------------------------------------- |
| `sounds/characters/fox/jump_1.wav`, `jump_2.wav`  | the takes on one animation, numbered even when it is one |
| `sounds/characters/fox/jump.tres`                 | Godot's file of them, which the game loads               |
| `sounds/characters/fox/walk_at_6...`              | takes of `walk` that start on another frame than its first ones |
| `sounds/characters/fox/fire/jump...`              | a variation's own; the base has no folder of its own here |
| `sounds/game/door_creak...`                       | nobody's                                                 |
| `voices/lines/fox/greet...`                       | a character's line outside dialogs, by its name; a variation's in `fox/fire/` |
| `voices/dialogs/at_the_gate/9f3e77a1...`          | a dialog's line, by its id in the script; a second dialog of that name has its id behind it |
| `sounds.json`                                     | which sound is on which action, from which frame, and which recording is which line ([export-model](../../libs/export-model/README.md#a-sound)) |

Unity and `plain` have no file of their own for a sound: the takes and `sounds.json` are all. A wav,
ogg or mp3 is copied and any other track goes as a wav. A sound one of whose takes was made to loop
is a loop, and its wavs get loop points as they are written; a file in the assets is never changed.
All takes of a sound play at the `gain_db` of its first. `sounds.json` is kept as the catalog is: a
sound of the characters exported that the catalog has no more is taken off it (left on, a sound moved
to another frame would play twice), one not ticked stays as it was written, and so do the variations
when only the bases are exported. The files stay, as an export deletes nothing in a game.

A sound is held back when all its files are gone (`sound_gone`) or its id is another's. It goes with
a word (`warnings`) when it starts past the end of its animation, was made from what is not asked
for any more, or lacks some of its takes. Its licence holds nothing back.

A line whose words, direction or voice changed since it was recorded (`stale`) is not ticked, as the
game would say what the script does not; the person can tick it, and `sounds.json` then has the
words that are heard. A dialog goes whole, a variation's lines in it too when only the bases are
exported, with its lines in the script's order and who says each. A line nothing is picked of is not
in it. The Godot tab's sync writes them too, unless `sounds` is false in the game's kept
`export.game` preference, and `export_game` when it is asked to. Game › licences lists
them ([game](sections/game.md)). Not written yet: music.

Markdown, grouped by character, is the hand-off to an artist:

```markdown
# Hand-off: fox-quest

## Moss Imp (enemy, 4 directions)

| Asset  | Direction | Status  | Priority | Notes      |
| ------ | --------- | ------- | -------- | ---------- |
| attack | all 4     | missing | must     | club swing |
```

Only gaps are exported unless `include=all`. Slots of one animation sharing a status and
priority fold into one line ("left, right", or "all 4"). CSV has one row per slot with the
same columns plus the owner.

## The page

The catalog is a place in the rail (an item of `lib/nav.json`, `#/catalog/<tab>`). Its row (`nav.cat-nav`, the
stepper's height) holds the catalog's tabs (`CatalogTabs`, with counts and a "to do" chip that opens Gaps). The
history bar and the waiting-renders note belong to generate and compose and are not drawn there; anything that
jumps to a step opens that place. A link from 4.x (`#/projects/<id>/catalog/<tab>`) opens the place.

Every row in the matrix is 68px and every cell 48px with its direction squares always drawn; every form
control is on the control scale (`--control-md`, 34px) with its label above, or on its left in a
`FormRows` form (a character's, an area's); directions read in compass order (clockwise from up) everywhere.

The page's modules are `stages/catalog/`, and each says its own job in the comment it opens with:
`state.ts` holds the data and the tab, `catalog.tsx` the page under the row, and the rest are a tab,
a drawer or a view each, its rules in a `*_model.ts` beside it. They do not import `panels/`; the
layer test enforces it.

`shared/catalog_status.tsx` holds the statuses, `StatusTag` and `DirectionSquares`. Controls are
the shared ones (`SelectBox`, `NumberField`, `TextField`, `Switch`, `TagEditor`, `.fseg`,
`.fchip`, the dialog); see [`component-catalog.md`](component-catalog.md).

## Tests

- `tests/catalog/test_catalog.py`: the file and its migrations (from empty, twice, the model against
  the migration, foreign keys, a file that is not a database, a file from a newer app), what a
  character requires, cells and percentages, deletes and cascades, backgrounds, assets,
  gaps, the hand-off, links, dump and restore.
- `tests/catalog/test_tag_schema.py`: rename one row, merge and remove cascading, a full owner
  keeping what was typed; `tests/gallery/test_tag_rows.py` (an import, a copy, a rule read old
  spellings), `tests/gallery/test_tag_service.py` (every owner through `TagService`, look groups'
  rows, a picture made from another inheriting), `tests/make/test_frame_edit.py` (an edit, a
  rotation, moves, a `ref:` and a frame keep their picture's tags), `tests/core/test_tag_boundary.py`.
- `tests/catalog/test_character_relations.py`: ties made, changed, turned round and removed; one
  per ordered pair and a tie both ways holding its reverse; a self-tie, an unknown kind, a long
  label refused; gone with either character and counted before; carried by a dump.
- `tests/catalog/test_character_gallery.py`: roles and captions, the board
  tools given references only, `refs/update`; `tests/make/test_character_generate.py` (promotional
  art never sent); `tests/e2e/catalog/test_catalog_gallery.py` (the view, several at once).
- `tests/catalog/test_variations.py`: the seeded slots and item types, making a
  variation and its refusals, a family's shared fields, labels and full names, removal leaving
  variations unlinked, an item's usual how and layer, an outfit refused attached, one item per
  slot, own / follows / not needed in coverage and gaps, the export's names, rows and manifest,
  the routes and the `give_item` tool; `tests/make/test_frame_edit.py` (an edit's `portrait_of`).
- `tests/catalog/test_catalog_routes.py`: every route over HTTP, the one error shape, working with no
  project open and the same data from two projects, frame-set links across projects, the
  thumbnail route refusing an unknown folder, an unreadable file.
- `tests/e2e/catalog/test_catalog_page.py`: the rail place (also with no project open), adding a character and editing a cell, one
  direction by itself, a removed requirement kept as extra, the gap list, the hand-off
  download, presets and the backgrounds grid, an asset with an animation, Setup, a missing
  link, persistence across a reload in the home file.
- `schemas/workbench-api/tests/test_schema.py`: the schema has the routes, parameters and bodies
  the app has, and real answers fit it.

## Not built

Moving a status automatically when something is built, a history of the files behind a slot
(only the status is kept), and import from a spreadsheet.
