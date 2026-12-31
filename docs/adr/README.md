# Architecture decision records

One file per decision that changes how the projects fit together: its context, what was decided,
how it works with the rest, and what it costs. A record is *proposed* until it is accepted or
rejected. Its body is not edited afterwards, except to cut its build plan (phases, files to change)
down to a short *Built* once it is on main. What changes later goes in its *Status* line, dated:
*superseded* by a later record, or *amended* by one (or on a day, with what changed), so nobody
builds on the part that no longer holds.

| ADR                                                      | Decision                                                                                                      | Status                          |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- | ------------------------------- |
| [0001](0001-agent-loop-on-pydantic-ai.md)                | Agents on PydanticAI (loop and providers' formats), with sessions, token usage and web search                 | accepted                        |
| [0002](0002-uploads-checked-by-workbench-files.md)       | Files handed in are checked by one library, `workbench-files`, their content sniffed with puremagic           | accepted                        |
| [0003](0003-one-guide-in-docs-guide.md)                  | The guide has one source, `docs/guide/`; the site keeps a generated copy, the app serves its build            | accepted                        |
| [0004](0004-frame-set-versions.md)                       | A frame set's frames have versions; every stage reads the current one, edit its own base                      | accepted, amended               |
| [0005](0005-tags-one-store-one-facade.md)                | A tag is a row; one store per kind of tag, one cap of 12, one way in (`TagService`), held by a test           | accepted                        |
| [0006](0006-a-game-inside-its-godot-project.md)          | A game opened on a Godot project keeps its work in `smidja/` (Godot skips it); sync writes the art            | accepted, amended by 0016       |
| [0007](0007-frame-sets-are-catalog-rows.md)              | A frame set is a catalog row with an id; every link names the id; remove is soft, rename one column           | accepted                        |
| [0008](0008-desktop-window-wails-shell.md)               | Installed, the app is a window: a Wails v3 shell over the Python server, which it starts and quits            | accepted, amended by 0009, 0010 |
| [0009](0009-a-window-per-game.md)                        | A window per game: every request names its game in a `/games/<id>/` prefix; a games window                    | accepted                        |
| [0010](0010-os-specific-code-behind-platforms.md)        | What is particular to an OS sits behind one seam: `platforms/` (server), `_<os>.go` (window), the page's host | accepted, amended by 0011       |
| [0011](0011-files-behind-workbench-fs.md)                | What systems differ in about files is one library, `workbench-fs`: a `FileSystem`, an adapter per system      | accepted                        |
| [0012](0012-open-source-and-free.md)                     | Smidja Studio stays open source and free, so the setup may carry GPL parts (x264, x265) and meets their terms | accepted                        |
| [0013](0013-a-terminal-program-beside-the-mcp-server.md) | A terminal program, `smidjactl`, made from the agent tools, beside the MCP server and not under it            | accepted                        |
| [0014](0014-voices-from-smidja-voice.md)                 | Voices are made by `smidja-voice`, a repo of its own; the studio keeps a client held to its contract          | accepted, amended by 0015       |
| [0015](0015-sound-effects-from-smidja-voice.md)          | Sound effects are made by `smidja-voice` too: takes until one is used, then a track and a character's sound   | accepted                        |
| [0016](0016-levels-in-an-app-of-their-own.md)            | Levels are made in an app of their own, Smidja Level; the studio keeps areas, backgrounds, Tiled's tilesets   | accepted                        |
| [0017](0017-one-search-over-the-assets.md)               | One search over the assets for the place, pickers, ctrl+K and agents; its words in an SQLite index            | accepted                        |
