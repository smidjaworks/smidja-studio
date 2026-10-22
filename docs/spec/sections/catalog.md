# Catalog (the page)

The data model, entities and migrations are in [`../catalog.md`](../catalog.md). This is the
page on top of it.

## Purpose
What the game needs, and what is done about it: assets, characters, backgrounds, coverage and
gaps, with a drawer to edit an item or a cell. One global `catalog.sqlite3` in the home folder,
a place in the rail (global since v6.0).

## What the person sees
Tabs with counts in a row above the body: assets, characters, backgrounds, coverage, gaps.
Item and cell drawers. Characters hold references (a portrait, made from the make-character
menu and dialog). Game export builds the engine files for what the catalog holds.

## State
SQLite via sqlmodel; a changed entity needs a new alembic revision (a test fails otherwise).
The page's data and tab are held by `useCatalog` (`stages/catalog/state.js`) in the app,
because the row above shows the tabs.

## Routes
`web/routes/catalog.py`; the contract is in `apps/asset-workbench-api/schema/paths/`.

## Code map
- `static/stages/catalog/` (`catalog.js` body; one file per tab, drawers, `tag_rules.js`,
  `game_export.js`)
- `catalog/` (`db/`, `repository/`, `coverage.py`, `export.py`, `vocab.py`),
  `services/catalog_database.py`, `services/catalog_links.py`, `services/character_use.py`

## Decisions and open
- Catalog redesign canvas drawn, nothing picked.
- Game-asset boards 3 (palette, style, pixel art) and 4 (tiles, scene, expressions, 9-slice)
  are designed and unbuilt.
