# ADR 0005: a tag is a row; one store per tag, one way in

- **Status:** accepted (2026-11-18)
- **Deciders:** ppincak
- **Touches:** `apps/asset-workbench` (`catalog/db/shared.py`, `catalog/repository/tags.py`,
  `library.py`, `prompts.py`, `catalog.py`, revisions 0029 and 0030, `services/tag_service.py`
  new, `gallery.py`, `features/make/generate_stage.py`, `features/make/render_jobs.py`,
  `features/gallery/looks.py`, `features/gallery/assets.py`, `features/frames/build_flow.py`,
  `features/gallery/tags.py` gone), `schemas/workbench-api` (an edit's `tags`)
- **Related:** `docs/spec/catalog.md` (*The game's tags*), `docs/spec/sections/game.md` (the tags
  tab), `docs/spec/sections/assets.md`, `docs/spec/sections/build.md`,
  `tests/core/test_tag_boundary.py`

## Context

A tag was a loose `VARCHAR(24)` string copied into seven stores: the catalog's polymorphic
`tags(owner_kind, owner_id, tag)`, `library_tags`, `prompt_tags`, the renders' `images.json`,
`looks.json`, frozen copies in `frameset.json`, and the vocabulary tables that named it
(`tag_aliases`, `game_tags`, `tag_pairs`, `tag_rules`). Each path that wrote one cleaned it its
own way, or not at all. That one shape caused every tagging bug found:

- an edit kept only what the page sent and skipped cleaning, so it dropped its picture's tags and
  kept `Snow Fox Noble` as typed;
- old spellings were skipped on an import, a rule, a copy to another game and a sheet;
- a sheet's frames kept a frozen copy nobody rewrote, so a renamed or removed tag came back;
- a tag added while an asset was kept was lost when it went back to review (the render's stale
  `images.json` tags were mirrored over the row), and a look's `tags` and `struck` were not
  rewritten, so a removed tag came back on the next retag;
- removing an area left its backgrounds' tags behind (no foreign key to cascade);
- the caps disagreed: 12 in general, 8 for an edit.

Adding another `aliases=` argument to each path would fix today's paths and not the next one.

## Decision

1. **A tag is a row** (revision 0029): `tags(id, name UNIQUE, made)`. Everything that carries
   one points at it from a join table of its own kind (`library_tags`, `prompt_tags`,
   `character_tags`, `background_tags`, `asset_tags`, and `look_tags` in revision 0030) with a
   foreign key that cascades, an `ordinal` and a `source`: `hand` (typed), `rule` (an auto-tag
   rule) or `app` (the app's own words). The rules, old spellings and pairs point at it too.
   `game_tags` becomes `tags.made`. Rename is one row; merge repoints the links; remove deletes
   the row and the cascades do the rest.
2. **One store per kind of tag.**
   - A render's tags are its assets row's alone. The row is made when the render is held, and
     `images.json` carries none; an older one's go onto the row once.
   - A frame set records none. A sheet's or an animation's are derived when it is saved from its
     frames' renders' rows: the ones most frames share first, then first seen, at most 12, as
     `app`.
   - A *by look* group's own tag, kept tags and struck tags are `look_tags` rows; `looks.json`
     keeps only who is in each group, its summary, name and id.
   - An edit's result (an edit, a variant, a variation, a rotation, moves) carries its picture's
     `hand` and `rule` tags, then the edit's own words as `app`, decided on the server; the page
     sends only the words.
3. **One cap.** An owner carries at most 12 (`marks.MAX_TAGS`). When it is full, a `rule` or
   `app` tag is cut and the cut reported; it never pushes out a `hand` one.
4. **One way in.** `TagRepository` is the store: the only code that names a join table, and the
   one place a name is cleaned and read through the old spellings (`resolve`). Above the
   repositories, everything goes through `TagService` (`services/tag_service.py`): `tag`,
   `tags_of`, `renders`, `inherit`, the look groups' tags, the tags tab's vocabulary and its
   changes, and the readers `words`, `typed`, `one`, `carried`.
5. **A test holds it.** `tests/core/test_tag_boundary.py` reads every module with `ast`: only
   the store imports `Tag` or a link model, only the store and `TagService` call `clean_tags`
   or `apply_marks`, and only the repositories and `TagService` use `TagRepository` or call a
   link writer. It has no allowlist.

## How it works with the rest

- The API answers tags as name arrays, as before: the page did not change. `source` is not
  exposed yet.
- The catalog document (`dump`/`restore`) keeps its format: its `tags` are a view over the
  catalog's join tables, and a restore resolves the names.
- Revision 0029 cleans every old name, reads an old spelling as its tag and rebuilds only the tag
  tables, never `library_entries` or `saved_prompts`, whose rebuild would cascade their tags away.
  An older `images.json` or `looks.json` gives its tags to the catalog once, when read.

## Costs

- Every downgrade loses something: 0029's loses `source`, 0030's the look groups' tags.
- A look group's links point at an id in a file, so they are no foreign key; the app forgets
  them when a group goes.
- A render's tags need its catalog: a render held while the catalog cannot be written to waits
  for the assets' next sync for its row, its tags kept in memory meanwhile.
