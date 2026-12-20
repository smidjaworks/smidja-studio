# ADR 0009: a window per game; every request names its game

- **Status:** accepted (2026-12-19; the open questions answered as advised, below)
- **Deciders:** ppincak
- **Touches:** `apps/asset-workbench` (the server's notion of the open game, a new middleware, the
  page's addresses, the game tabs), `apps/desktop-shell` (a window per game and a games window),
  `apps/workbench-mcp` (a game to relay to), `schemas/workbench-api` (the prefix, a new code)
- **Related:** [ADR 0008](0008-desktop-window-wails-shell.md) (the window, its messages; this record
  changes its "one window" parts and nothing else), [shell](../spec/sections/shell.md),
  [sync](../spec/sync.md), [mcp](../spec/mcp.md); boards `w1`, `w2` and the note `oklist` on the
  "TODO canvas 2026-12-19" (approved 2026-12-19, items 10 and 11); the earlier canvas "Window per
  game" (2026-12-18), row W

## Context

The server has one open game for every window. `Registry.active_id` (`services/registry.py`) is
the game, and a request reaches it through `request_studio` (`web/deps.py`), which reads
`registry.active()`. `get_studio`, the catalog's file (`GameDatabase(active_folder)` in
`server.py`), lineage (`lineage.use_games(active_folder)`), the known folders, the preferences and
a dozen routes all follow it. Opening a game in one tab moves every tab and window there.

Two windows on two games are already possible (two browser tabs, *Open in browser* beside the
window) and already a hazard. Since `web/same_game.py`, the page names the game it shows in an
`X-Game` header on every changing request, and the server refuses one naming another game than
the open one (409 `project.changed`); the page then shows whatever is open (`lib/api.ts`,
`onGameChanged`). Reads are not checked, so a window can show another game's pictures until its
next write. The open games are tabs under the title bar (`app/project_tabs.tsx`).

The approved design (`w1`, `w2`) is a window per game, as IntelliJ and VS Code have: no game
tabs, the game's name and its menu (*rename…*, *sources…*, the other games, *open a folder…*,
*start from frames or video…*, *all games…*) in the title bar, and a games window whose cards
*show its window* for a game open in one and *open in a new window* for the rest. Two windows on
two games then must both work, reads included, so the server cannot keep one open game.

What a request reaches today without a header: every `<img src>` the page shows (`/library/thumb/…`,
`/generate/thumb/…`, `/sheet/thumb`, `/lineage/thumb/…`, mostly addresses the server wrote into its
answers), both `EventSource`s (`/sync/stream`, `/audit/stream`), download links and `<a href>`s.
About 140 `GET` and 270 changing routes live under `features/`.

## Decision

### Every request names its game: a path prefix

A request for a game is `/games/<id>/<route>`. One ASGI middleware (`web/game_scope.py`, in the
place of `web/same_game.py`) reads the prefix, finds the game's studio in the registry (opening it
when it is listed but not open, `project.missing` or `project.folder_gone` otherwise), puts it on
the request's state and strips the prefix from the path before routing. Routes keep their paths
and their code; `request_studio` reads the request's state instead of `registry.active()`.

The page itself is served at `/games/<id>/`, its places stay in the hash
(`/games/<id>/#/board`), so a reload, a second window and the address bar all say the game. `/`
with no game is the games page.

Routes that belong to no game stay unprefixed and are listed once beside the middleware:
`/health`, `/busy`, `/quit`, `/projects*` (the list, add, remove, rename), `/settings*`,
`/features*`, the providers and connections, `/checks*`, `/audit*`, the guide and the static
files. A game route reached without a prefix answers for the last opened game while the
migration runs (today's behaviour, so the MCP relay, scripts and the tests go on working), and is
refused at its end: 409 `game.unnamed`.

Why the path and not the others:

- **A header** (`X-Game`, which exists) cannot be put on an `<img src>`, an `EventSource`, a
  download or a link, which is why it is sent on changing requests only. It would need a second
  way for those, and a forgotten one reads the wrong game silently.
- **A query** (`?game=`) reaches everything, but every address the page or the server builds must
  merge it into its own query, and nothing shows when one forgets.
- **The path** reaches everything the browser fetches, the address says the game, and the page
  builds it in one place: `lib/api.ts` puts its game's base before every game route (fetch,
  `EventSource`, image and download addresses), and the server writes the addresses in its
  answers through one helper that takes the request's prefix. A game route asked for without it
  is refused, and a test refuses a game route's literal address outside the helper. The schema
  names the prefix once rather than repeating 410 paths.

