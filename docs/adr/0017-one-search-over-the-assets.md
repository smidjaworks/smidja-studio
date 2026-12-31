# ADR 0017: One search over the assets, in the database

- **Status:** accepted (2026-12-31)
- **Deciders:** ppincak
- **Touches:** `apps/asset-workbench` (the catalog, the assets place, the board's tools, ctrl+K, the saved
  searches), `schemas/workbench-api`
- **Related:** [the assets' search](../spec/catalog.md#the-assets-search), [errors](../spec/errors.md); the
  analysis and design, https://claude.ai/artifact/UswereSzH21W2Asug8CHq7

## Context

The assets are rows of the game's own SQLite catalog, and there were two searches over them. The
library's knew some of the terms; the assets place's knew the rest, and a term one of them did not
know was ignored there without a word (`used:none` on `/library.json` answered everything). A mistyped
term was a word nobody had written, so the answer was an empty list that looked like no assets.

In a game of 4,600 assets it was also slow. The library was read whole, 4.3 MB, to pick one picture.
Every word was looked for in every prompt. Whether a file is gone was asked of the disk for every
asset at each count. A page was found by counting past the earlier ones, so a render landing between
two pages repeated a row.

## Decision

1. **One search**, `AssetsService`'s, for everyone who asks: the place, the library, the pickers, the
   saved searches, ctrl+K and the agents. `/library.json` is that search within the kept ones.
2. **The language is one table** (`library_query.KEYS`). Every term takes `-` for not and a comma for any
   of. The API describes it (`/assets/search-keys`), so nobody keeps a list of their own.
3. **A search says what it could not read.** An unknown key stays a word, with the nearest key named; a
   value a key cannot take finds nothing. A caller that would rather be refused asks `strict`.
4. **SQLite finds the words**, by an FTS5 index of three-letter pieces that triggers keep. It is part of
   the catalog's file, so it is copied, backed up and rolled back with it. No search server, no second
   file, no index the app has to remember to update.
5. **Pages go by where the last ended**, not by number, and a list is answered as cards.
6. **What the disk knows is not a column.** Missing files are remembered for a moment, since a column
   would be wrong as soon as someone moved a file. A busy background is a column: it is true of the
   picture for as long as the file is that file.

## Consequences

- A search that was wrong shows as wrong. Text saved from before that has a value its key never took now
  finds nothing where it found whatever held those letters.
- `library_words` belongs to no entity, so alembic's comparison passes over it, and a migration that
  rebuilds a table it follows has to make its triggers again (`words.CREATE`).
- The three-letter pieces cost space: the index is about as large as the prompts themselves.
- The upgrade fills the index once, about three seconds on 4,600 assets.
- The saved prompts keep a parser of their own for now ([next steps](../next-steps.md)).

## Rejected

- **A JSON file, or a separate search database.** The rows are in SQLite already; a second copy would
  have to be kept in step with it.
- **Two routes, a listing and a search** (the design's 1A). They answer the same rows, and the difference
  between them was the fault being mended.
- **Refusing every search that cannot be read whole.** A person types a term a letter at a time; the box
  can only mark it if the answer still comes.