The cost is that the two reads of another game's library (`GET /games/{game_id}/library.json`,
`…/library/thumb/{entry_id}`, `…/prompts.json` in `features/core/routes/games.py`) share the
prefix's words: they become that game's own routes under its prefix, which already answer the
same thing, and `games.py` keeps only the copies.

### What moves on the server

- `Registry` keeps every open studio and no active one: `active_id` and the `active` answer of
  `/projects.json` go, `/projects/open` opens without moving anyone, and a new
  `/projects/close` lets a game go when its last window closes. `bootstrap` (a folder on the
  command line, id `cli`) stays a game like the others.
- The request's studio replaces `registry.active()` in `web/deps.py`, `server.py`
  (`active_folder` for the catalog's file and lineage, the size backfill),
  `web/app.py` (`open_project`, the game the audit trail records), `features/core/routes/preferences.py`
  (the game's half of the preferences), `features/catalog/routes/levels.py`,
  `features/frames/routes/framesets.py`, `features/catalog/catalog_links.py` (which game sorts
  first), `features/gallery/lineage_service.py` and `Registry.known()` (the open game's folders).
  `GameDatabase` and lineage are asked with the folder, not a callable that reads the open game.
- The sync bus (`workbench_sync`, `features/core/routes/sync.py`) is one for the server: its
  events name their game and `/sync/stream` under a game's prefix tells only that game's.
  `/audit/stream` stays every game's.
- What already holds per game stays: each studio's render and recipes lines (`bind_lines`), its
  boards, tabs and open set. `Registry.busy()` already asks every open game.
- `SameGame`, `X-Game`, `project.changed`, `onGameChanged` and `movingGame` go: a window can no
  longer be moved by another.

### The windows (`apps/desktop-shell`)

One process, one server, one window per open game and one games window, all `WebviewWindow`s of
the same Wails application, sharing WebView2's data folder.

- **The games window** (`w2`) loads `/`: *your games* as cards, each with its counts and what is
  running; *show its window* for a game with a window, *open in a new window* for the rest;
  *start a new game*. It is today's landing page, which grows those two buttons.
- **A game's window** (`w1`) loads `/games/<id>/`. Its title bar carries the game's name and
  menu in place of the tabs row. *Other games* in that menu, and a card in the games window, post
  `game:open:<id>`; the shell shows that game's window when it has one and makes one otherwise.
  *All games…* posts `game:games`, which shows the games window.
- The shell keeps which window shows which game (a new `internal/windows`, plain Go with tests,
  as the other `internal/` packages are). A second start of the exe shows the window last in
  front. Each window keeps its own place (`internal/placement`, by game). The messages of
  ADR 0008 are heard per window: `unsaved:` counts for the window that sent it, `pick:` answers
  the window that asked, `window:` acts on the window that sent it; `theme:` paints all of them.
- Closing a game's window closes that window and posts `/projects/close` when nothing of the game
  is running; a game whose renders or recipes run stays open in the server until they end, and
  its card says so. Quitting from the tray asks once for every window's unsaved work and
  `/busy`, as today.

### What a plain browser gets

The same pages in tabs: `/` is the games page, a game is `/games/<id>/` in a tab of its own, and
two tabs on two games both work, reads and writes, which they do not today. The browser has no
games window and no title-bar menu of the shell's: the page's own title bar menu offers *other
games*, which open in a new tab (or this one; an open question below).

## Migration, in order

Each step is a branch of its own, green before the next, and the app works after every one.

1. **The prefix on the server.** `web/game_scope.py` reads `/games/<id>/` and sets the request's
   studio; `request_studio` takes it, falling back to `registry.active()` without one. Nothing
   in the page changes. Tests: a prefixed and an unprefixed read and write, two games in turn.
   *Done 2026-12-19 (branch `game-prefix`); `games.py`'s three reads went, and the page's
   copy-from-another-game reads that game's own routes under its prefix.*
2. **Off `registry.active()`.** Every reader listed above takes the request's game; the catalog's
   file and lineage are asked by folder; the sync bus names its game and the stream filters by
   it. A test holds that nothing outside `services/registry.py` asks `active()`.
   *Done in part 2026-12-19 (branch `game-prefix`): every reader listed takes the request's game
   (`Registry.current()`, a context variable `GameScope` sets) and the test holds it. 2026-12-20
   (branch `s7-server`): lineage is asked by folder (`lineage.default(folder)`, `use_games`
   gone), a route's library is held to its game's folder (`get_gallery` answers it `pinned`), and
   the sync bus names its game (`scope` on every event, `DocStore`'s `scope=`), `/sync/stream`
   under a prefix telling only that game's. Still open: `GameDatabase` keeps its callable of the
   request's folder for the services built once (`GalleryService`, `BuildFlow`, `SaveFlow`),
   which step 4 takes away with `active()`.*
3. **The page names its game.** The page is served at `/games/<id>/` and reads its game from its
   own address; `lib/api.ts` builds every game route's address with it, `EventSource`s and
   image and download addresses included; the server writes its answers' addresses through one
   helper. A test in `tests/ui` refuses a game route's literal address outside `lib/api.ts`.
   Opening a game navigates to its address instead of moving the server.
   *Server half done 2026-12-20 (branch `s7-server`): every address an answer writes (levels'
   pictures, lineage thumbnails) goes through `web/game_scope.address`, which puts the request's
   prefix before it, and `tests/core/test_game_scope.py` refuses one written by hand.*
   *Page half done 2026-12-20 (branch `s7-page`): served at `/games/<id>/`, its files loaded from
   the root; `addressGame`/`addressOf` in `lib/api.ts` prefix every fetch, the sync stream and the
   image addresses (the build steps' through the same helper); `tests/ui/test_game_addresses.py`;
   opening a game moves the address in place (`history.replaceState`), and, until step 4, still
   opens it on the server too (the relay and the server's own addresses follow it). The server's
   half (its answers' addresses through one helper) is branch `s7-server`'s.*
4. **The server forgets the open game.** `active_id`, `X-Game`, `SameGame`, `project.changed` and
   the page's `onGameChanged` go; an unprefixed game route is refused with `game.unnamed`
   (`CODES`, `ErrorCode`, Czech in `lib/locales/cs/errors.js`); `/projects/close` is added.
   `workbench-mcp` takes `--game <id>` (below).
   *`/projects/close` added 2026-12-20 (branch `s7-server`), ahead of the rest of the step.*
   *`--game` done 2026-12-20 (branch `s7-shell`): `--game` / `WORKBENCH_GAME`, else the one game the
   desktop app shows in a window (its `windows.json`), several or none refused by name.*
   *Done 2026-12-20 (branch `s4-forget-open-game`): `Registry.active_id`/`active()` gone (a request
   names its game or none; `/projects.json` has no `active`, its entries no `is_active`),
   `request_studio` refuses a game route without the prefix (409 `game.unnamed`), `GameDatabase`
   takes no callable (the request's folder through `registry.requested_folder()`, the home's
   outside a request), `SameGame`/`X-Game`/`project.changed` and the page's `settleAddressGame`,
   `onGameChanged` and its warning gone; `/` is the games page whatever another window shows. The
   relay with `--url` and no `--game` refuses (`find.ErrUnnamed`). A folder on the command line
   opens the browser at `/games/cli/`.*
5. **The page without tabs.** `app/project_tabs.tsx` goes; the title bar carries the game's name
   and menu (`w1`); the landing page becomes the games page (`w2`). In a browser a game opens
   in a tab.
   *Done 2026-12-20 (branch `s8-chrome`), with step 8 (`ok-b2`) and answer 1: the game's name and
   menu sit first in the title bar's middle ("game › place › step", `app/game_menu.tsx`,
   `app/title_where.ts`); another game asks *this window* or *new window* (`GameWindowDialog`,
   remembered in settings › window); `lib/shell.ts` posts `game:open:<id>`, `game:here:<id>` and
   `game:games`. Which games have a window the pages say to each other on a `BroadcastChannel`
   (`lib/game_window.ts`), so a game with a window is shown, not asked about. In a browser a new
   window is a new tab of `/games/<id>/`, which shows its game once step 3 lands.*
6. **The windows.** `desktop-shell` makes a window per game and the games window, hears
   `game:open:<id>` and `game:games`, keeps places per game, and closes as above. Checked in
   Windows Sandbox (`task shell:check`), never on the desktop.
   *Done in part 2026-12-20 (branch `s7-shell`): `internal/windows`, `window.go`, the three
   messages per window, places by game (`window-places.json`), closing as answered (2), the games
   shown kept in `windows.json`; `POST /projects/close` is posted, which answers nothing until step
   4 adds it. Still open: a check in the sandbox that opens a second window (the page's messages
   come with step 5).*
7. **The words.** `docs/spec/sections/shell.md`, `docs/spec/sync.md`, `docs/spec/mcp.md`, the
   guide's pages on opening a game and the window (`docs/guide/src/`, then
   `python docs/guide/build.py`), the atlas states for the games window and the title-bar menu,
   and this record marked accepted.

Step 8 of the plan (the top bar, `ok-b2`) comes after step 5: it assumes one game per window. *Done
2026-12-20 with step 5 (branch `s8-chrome`).*

## Files that will change

- `apps/asset-workbench/src/asset_workbench/`: `web/game_scope.py` (new), `web/same_game.py`
  (removed), `web/app.py`, `web/deps.py`, `server.py`, `services/registry.py`,
  `features/core/routes/projects.py`, `features/core/routes/games.py`,
  `features/core/routes/preferences.py`, `features/core/routes/sync.py`,
  `features/catalog/routes/levels.py`, `features/catalog/catalog_links.py`,
  `features/frames/routes/framesets.py`, `features/gallery/lineage_service.py`, the routes and
  services that write image addresses into their answers (`lineage_service.py`, the thumb
  addresses of the library, renders, sheets and frame sets), `services/catalog_database.py`
  (`GameDatabase`)
- the page, `ui/static/`: `lib/api.ts`, `lib/sync/stream.ts`, `lib/sync/synced_doc.ts` (its
  kept operations are already scoped by game; checked), `lib/shell.ts` (`game:open:<id>`,
  `game:games`), `app/project_tabs.tsx` (removed), `app/app_shell.tsx`, `app/navigation.ts`,
  `app/core.ts`, `app/steps.ts` (`CLI_ID`), `stages/landing.tsx`, `stages/open.tsx`,
  `app/open_game.ts`, `app/projects.ts`, `app/title_bar.tsx`, `lib/locales/cs/` (new words, `game.unnamed`)
- `apps/asset-workbench/tests/`: the middleware and the registry (new), a boundary test on
  `registry.active()`, a `tests/ui` test on literal addresses, the e2e tests that open a second
  game (`project.changed` ones go), `tests/atlas/states.py` (games window, title-bar menu)
- `apps/desktop-shell/`: `main.go`, `shell.go`, `tray.go`, `place.go`, `pick.go`,
  `internal/page` (the new messages), `internal/placement` (by game), `internal/windows` (new),
  `README.md`
- `apps/workbench-mcp/`: `cmd/workbench-mcp/main.go` (`--game`), `internal/api/client.go` (the
  prefix), `internal/find` (which game when none is named), `README.md`
- `schemas/workbench-api/schema/`: `service.yaml` (the prefix and which routes take it),
  `paths/` for `/projects/open`, `/projects/close` (new), `/projects.json` (no `active`) and the
  `games.py` reads, `components/` (`game.unnamed`); regenerated `openapi.yaml`, `docs/api.html`,
  `types/api.d.ts`
- docs: `docs/spec/sections/shell.md` (the title bar, the landing page, starting and quitting),
  `docs/spec/sync.md`, `docs/spec/mcp.md`, `docs/spec/errors.md`, `docs/guide/src/` (opening a
  game, the window), `docs/next-steps.md`, this record and `docs/adr/README.md`

## Answered (2026-12-19)

The user took every advised answer (TODO canvas 2026-12-19, page "Open questions", Q21, Q22).

1. **A second game** asks where it opens, as IntelliJ does: *this window*, *new window* or
   cancel, with *remember my choice*; settings › window changes a remembered choice back
   (changed 2026-12-20; it was a new window with no question). A game that already has a
   window shows that window without asking. A browser opens it in a new tab, as in 3.
2. **Closing the last game's window** hides everything into the tray while a render or recipe
   runs, and otherwise shows the games window. Closing the games window with no game open quits.
3. **A browser** gets the same pages, a game per tab; another game opens in a new tab.
4. **The MCP relay** takes `--game <id>`; without it, the one game open in a window, and with
   several it refuses and names them.
5. **A game opened twice**: allowed in a browser (two tabs share the game); the shell shows the
   existing window rather than making a second.
6. **The top bar** (board `ok-b2`, step 8): the game's menu opens from the centre's *game ›*;
   ctrl K stays and opens the palette.

## Costs

- Every page address of a game changes: bookmarks and links to `/#/…` land on the games page
  once, and the guide's runs and the atlas states that start at `/` need the game's address.
- The page builds every game address through one helper, and a forgotten one is refused rather
  than wrong, which is the point but will show up as failures while step 3 lands.
- Several open games each hold their catalog file and their lines' workers; renders of two games
  share one ComfyUI and queue there as they do now.
- The shell's windows multiply what ADR 0008's messages must say about whose they are; its Go
  tests grow with `internal/windows`.
- WebView2's `localStorage` is shared by every window; the page's eight uses are the theme, the
  language and the sync's kept operations, the last already scoped by game.
