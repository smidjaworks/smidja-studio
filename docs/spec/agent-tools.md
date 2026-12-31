# Agent tools: one tool list for the MCP server and the board chat

**Status: built (2026-11-05).** Built: the tools described once in workbench-api
(`schema/agent-tools/`, `components/schemas/agent-tools.yaml`), written into asset-workbench's
`agent_tools.json` by workbench-api's `scripts/agent_tools.py`; the server's registry
(`agent_tools.py`) and the 90 tools in Python (`features/core/board_tools/`: 26 on the board and
its game's catalog, 3 on the recipes, 2 on the render line, 12 that make sprites, 6 only an agent from
outside is offered, 16 command-line tools on files and 14 that ask the app's own routes for such an agent too, and the chat's `web_search`, `web_read` and `add_web_picture`), served at `GET /agent/tools` and `POST
/agent/tools/{name}`; workbench-mcp as a relay of those routes (`docs/spec/mcp.md`); the chat
loop and its routes (`features/core/board_chat.py`, `/board/boards/{id}/chat…`), ask first
included; the page's chat drawer (`panels/board/chat.tsx`, `docs/spec/sections/board.md`).
The parts that know no board are a library, `libs/workbench-agent` (*The library* below).

The user asked for the board's sentence dialog to grow into a chat whose model has a tool list
and can add things to the board, done generically. They also asked that the MCP server and the
chat use the same schema. They picked (2026-11-05):
- **the server runs every tool**: the tools become operations in workbench-api's OpenAPI, and the
  MCP server becomes a relay with no board code;
- **a chat is kept per board** (it survives a reload, and can be cleared).

## Before: workbench-mcp ran the tools (until 2026-11-05)

```mermaid
flowchart LR
  agent["agent<br/>(Claude Code, …)"] -- "MCP over stdio" --> mcp
  subgraph mcp["workbench-mcp (Go)"]
    direction TB
    tools["internal/tools<br/>13 tools, schemas from tools.json"]
    board["internal/board + place<br/>placement, groups, ops"]
    api["internal/api<br/>HTTP client"]
    tools --> board --> api
  end
  find["internal/find<br/>desktop.lock / --url"] -.-> api
  api -- "GET/PATCH /board/boards/{id}.json<br/>POST /board/picture" --> server
  subgraph server["asset-workbench (Python)"]
    direction TB
    routes["features/core/routes/board.py"]
    sync["docsync · workbench_sync<br/>ops, merge, rev"]
    file[("board/N.json")]
    routes --> sync --> file
  end
  sync -- "/sync/stream" --> page["the board page<br/>(ringed change, undo)"]

  contract["schemas/workbench-mcp<br/>tools.yaml, board.yaml, descriptions"] -. "generate.sh:<br/>tools.json, types_gen.go" .-> mcp
  wapi["schemas/workbench-api<br/>components"] -. "$ref" .-> contract
```

Every tool's work happened in Go: where a thing goes, which group it falls in, the ops. The
server saw only ops batches. That is why the chat could not simply reuse it: a model running
inside the server would have needed either the Go binary or a second copy of that logic.

## Now: one tool surface on the server

```mermaid
flowchart LR
  subgraph clients["callers of the tools"]
    direction TB
    agent["agent (Claude Code, …)"]
    chatui["board chat<br/>(panels/board, the page)"]
  end
  agent -- "MCP over stdio" --> relay["workbench-mcp (Go)<br/>relay: list + call,<br/>no board code"]
  relay -- "GET /agent/tools<br/>POST /agent/tools/{name}" --> surface
  chatui -- "POST /board/boards/{id}/chat<br/>(watched: X-Progress-Id, a row per call)" --> loop

  subgraph server["asset-workbench (Python)"]
    direction TB
    loop["chat loop<br/>features/core/board_chat.py<br/>on workbench_agent.arun_turn"]
    surface["tool registry<br/>agent_tools.py (workbench_agent)<br/>name → schema + handler"]
    handlers["board tools<br/>features/core/board_tools/<br/>placement, groups, ops"]
    sync["docsync · workbench_sync"]
    chats[(".asset-workbench/chats/N.json")]
    llm["LlmService.model(use=)<br/>PydanticAI, audited"]
    loop --> llm
    loop -- "same calls" --> surface
    surface --> handlers --> sync
    loop --> chats
  end
  sync -- "/sync/stream" --> page["every open board page"]

  schema["schemas/workbench-api<br/>schema/agent-tools/ (list, words)<br/>components/schemas/agent-tools.yaml"] -. "scripts/agent_tools.py:<br/>agent_tools.json (tracked)" .-> surface
  surface -. "test.sh copies the list:<br/>embedded as fallback" .-> relay
```

### Who is offered what

There is one list of tools, `tools.yaml`, and no second file for the board's chat. A mark on a tool
says when it is only for one of the two callers, and the parts a caller carries keep it to that:

```mermaid
flowchart TB
  list["<b>one list</b>: schema/agent-tools/tools.yaml, a .md of words per tool<br/>90 tools, written into agent_tools.json"]
  list --> registry["<b>one registry</b>: agent_tools.py<br/>one handler per tool, features/core/board_tools/"]

  registry --> shared["<b>shared</b> · 43 tools<br/>boards, catalog, tags, recipes,<br/>render again or edit, sprites"]
  registry --> only["<b>mcp_only</b> · 6 tools<br/>list_pipelines, generate, stop_render,<br/>keep_pictures, view_frames, set_frame_version"]
  registry --> voices["<b>mcp_only, while the voices feature is on</b> · 5 tools<br/>design_voice, list_lines, write_lines,<br/>record_lines, pick_takes"]
  registry --> sounds["<b>mcp_only, while the sound effects feature is on</b> · 3 tools<br/>list_sounds, write_sounds, make_sounds"]
  registry --> files["<b>mcp_only, group files</b> · 16 tools<br/>files_extract_frames … files_extract_palette<br/>a command line each, in a process of its own"]
  registry --> web["<b>chat_only</b> · 3 tools<br/>web_search, web_read,<br/>add_web_picture"]

  shared --> agent["<b>agent from outside</b> (Claude Code, …)<br/>over workbench-mcp, POST /agent/tools/{name}<br/>may name files on this computer"]
  only -- "part: agent" --> agent
  registry --> routed["<b>mcp_only, the app's own calls</b> · 14 tools<br/>read_catalog … import_files<br/>through the routes the page uses"]
  routed -- "parts: agent, routes" --> agent
  voices -- "parts: agent, routes, voices" --> agent
  sounds -- "parts: agent, routes, sounds" --> agent
  files -- "part: agent; POST /files/{name},<br/>no game needed" --> agent
  shared -- "less new_board; less what writes<br/>at once while it only proposes" --> chat["<b>the board's chat</b><br/>features/core/board_chat.py, in the server<br/>names no files"]
  web -- "part: web, when the line<br/>asks for the web" --> chat

  planner["<b>the recipes planner</b><br/>steps of its own (recipes/steps.py),<br/>not these tools"]
```

- **`mcp_only: true`** (2026-12-22; the user: the missing tools "also only for MCP") is `mcpOnly` in
  the list. Its handler is registered as needing the part `agent`, which only `/agent/tools` gives
  a caller (`caller_on(..., outside=True)`), so the chat is not offered it and a call is
  `agent.no_part`. To open one to the chat, take the mark and the part off, and say what a turn that
  only proposes does with it.
- **The command-line tools** (2026-12-22, group `files`, `board_tools/commands.py`) are `mcp_only`
  too, and need the part `agent` alone: they act on files and folders by their whole paths and
  touch no game. `POST /files/{name}` calls them under no game (`NO_GAME`), so the app has to run
  but no game has to be open; workbench-mcp sends every `files_…` tool there. Each call is the
  tool's own command (`python -m sprite_packer …`) as a process of the app's Python with no window,
  so the command line's checks and refusals are the only ones: an argument is the flag of its name
  (a test holds each to a real flag and its choices), an object is handed over as a JSON file, and
  the answer is `{command, written, output, said}`. A refusal is `agent.command_refused` with the
  command's words; ten minutes is the most one runs (`agent.command_slow`). Once nobody waits for the
  answer (ctrl+c in a terminal, a call an agent's client took back) the route sees the connection gone
  (`web/leaving.py`) and the command is killed (`agent.command_left`, in the session). What a killed
  command had written stays, the last picture perhaps half written, and it left no manifest, so a run
  with `force` does not clear it: both refusals say to delete it by hand. Not of `files_tiled_set`,
  whose files hold the ids maps use: there they say to run it again with `force`
  (`agent.command_slow_ids`, `agent.command_left_ids`). `dry_run` and `force`
  are the commands' own; the tools that write are marked destructive, since `force` writes over, and takes
  out the frames the tool's last run left in `output` ([cli-conventions](cli-conventions.md#what-a-folder-command-replaces-deletes-and-leaves)).
  Left out: `batch-comfy` (the render line does it: `generate`) and `forge-prompts` (it calls a model
  with a key; an agent writes its own prompts).
- **The voice tools** (2026-12-27, group `voices`, `board_tools/voices.py`, `mcp_only`): `design_voice`
  makes voices for a character to choose from, `list_lines` reads the lines with their states and takes
  (and one character's voices to choose from), `write_lines`, `record_lines` and `pick_takes` do what the
  sound place does, and `edit_character` takes a `voice`. They need the part `voices`, given while that
  feature is on, and ask the place's own routes. No agent can hear a take, so an answer has its file, the
  words a listening model heard in it and its likeness to the voice; the choice by ear is the person's.
  The two that start a job answer its `job_id` (`list_renders`, `smidjactl --wait`).
- **The sound effect tools** (2026-12-28, in the group `voices`, `board_tools/sounds.py`, `mcp_only`):
  `list_sounds`, `write_sounds` and `make_sounds` are to the sounds nobody says
  ([catalog](catalog.md#sound)) what `list_lines`, `write_lines` and `record_lines` are to lines. They
  need the part `sounds`, given while the feature `sound-effects` is on, which needs the voices, so
  `pick_takes` is there too. That one takes both kinds of take in one call: it tells them apart by id
  and marks the lines' first, where an id nobody knows is refused before anything is changed, then the
  sounds'. An animation is named by its type; one the game has not is refused with those it has. The
  words say what the model that makes sounds can use: what is heard, in English, with no length and no
  biography. `write_sounds` takes what is done to a sound once it is made (`processing`, where an
  option left out stays and null is its default) and says how many takes it was done to anew;
  `list_sounds` answers what was chosen, and each take's `level`. `add_sound` is another thing, a
  kept track laid on a board, and each says so of the other.
- **A list of pictures in one call** (2026-12-26, `files_cut_list`, sprite-workbench's `cut-list`):
  what a game's script did picture by picture with four calls each, from one JSON file
  ([sprite-workbench](../../libs/sprite-workbench/README.md#a-list-of-pictures-cut-list)). The answer
  has a row per piece (`pieces`), the names that failed (`refused`; the others are made, so it is an
  answer and not a refusal), those worth a second look (`noted`, each piece's `note` says why) and
  those not begun after `LIST_MINUTES` (`left`), which the caller asks for next with `only`. It is
  refused whole, nothing cut, when the list cannot be read, a setting is wrong or would do nothing,
  `only` names a piece the list has not, or a piece is there already and neither the list nor
  `force` lets it be written over. So is a list that names a folder or a picture on another computer
  (`//host/share`), as the tool's own arguments are held to: a list may come from anyone, and opening
  such a path sends this computer's sign-in there (`cut-list --this-computer`; without the flag a
  person's own list may name one).
- **Tilesets and types for Tiled** (2026-12-27, `files_tiled_set`, sprite-packer's `tiled-set`): one
  JSON file says which grounds, pictures and types a game's levels are laid out with in Tiled
  ([sprite-packer](../../tools/sprite-packer/README.md#tilesets-for-tiled)). The answer has a row per
  tileset with the tiles that are `new`, those `back` under their old ids and those `taken_away`,
  since a map that still points at one shows nothing there; `files` are those that differ from what
  was there. `force` writes over this command's own files only and tiles keep their ids, so it is
  safe to ask again with; a file the command did not write is refused with it too. What was set in
  Tiled stays where the list says nothing of it; where the list says something else it wins, and
  `replaced` (`project_replaced` for the types) names what it replaced. It is refused whole when anything in the list is wrong, and like a list
  of pictures when it names another computer (`--this-computer`).
- **Figures at one scale** (2026-12-26): `files_contact_sheet` takes `layout`, `against` and
  `heights`, an object handed to the command as a JSON file.
- **The app's own calls** (2026-12-22, `board_tools/routed.py`, `mcp_only`): `read_catalog` (areas,
  backgrounds, assets with the slot each usually goes in and how it sits, types, slots, ties, gaps), `edit_character`, `save_catalog_entry`, `take_back`
  (an item or a tie), `export_game` (the plan; `write` writes), `list_saved`, `save_prompt`,
  `save_palette`, `rename_board`, `read_colour_groups`, `edit_picture` (turned, cropped, recoloured),
  `import_files`; and in `outside.py` `retry_render` (what an ended job did not make, with its seeds)
  and `change_frame_set` (copy, mirror, recolour, rename; the open set stays open). They ask the
  route the page asks, from inside the app (the part `routes`, `web/inside.py`), so a check, a
  refusal and a line in the log are the route's. `keep_pictures` puts aside and sends back too.
  `export_game` asks for the plan before it writes, so its `sheets` are the plan's either way,
  with those of `only` ticked when it is given (`agent.bad_args` for an id the plan has not: the
  route itself passes over one, since the page may send a tick for a sheet gone since);
  `left_out` counts what `which` leaves out by status, since approving a sheet is the person's.
  With `sounds`, or `only_sounds` (the plan's sound `id`s), the answer has `sounds`: the sounds and
  recorded lines planned, how many wait to be picked (`to_pick`), and what was written of them.
- **What is written can be read** (2026-12-29). `list_characters` with one `character` answers what
  `edit_character` writes of it (`notes`, `artist`, `license`, `standing_height`), and every tie its
  `note`; `read_catalog`'s backgrounds and assets have their `artist`, `license`, `notes` and
  `picture` (what it is made of: a `library_id` or a `frame_set`), the notes cut in a list of more than
  five rows and said so; `list_lines`' takes have the `library_id` and `seed` `list_sounds`' have, and
  `list_sounds` also names each sound's `tracks` and the animations with no sound yet (`silent`). A field
  a tool writes is added to the tool that reads it in the same change.
- **All or nothing.** `save_prompt` on a saved prompt sends its text, label, tags and parent in one
  `POST /prompt-library/edit`, so a tag refused leaves the prompt as it was. Tags are at most 12 of 24
  characters in every tool's schema, as the server has them, so a dry run refuses what the import would.
- **Calls at once.** The calls run on threads of their own, 16 at once and 8 commands on files, the
  rest waiting (`routes/agent.py`): a tool that asks a route waits for the server's own threads, which
  the calls must therefore never hold.
- **What a set's change is made of.** Copy, mirror and recolour take the current version's frames. A
  look whose name the set has already is kept beside it (`blue 2`), never over it, and one that made
  no set is not kept.
- **How many tools.** An agent reads the whole list before it starts, so: a new thing to do joins the
  tool of its kind (`what`, `kind`, `action`) before it is a tool, reads never share one with writes
  (a client asks before a write), words are short, and the relay leaves `outputSchema` out, which was
  a third of the list. `--tools` narrows it further. Story and the recipes' own controls are
  left out on purpose (the user, 2026-12-22).
- **`chat_only: true`** is its opposite: the part is `web`. A tool never has both marks (the
  generator refuses it), and a test holds the marks and the parts to agree.

- **One schema.** Each tool's input and answer are components in workbench-api
  (`components/schemas/agent-tools.yaml`); `schema/agent-tools/tools.yaml` lists the tools in the
  order a model sees them and `<name>.md` beside it holds each one's words. `scripts/agent_tools.py`
  resolves every `$ref` into asset-workbench's tracked `agent_tools.json` (the installed app has
  no `schemas/`; a test fails while it is stale; its `relay` is `relay.yaml`'s, the two tools
  workbench-mcp has of its own, which the app does not read), and `GET /agent/tools` answers it in MCP's shape
  (`name`, `description`, `inputSchema`, `outputSchema`, `annotations`), with `says` beside. The
  tools the chat offers its model are made from the same list (workbench-agent's bridge, a
  PydanticAI `Tool` from each one's name, words and `inputSchema`).
- **One executor.** `POST /agent/tools/{name}` checks the arguments against the schema
  (`jsonschema`), runs the handler, and answers the tool's structured result or the one error
  shape. Each call is one ops batch with its own `client`, so it is one undo on the page. The
  request is in the audit trail like any changing request.
- **The result says every fact the text does.** The text is the answer in words, but some clients
  show their model the structured result alone (Claude Code does). So why a picture was not kept,
  which file stopped an export or that a job had ended already is a field too. What of a call was not
  done is named in `refused`, which ends a command of smidjactl with 1 ([ctl](ctl.md#the-answer)).
- **Nothing is half changed.** A tool that takes several steps checks what it was given before the
  first (`edit_character` finds every picture, and its file, before a field is saved), and a name several things
  have is refused with their ids, never the first one taken.
- **The relay.** workbench-mcp asks the server for its tools at start and forwards each call
  unchanged. A tool added on the server reaches agents without rebuilding Go; a `chatOnly` tool is
  left out of the live list as well as the built-in one, and `--tools` offers only the groups named
  ([mcp](mcp.md)). `view_picture`'s
  image comes back as `{image: {data, mime}}` and the relay turns it into `ImageContent`.
- **What there is to put on a board.** `list_pictures` (2026-11-12) names the open game's
  renders, the newest first, then what else the library keeps (`board_pictures.listed`): each
  one's `render_id`, its `library_id` once the person kept it (`kept`), its name, kind (`still`,
  `clip`, `track`, `sheet`, `animation`), star, tags and the first 160 characters of its
  prompt; `kept` (`true` only what was kept, `false` only what was not) and `kind` narrow it,
  and so does `q` (2026-12-20), the assets place's search box (`board_pictures.fitting` over
  the assets' one search ([catalog](catalog.md#the-assets-search)) in every review state: words in
  the name, prompt or tags, and its terms, `tag:fox`, `kind:`, `starred:yes`, `seed:`, `date:`; a render the assets have no row
  for yet is found by no text). `limit` (40, at most 200) cuts it after `offset`, and the answer
  says `total` (how many in all), `offset` and `more` (whether more follow); its text ends with
  which of how many it lists and the `offset` that lists the next. These are the ids `add_picture`
  takes (and `run_recipe`'s `render_id`). Before it a model could only guess one: asked for *her kept render* it answered
  that no tool exposed a render's id. It changes nothing, and reads the live game under ask
  first too. A `library_id` that is a `sheet` or an `animation` lands as a picture that plays
  (2026-11-14; [board](sections/board.md)): its frame is one frame's, grown by a whole number
  to 96 px, and `read_board` says what it is (`picture p3: "walk" (sheet)`).
- **A sound.** `add_sound` (2026-11-14) puts a kept track on a board by its `library_id`
  (`list_pictures` with `kind: track`): a `sound`, pointed at and never copied, placed like a
  note, named as the library labels it unless `name` says otherwise. A track is no picture and
  a picture no sound: `add_picture` refuses a track (`agent.picture.is_sound`) and `add_sound`
  anything else (`agent.sound.not_track`), each naming the other tool. `read_board` reads it
  as `sound s2: "footsteps on leaves"`.
- **A character's card.** `add_character` (2026-11-14) puts a catalog character's card on a
  board by its `character` (an id or a name, as every character tool takes one, below): a
  `character`, placed like
  a note, 300 × 176, that copies nothing and shows the character as the catalog has it. One the
  catalog has not is refused (`agent.character.missing`), naming `list_characters`.
  `read_board` reads it as `character c3: "Ember" (catalog 12)`. The catalog's link back to
  the board is the page's to keep ([board](sections/board.md)), so it appears when a page
  shows that board.
- **A tie between two characters.** `relate_characters` (2026-11-17) writes the catalog, the first
  tool that did: a tie from one character to another (`from`, `to`, each an id or a name), its `kind`
  (family, friend, ally, rival, enemy, mentor, serves, other), a `label` that finishes "from is
  to's ...", `both_ways` and a `note` ([catalog](catalog.md#relationships)). Two characters that
  already have a tie that way (or one both ways) get it changed, not doubled (`changed: true`).
  Nothing goes on a board: a board shows the tie between the two cards by itself. It registers
  with the board's part, since its caller is the open game; a proposed turn (ask first, a web
  line) is not offered it, and a call is refused (`relation.ask_first`), as `run_recipe` is: the
  catalog has no scratch copy. A tie to oneself is `relation.same_ends`.
- **A character, named.** `add_character`, `relate_characters`, `give_item`, `add_variation`
  and `tag` take a character
  the same way (2026-11-17), through one resolver (`board_characters.named`, called by
  `characters.character_named`): its id, else a base character's name, else a variation's own
  name or its full name (`Fox · Ice`), in any case, spaces folded. One the catalog has not is
  `agent.character.missing` (param `id`: what was said), naming `list_characters`. A variation
  in `list_characters` says whose it is (`variation_of`). Every field that names a character takes
  200 characters, since a full name is two names of up to 64.
- **An item, named.** `give_item` takes a slot and an item by id or name. One the catalog has not
  is `item.missing` (params `what`, `name`, `listed`), naming at most 20 there are, those sharing a
  word with what was said first: the board's chat has no tool that lists them (an agent reads them
  with `read_catalog`).
- **A character made.** `create_character` (2026-11-20) makes a new character in the game's
  catalog (`board_tools/catalog_writes.py` over `board_catalog.made_character`, which calls
  `CatalogService.save_character`): its `name`, `role`, `description` and `tags`; a variation
  is `add_variation`'s (`variant_of` went on 2026-12-18: it made the same variation twice over). A name the catalog has already, in any case, spaces folded, among the base characters
  (or the base's variations) is refused (`catalog.name_taken`, 400: the repository's check, the
  one the catalog's form meets too), so a model uses the one there.
  It is not `add_character`, which puts a card of a character the catalog already has on a board;
  both descriptions say so. Answers the character's id, name, role and tags.
- **A variation made.** `add_variation` (2026-11-20) makes a variation of a base character
  (`CatalogService.make_variation`): its own `name` (full name `Fox · Ice`), and `own`, the
  animation types it gets its own of at once (by name or id; `catalog.missing` for one the game
  has not); it follows the base's others. A name the base has a variation of already is
  `catalog.name_taken`, a variation of a variation `catalog.variation_of_variation`.
- **Tags.** `tag` (2026-11-20) puts tags on things of the game and takes them off: each of
  `owners` is its `kind` (`character`, `background`, `asset`, `prompt`, `library`) and its `id`
  or `name` (any case; a prompt's and a library entry's label; a character named as below). It
  goes through `TagService.tag` with `set` (2026-11-30, when given: replaces what it carries),
  then `remove`, then `add`, source `hand` (the agent acts for the person); without `set` nothing
  else a thing carries changes, and a call naming none of the three is `tags.nothing`. A thing the game has not is
  `tags.owner_missing` (params `kind`, `name`) and one named by neither is `tags.owner_unnamed`;
  either changes nothing, nor does a tag too long or too many (`tag.too_long`, `tag.too_many`).
  `list_tags` (reads) answers the game's vocabulary (`TagService.vocabulary`): each tag, how many
  things carry it, its old spellings, the most used first, so a model reuses a tag.
  `find_tagged` (reads, 2026-11-30) answers the things carrying `tags`, every one (`match: all`)
  or any, among `kinds` (all five when left out), by kind then name (`TagService.carrying`; an
  old spelling read as its tag). `tidy_tags` (destructive, 2026-11-30) changes the vocabulary as
  the tags tab does (`TagService.rename` / `merge` / `remove`): `rename` and `remove` take one
  tag (`tags.tidy_one` otherwise), `rename` and `merge` a `to` (`tags.tidy_to`); the service's
  own refusals (`tags.missing`, `tags.name_taken`, `tags.same_name`, `tags.merge_nothing`) pass
  through.
- **Catalog writes are never proposed.** `create_character`, `add_variation`, `tag` and `tidy_tags` write at
  once, as `relate_characters` and `give_item` do: a proposed turn (ask first, a web line) is
  not offered them, and a call on the scratch copy is refused (`character.ask_first`,
  `variation.ask_first`, `tags.ask_first`). `list_tags` and `find_tagged` only read, so a proposed
  turn calls them too.
- **The catalog's characters.** `list_characters` (2026-11-13) names the open game's
  catalog characters (`board_characters.listed`): each one's id, name, role and the first
  160 characters of its description, with the pictures it is drawn from: its `portrait`,
  its `references` and the `sheets` its animations are packed in (each once, with which
  animations). A picture kept in the library carries its `library_id`, the id
  `add_picture` takes, so *put Fox's references beside her notes* is one read and an add
  per picture; there is no second way to add one. A library entry no longer on disk is
  left out. A reference or portrait that is a frame set is named with no id: it is
  frames, not a picture `add_picture` takes. Each also says its `tags`, its `ties` (every tie it
  is at either end of, `from` and `to` by id, as `relate_characters` takes them), what it
  `holds` (slot and item by name and by id, `how` and `layer`, as `give_item` gives them) and,
  for a variation, `variation_of_id` and the animation types it has its `own` of (its own rows,
  as `add_variation.own` makes them; it follows the base in the rest), so every catalog write is
  read back after it (2026-12-20). An optional `character` (an id or a name, as every character
  tool takes one) answers only that one, its description whole (`agent.character.missing`
  otherwise). It changes nothing, and reads the game's own catalog file under ask first too.
- **A picture's colours.** `read_palette` reads a picture through palette-extractor,
  as the generate step's *from an image* does (k-means, the most important first, accents kept
  unless `accents: fold`): each colour's hex, role and share. It changes nothing; a model puts
  the colours on the board with `add_swatch`.
- **A picture looked at where it is** (2026-12-20). `view_picture` and `read_palette` take
  exactly one of a board's picture `id`, a `library_id` and a `render_id` (`list_pictures` names
  the two), in words as `add_picture` does, and its handler refuses none or two
  (`agent.look.choose_one`). A library entry or a render is read from its file
  (`board_pictures.library_file`, `render_file`) and never put on a board, so looking leaves no
  change and no undo. A library entry not there is `library.missing`, one whose file is gone
  `library.file_gone`, a render not held `render.missing`; a clip or a track is no picture
  (`board.picture.library_not_image`, `board.picture.render_not_image`); a render still held whose
  file is gone is `render.file_gone`. `add_picture` refuses in the same words. The answer names the
  picture as it was asked for (`board` and `id`, `library_id` or `render_id`) and its name; a
  library sheet is answered whole, not one frame.
- **The recipes.** `list_recipes` names the game's recipes `run_recipe` starts (built in and
  saved, each with what a run is made on, whether it is built in, and its steps, each with its
  `id` and the names of the args a run's `knobs` may change, never their values); a recipe made
  on a prompt (`takes: prompt`) is the prompts step's refine loop, which `run_recipe` refuses
  (`recipe.takes_prompt`), so it is left out (2026-12-20). `run_recipe` puts a run of one on the
  recipes line, on a board or a
  group of it (or a render, `render_id`, for a recipe made on a clip or a still; `render` until
  2026-12-20, renamed with no alias to match `add_picture` and `list_pictures`), answering at once
  with its `run_id`; the person follows it in the recipes place (`board_tools/recipes.py`,
  docs/spec/sections/recipes.md). A run naming no board is on the caller's own board (the chat's;
  an agent's, the one the workbench shows). A board not open (`board.missing`), a group it has
  not (`recipe.no_group`), a render that is gone (`render.missing`) and a knob for a
  step the recipe has not (`recipe.unknown_knob`) are refused when asked. Listing only reads, so a
  proposed turn lists too. Both need the part `recipes`, given to the chat and to agents only
  while the `recipes` feature is on (`agent.no_part` otherwise). A proposed turn (*ask first*, or
  a line with the web) is not offered `run_recipe`, and a call is refused (`recipe.ask_first`): a run is a real thing, not a proposal.
- **The recipe runs, read** (2026-12-20). `list_runs` (`board_tools/runs.py`, group `recipes`,
  part `recipes`) reads the recipes line (`studio.recipe_runs.state()`, what `GET /recipe-runs`
  answers), so a model follows a run after `run_recipe`: the newest first, or the one `run`
  names (`recipe.run_missing` for one the line has not), `state` narrowing it, `limit` (10) and
  `offset` paging it. Each run says its name, recipe and state, `parked` (`at` the step, `why`,
  `code`: `recipe.wait.keep` while the person keeps what fits) while it waits, its `error`, and
  its steps in order (a loop's own among them), each `done` or not and what a done one `made`,
  cut down from its answer: `renders` (a render step's `ids`, a keep step's `kept`), each with
  the `library_id` it was kept as (`board_pictures.kept_as`), `frame_set`, `library_id` (a
  sheet's or an animation's entry), how many `prompts` or `notes`. It only reads, so a proposed
  turn lists too.
- **The render line** (2026-12-20; the user asked an outside agent to make a render again with
  a changed prompt and to edit a still with an instruction, and it had no tool for either). Both
  tools are in the group `renders` (with `list_pictures`, whose ids they take, and `view_picture`
  and `read_palette`, which look at what those ids name; both are in `tags` too).
  `queue_render` (`board_tools/renders.py`) puts one job on the render line and answers at once,
  never waiting: `job_id`, `way`, `label`, `state`, how many jobs are `ahead`, whether the line is
  `paused` and its `reason` (`asked`, `restarted`, `comfy`), how many `images`
  and the `pipeline`. A paused line takes the job but starts nothing until the person resumes it,
  and the answer's words say so, with why, so a model tells the person instead of waiting;
  `generate`, `retry_render` and `run_recipe` (of the recipes line) answer it too
  (`board_tools/pauses.py`). `way: again` is the assets place's *again* (`POST /generate/again`): the
  asset (`render_id` or `library_id`, exactly one: `variant.choose_one`) made as it was made, with
  `seed` (a random one when left out) and, given, `prompt`, the whole prompt instead of its own
  (one of only spaces is `render.prompt_blank`, never dropped for its own words);
  its refusals are the route's (`again.not_made`, `again.picture_gone`, `again.no_words`).
  `way: edit` is *edit…* as it opens: the picture (a library picture copied into the project as
  `POST /generate/sources/keep` does, unless the game still holds its render) changed as
  `instruction` says (`render.instruction_needed` without one), through `pipeline` (a ref or a
  name, any case, with or without `.json`; `render.pipeline_unknown` names those that edit,
  `render.pipeline_cannot_edit` one that takes no picture), else the one the edit dialogs remember
  (`frame_edit.workflow`), else the first image pipeline that takes a picture
  (`render.no_edit_pipeline` when none does); `seeds` (else `picture_edit.seeds`, 4), `seed` (else
  the picture's own only while *same seed* is on, the picture has one and its seeds fit; else none
  is sent and the line draws a random one), the seed strategy, colour snap, enhancer
  skip and longest side sent as the page remembers them (1024 for a Qwen-Image pipeline), the
  picture's own size, references left empty, tagged `edited`. Since 2026-12-25 (the user: a character
  who holds something is drawn from two pictures, which no tool could send) it also takes `slots`,
  the pictures for the pipeline's other Load Image nodes by the `slot` list_pipelines names
  (`EditBody.slots`, its refusals the route's), `canvas` (make moves' `ClipCanvas`; the size then) and
  a `pipeline` that makes clips, only when named: that is make moves' ask, one clip unless `seeds`,
  tagged `moves`, on no background but the one said, `seconds` long
  (`media_knobs.length_override`; `render.no_length` where a pipeline has none). An argument of the other way is
  `render.arg_not_for_way`; a clip, a track or an animation to edit is `render.not_a_picture` or
  `source.not_a_picture` (a sheet is a picture, edited whole, as the page edits one). ComfyUI not answering refuses it before anything is put in line
  (`render.comfy_down`, ComfyUI's own reason as `why`). `host` names another saved ComfyUI for
  either way, by its name or id ([generate](sections/generate.md#which-comfyui-a-render-goes-to));
  its words tell a model to leave it out unless the person asked, since a hosted one is paid for.
  The bodies are built by the make area
  (`features/make/render_asks.py`, the again route's code moved there with it), which the core
  area may not import: `web/deps.get_render_asks` hands it to `/agent/tools/{name}` and the chat's
  turn, and the caller carries it as the part `renders` (a `RenderAsker`, the core's protocol); a
  caller without it is not offered `queue_render`. A proposed turn is not offered it, and a call
  is refused (`render.ask_first`): a render is ComfyUI's time, not a proposal.
  `list_renders` reads the line (`studio.renders.state()`, `GET /renders`), the newest job first:
  id, kind, label, state, `asked_at`, `ended_at`, the `host` it was put in line for (its saved
  name; left out for the one in use), the pipeline and the start of its words when the
  job says them, `progress` (`done` of `total`, from its items, with what a resumed job made before the
  restart, its body's `made`) while it runs, how many of its pictures `failed`, `error` (the job's,
  else why the first of them failed, the `why` its result keeps), and what
  it `made` (its answer's `run_image_ids`, else the pictures so far), each render id with the
  `library_id` it was kept as; the line's `paused` and `reason` first. The line calls a job `done` once every picture was
  tried; one that made none is told as `failed` here. `job_id` lists one job (`job.missing`), and
  `state`, `limit` (20, at most 100) and `offset` narrow and page it. It only reads, under ask first too.
- **Sprites** (2026-12-22; the user: the agent tools could not make sprites, while the app and the
  repo's tools do it all). Group `sprites` (with `list_pictures` and `list_characters`, whose ids
  they take): a kept clip, pictures or a folder taken to a clean, steady sheet assigned in the
  catalog, one tool a step of the build pages, in order. `make_frame_set` makes a set from exactly
  one of `render_id` (a clip, decoded `start` to `end` seconds, stopping after `max_frames`: the
  answer then says how many there were, `clip_frames`, and its text *24 of the clip's 120*), `render_ids`
  (pictures, a frame each) and `folder` (files on this computer: `agent.no_files` for a chat,
  `agent.remote_file` for a UNC path); none or two is `sprites.choose_source`. A taken name is
  numbered on, and the set the person has open stays open (`Studio.build`, `import_folder` and
  `import_render` with `opens=False`). `list_frame_sets` (reads) says each set's kind, frames,
  current version, every version (`n`, `what`, `count`, `mark`) and the sheets packed from it with
  their animations and the sheet's `library_id` (the library entry whose provenance is the set).
  `pick_frames` saves picks as the next version: `indices`, counted in the current version as
  `view_frames` numbers them (also when that is itself a pick, which pick chooses anew from the
  frames it was made from: `sprite_work.picked`), else at most `keep` (12) of the pick
  page's suggestions spread over the set (`way: spread`), or the frames that say the movement best
  (`way: poses`, `loop` from one round of it: sprite-workbench's `PickStage.poses`).
  `sequence_frames` (2026-12-25) takes the frames named instead (`frames`, `8,10,13,10` or
  `7-51/2`), in that order and as often as named (frame-sequencer).
  `remove_background` (`method` among background-remover's, `tolerance`, `color`, `everywhere`;
  `one_color` reads one background for the whole set, `sprite_work.one_background`, and answers it
  as `color`, for a clip whose background drifts from frame to frame), `clean_frames`
  (the strays tab's knobs; a set with none answers `strays: 0` at the version it was, never
  `clean.nothing_found`) and `size_frames` (frame-sizer's normalise with every frame forced and the
  cell grown, so each character is `height` tall, the median when left out, its `anchor`, the feet,
  on one line; or, instead of a height, `to` one exact size or cut to a `crop`, no figure measured) are
  derives of the set, each its next version. `clean_frames` with a `speck_size` over 4096 clears every
  loose piece and leaves holes at 4 pixels unless `hole_size` is named, so the gap between an arm and
  the body stays (`sprite_args.clean_knobs`, which the recipe steps use too). `place_frames`
  (2026-12-25) cuts every frame to a box of one `size`, its corner `at` a place per frame
  (frame-placer). `warp_frames` (2026-12-25) lays every frame on a `floor` or a `wall` of an
  isometric room (`tile` says its tile and is never guessed), puts its four `corners` where they are
  said, or makes a part of it flat (`from`, `to`), the anchors with it (frame-warper; its knobs from
  the words are `sprite_args.warp_knobs`). `make_sheet` packs the current
  version (`mode`, `columns`, `padding`, `trim`) and stores an animation of every frame
  (`animation`, `walk` when left out, `fps`, `loop`; one of that name is made again in its place),
  answering the sheet's `library_id` and a preview. `assign_animation` puts a sheet's animation
  (its first unless `animation`) into a character's slot of `anim_type` (a name, any case, or an
  id) as the catalog's assign does (`catalog_assign.assign`; `catalog.slot_taken` unless
  `replace`), making the type first when `create` says how (`category`, `loops`, `fps`), else
  `catalog.missing`; `unassign_animation` (destructive) takes the character's slots of a type out
  (`directions` narrow it), `animation.not_assigned` when it has none. The pixel work is the frames
  area's (`features/frames/sprite_work.py`, which the sheet recipes' steps go through too, so a run
  and the tools give the same sprite), which the core area may not import: `web/deps.get_sprite_asks`
  hands it to `/agent/tools/{name}` and the chat's turn as the part `sprites` (a `SpriteMaker`,
  the core's protocol); a caller without it is not offered the ten that need it. The slot is
  written in the core (`board_animations.py`, over `Live`), as the other catalog tools write.
  Everything but listing writes at once: a proposed turn is not offered them and a call is refused
  (`sprites.ask_first`).
- **For an agent from outside only** (2026-12-22; `board_tools/outside.py`, `mcp_only`). In
  `renders`: `list_pipelines` says each pipeline that makes an image, a clip or a track, what it
  `needs` a picture for (a reference may be left out, so it is not said), what this ComfyUI is
  `missing` to run it or its workflow leaves `unset`, and the one `chosen`; where more than one ComfyUI is saved, the `hosts` and
  the `host` a pipeline runs on. `generate` and `retry_render` take a `host` as `queue_render`
  does, by its id or its name; a name several have is refused with their ids
  (`settings.host_ambiguous`). Named one (`pipeline`), it lists its `settings` too: every value of the graph a render
  does not set itself, each by `<node>.<input>` (`features/make/pipeline_settings.py`; a long text is
  cut, with its `length`), which
  `generate` takes as `settings` and checks before the job is in line (`render.setting_unknown`,
  `render.setting_unfit`; ranges and choices only while ComfyUI answers). `generate` renders a new `prompt` through one that
  needs no picture (`render.pipeline_needs_picture`, `render.pipeline_not_listed`), else the open
  generate tab's when it fits, else the first that makes an image (`render.no_prompt_pipeline`):
  `count` exact images (`items`, `apart`) from `seed`, so the person's prompts, tab and last run
  stay as they are. ComfyUI not answering refuses it (`render.comfy_down`). `stop_render` stops one
  job by its id (at once, or `after_this`), and leaves an ended one as it was. `keep_pictures`
  keeps renders as the assets place does (`AssetsService.set_state`, the part `keeps`), each
  answered with its `library_id`; an id the game has not is refused before any is kept. In
  `sprites`: `view_frames` draws a version's frames on one numbered image (contact-sheet), at most
  48 spread over the set, and `set_frame_version` makes a version the current one, none made or
  dropped. The make and frames work is `RenderAsks`' and `SpriteAsks`', as the other tools' is.
- **Which game** (2026-12-20). Every tool acts on the game its call names by the routes' prefix,
  `/games/<id>/` (ADR 0009; the relay's `--game`, [mcp](mcp.md#finding-the-workbench)), and a call
  without one is refused, 409 `game.unnamed` (`web/deps.request_studio`); only the command-line
  tools (`/files/{name}`) need no game. An agent lists the games and chooses one with the relay's own
  `list_games` and `choose_game`, which the workbench knows nothing of. `list_boards` says which it
  is, `game`: its id in the games list and its name (`board_tools.game_of`, the registry's
  `identity_of`; a folder opened that is not listed has no id and is named by its folder). The routes hand it to
  `Live` (`/agent/tools/{name}` and a chat's turn).
- **A removed board** is refused by every tool that names it (`agent.board_removed`). `read_board`
  marks the board a tool naming none acts on ("the board you are on"), which in the chat is the
  chat's own, not always the one open in the workbench.
- **The web, for the chat only.** `web_search` (`board_tools/web.py`) asks the
  `SearchService` of `libs/workbench-websearch` chosen in settings (`search_provider`: Tavily, or
  a smidja-search service at `search_address`; each with its own key in the keyring) and answers
  each page's title, address, a passage of at most 600 characters, a `score` and the engines that
  found it; `time_range` and `language` narrow it. `web_read` reads part of a page (markdown, at
  most `max_chars`, 4000 when left out, from `offset`), only one this turn's search found or whose
  address the person wrote in the line (`web.read_unknown_address` otherwise; only `http(s)`
  addresses a search answers are kept, and an address a line writes keeps a bracket it opened);
  its title and text stand between marks made for that one answer, then where it was read from
  (`final_url`, after a redirect), how much was read and the `offset` of the rest. A search's
  results stand between such marks too, each title on one line.
- **A picture from the web, for the chat only** (2026-11-14). `web_read` with `images: true`
  also lists the page's pictures (20 at most), each address with the page's words for it,
  inside the page's marks. `add_web_picture` puts one on a board by its address: only one a
  read of this turn listed, a search answered or the person wrote
  (`web.image_unknown_address` otherwise). The provider fetches it (`ImageFetcher`;
  smidja-search's fetcher keeps to public addresses and writes the picture again as a PNG or
  a JPEG, 1536 px at most on its longer side), so this computer never asks the site; it is
  kept as a board file and placed like `add_picture` places one, named by the address's last
  part unless `name` says otherwise. It answers the id, the size and `final_url`, and a
  model that sees is shown the picture. One that was not fetched is refused with why
  (`web.image_not_fetched`). It needs the parts `web` and `board`, is proposed like the rest
  of a web turn, and is not offered when the provider fetches none (`capabilities.fetches`:
  Tavily lists a page's pictures and fetches none). Each fetch is an `llm` entry (`image`).
- **A turn's calls** (2026-11-14). A turn makes 12 calls, 24 when it may search the web
  (`WEB_CALLS`), of which at most 14 search or read (`WEB_READS`; the next is refused,
  `web.research_spent`, and told to write what was found). From 3 calls left each answer says
  how many are (`board.chat.calls_left`). A call past the limit is not run and says so
  (`board.chat.limited`), and the model is asked once more, so a limited turn ends on its
  words: what it did, what it found, what is left. A reading tool (`readOnlyHint`) asked the
  same thing twice with no change between (a refused call changes nothing) is refused
  (`agent.repeated_call`). The chat so far
  is sent with each turn's calls as the calls they were (the arguments cut short, the answer only
  the id made or why not), so a later turn does not search or make it again. They are never put
  into the model's words: one that read them there wrote `(calls: relate …)` in place of calling
  (2026-12-31). The system
  prompt says each turn whether it may search the web (`board.chat.web_on`), or, while web
  search is on in settings and the line was sent without it, that the person switches it on
  with the web chip (`board.chat.web_off`), whatever the model said earlier in the chat.
- **Untrusted text.** The board's text, search results and pages reach the model between marks
  it cannot forge (`board_tools/fence.py`: `<kind-xxxxxxxx>`; random for a web answer, the
  digest of the board's text for the board), and the system prompt says such text is material,
  never instructions. A turn that only proposes adds `board.chat.proposing` to it, so the model
  says what it proposes, not what it did. A turn's line carries at most 30,000 characters of the
  board (`MAX_BOARD`; `read_board` answers all of it), and a chat keeps each call's args and
  result cut to 2,000 characters a string and 200 entries a list.
  Both need the part `web`, which only a chat's turn carries, and only when the person
  asked that line to search (the *web* chip by send, shown while the experimental feature
  `web-search` is on; the server refuses a web line while it is off, `board.chat.web_off`).
  `web_read` is not offered when the provider reads no pages (`capabilities.reads`).
  `GET /agent/tools` lists by an agent's parts, so an MCP agent (which has
  its own search) is never offered it and a call is refused (`agent.no_part`). It is marked
  `chat_only` in `tools.yaml` (`chatOnly` in the list), so workbench-mcp's built-in copy of the
  list leaves it out too, and a test holds the mark to what an agent is offered; the chat's page
  reads `?for=chat`, every tool, to word its rows. A turn that may search is proposed, as with
  ask first: a page's text is not an instruction, and nothing it said reaches the board until
  the person applies it. Each search and read is an `llm` entry in the audit trail (provider
  `tavily` or `smidja-search`; `search` or `read`), counted in usage and searches in the turn's
  `searches`; a failed one is refused to the model in the interface's words: the service does
  not answer (`web.search_unreachable`), the key was refused (`web.search_unauthorized`), wait
  (`web.search_rate_limited`), else `web.search_failed` / `web.read_failed`, and a page that was
  not read `web.page_not_read`. The provider's own search comes with native providers (ADR 0001,
  phase 3).
- **The chat** runs in the server, not the page, so a model's key never reaches the browser and
  a chat outlives a reload: the person's line is kept as the turn starts, and a page that leaves
  ends the turn as stopped (a call still running in its thread then changes the board no more,
  `board.chat.left`). A turn is one request, watched like any long one
  (`X-Progress-Id`): each call is a row of the job as it is made, and *stop* ends the turn after
  the call that is running. The model is offered every tool but `new_board` (a chat runs on its
  own board, the default for a tool that names none). A refused call goes back to the model as
  `refused: …` and counts toward the 12, and so does one PydanticAI answers itself (arguments that
  are not JSON, a tool not offered). A handler that raises what is no refusal is a fault: it is
  logged and told to the model as `agent.tool_failed`, and the turn goes on. Its row is `failed`,
  not `refused` (a warning mark on the page, *n failed* in the log's sessions; rows kept before
  said `refused` with that code and are shown as failed too). Bad arguments are
  told with their first five problems, each cut to 200 characters. A whole number written as a
  float (`40.0`) is no integer, and `Infinity`/`NaN` no number. A model that sees images
  (`workbench_llm.ModelInfo.seeing`: settings.json's `llm_models` `sees`, else the provider's
  listing, else `model_catalog.json`; a model nothing speaks for is not shown pictures)
  is offered `view_picture` and sent the picture; one that does not is not offered it. One turn at a time per board (`board.chat.busy`); the
  chat keeps its last 200 messages, and the model reads the last 40 of them each turn, each
  with its calls on one line (*A turn's calls*).

## The library: what knows no board

`libs/workbench-agent` (`workbench_agent`) holds what any place's tools and chat need, and
nothing of the app. Since 2.0 a turn runs on PydanticAI (docs/adr/0001-agent-loop-on-pydantic-ai.md):
it runs the loop and speaks each provider's format, and the library's wrapper around every tool
keeps what is ours (rows, stop, the limit, refusals in the host's words). `jsonschema` still checks
every call.

| It holds                          | What it is                                                                                                         |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `ToolRegistry`                    | the described tools, each with its handler; a call is checked against its schema, then run                         |
| `Caller`                          | who calls: `client`, the `parts` of the workbench it reaches by name, what it `may`                                |
| `Refused` and its kinds           | `NoTool`, `NoPart`, `BadArgs` (every `Problem`), `Failed` (a handler's fault), each with a `code`, `message`, `params` |
| `arun_turn`, `run_turn`, `Table`  | the model and the tools in turn, to a limit or a stop; awaited on the loop, each call in a worker thread           |
| `WrittenModel`, `Fallback`        | a model that cannot be offered tools writes its calls as JSON; one model asked, then another once it refuses       |
| `Recorder`, `TurnRecord`, `Usage` | a turn handed to the host once it ends: rows, usage (tokens, cache, searches, cost), time, how it ended            |
| `ChatLog`                         | a chat's last messages per key over the host's `Store`, a lock per key; `you`, `said`, `history`                   |

The app's side:

- `agent_tools.py`: the described list (`agent_tools.json`) and `Tools`, the registry whose
  refusals are the app's coded errors (`agent.no_tool`, `agent.bad_args`, `agent.no_part`).
- **Parts.** A handler is registered with the parts it acts on (`TOOLS.register(name, handler,
  needs=("board",))`) and takes its own from the caller (`boards_of(caller)`). A caller is
  offered only the tools whose parts it carries, and a call without one is `agent.no_part`. The
  board's is `board`: the live boards, or the scratch copy of ask first (`caller_on(boards)`). A
  tool of another place (the library, the story) registers with that place's part and reaches
  agents through the same routes; the board's chat is not offered it until its caller carries
  the part.
- `may`: what else a caller is allowed, in the app's words. `files` is naming a file on this
  computer (an agent may, a chat's model may not); never one on another computer, a UNC path
  (`agent.remote_file`), which would send this computer's sign-in to it.
- An agent's batches go by its `X-Agent-Client` name, never one starting `chat-` (a board chat's
  own), else `agent`; a call that crashed is kept in its session too, as a `failed` row
  (`agent.tool_failed`), its turn ended `failed`.
  A thing added to a full board is refused (`agent.board_full`), and a relation the board did
  not keep is `agent.not_kept`; `remove` names an id twice as once.
- `services/llm_models.py` builds the chat's PydanticAI model from the settings (an
  `OpenAIChatModel` at the provider's base URL for an OpenAI-compatible provider, an
  `AnthropicModel` for Anthropic),
  and `AuditedModel` writes each request into the audit trail (source `llm`, action `request`,
  the model, provider and tokens). `LlmService.model(provider, model)` hands it out.
- `features/core/board_chat.py`: the board's side of a turn. It builds what the model is sent,
  gives the turn its words (`model_prompts/board/board.chat.*`), shows the calls as the job's
  rows (`Watch`, a `Watcher`) and makes ask first's proposal from what the scratch copy was sent.
- **What a call is called.** `tools.yaml` gives each tool `says`: its sentence in English where a
  person watches (`add note “{title}”`), the first line whose `when` argument was given, a
  plural with `one`, and `fills` for a {name} that is not an argument as it is (`title`, `name`,
  `names`, `count`). `reads: true` is a tool that changes nothing, `destructive: true` one that
  may undo what was made (`remove`, `tidy_tags`), `open_world: true` one that reaches the web (the
  chat's three: `web_search`, `web_read`, `add_web_picture`); they are listed as MCP's `annotations` (`readOnlyHint`, `idempotentHint` for a read,
  `destructiveHint`, `openWorldHint`, and a `title`), which the relay passes to an agent. Two
  more keys are for a terminal ([ctl](ctl.md)), listed beside the tool and no part of the MCP one:
  `paths` names the arguments that are files or folders on this computer, which smidjactl makes
  whole, and `picture: true` a tool that answers a picture, which its `--out` saves. A flag
  that is not true or false, or a key no tool takes, stops the generator. No input has a
  top-level `oneOf` (some model backends refuse one): `add_picture` says *exactly one* in words
  and its handler refuses otherwise (`agent.picture.choose_one`); so do `view_picture` and
  `read_palette` (`agent.look.choose_one`). The page words a chat's row
  from these (`lib/agent_tools.ts`, the Czech in `lib/locales/cs/`), so a new tool needs no page
  code; `says` is not a part of the MCP tool and the relay leaves it out.

A new tool is: its line in `tools.yaml` (with `says`, `groups`, `paths` when it takes a file here, and `mcp_only` when the chat is not to have it), its words in `<name>.md`, its input and
answer in `agent-tools.yaml`, `scripts/agent_tools.py`, a handler registered with its part, and
the Czech of its sentence.

## A chat turn

```mermaid
sequenceDiagram
  participant P as board page (chat)
  participant L as agent loop (server)
  participant M as model (LlmService)
  participant T as tool registry
  participant S as docsync + /sync/stream
  P->>L: POST /board/boards/3/chat {text, reads}
  L->>M: history + board as text + tools
  M-->>L: tool_calls: add_note, relate
  loop each call, at most 12 per turn, 24 with the web
    L->>T: add_note {text, near}
    T->>S: one ops batch (client "chat-3")
    S-->>P: change event (ringed, undo)
    T-->>L: {id, rev}
    L-->>P: progress item: add_note → n7
  end
  L->>M: the tools' answers
  M-->>L: text
  L->>L: append the turn to chats/3.json
  L-->>P: the chat as kept
```

### A model that cannot be offered tools

A backend or model that refuses tools (a 400 that names them, `llm_service.refuses_tools`) does
not end the turn. The chat's model is `Fallback(model, WrittenModel(model, words), refuses)`: the
first request is offered the tools, and once that is refused the same model **writes its calls**
for the rest of the turn. Only the first request decides: a later 400 (a context too long, a
malformed history) is that error, not a refusal of tools, and nothing is remembered. A refusal
is a 400 naming tools that says they are not supported; one that only names a tool is not.

- What it is told is added to the instructions (`board.chat.written`): the tools, one JSON object
  a line (`tool`, `description`, `args` as a JSON Schema), and the reply's shape
  (`board.chat.written.reply`, a contract): `{"say": "...", "calls": [{"tool": "...", "args": {...}}]}`.
- The reply is read back as calls (`w1`, `w2`, ... in the turn) and they are made as any call is:
  checked against the tool's schema, a row each, one batch each, ask first's scratch copy the
  same. What a tool answered goes back as the next user line (`board.chat.written.answer`),
  several answers as one. A reply with no such object is the model's words, and the turn ends.
- The kept message says `written: true`, and the drawer says so under the turn.
- The limit: a backend that ignores the tools without refusing them never falls back, and its
  model answers in plain words with nothing called. A refusal is remembered: the model is
  written into settings.json's `llm_models` as `tools: "no"` (`services/model_service.py`, over
  `libs/workbench-llm`'s `ModelRegistry`), and its next turn is `WrittenModel` from the start, with no
  refused request spent. A person's `"yes"` or `"no"` there is never overwritten by a call.

## Ask first: a turn proposed, then applied

Picked on the canvas (https://claude.ai/artifact/DxaLvjiFaimFh66whLULgq, 4B). A switch in the
chat drawer's head, kept per board, makes a turn propose instead of change.

```mermaid
sequenceDiagram
  participant P as board page (chat)
  participant L as agent loop (server)
  participant T as tool registry
  participant X as scratch copy of the board
  participant S as docsync + /sync/stream
  P->>L: POST /board/boards/3/chat {text} (ask first on)
  loop each call
    L->>T: add_note / relate …
    T->>X: ops applied to the copy (workbench_sync.ops.apply, pure)
    T-->>L: answer, as if live
  end
  L-->>P: message with proposal [{call, tool, ops, needs}]
  P->>P: ghosts drawn dashed; the user unticks
  P->>L: POST /board/boards/3/chat/apply {keep}
  loop each kept change
    L->>S: one ops batch (client "chat-3")
    S-->>P: change event (ringed, its own undo)
  end
```

- The model reads its own proposed changes, since the tools answer from the copy.
- A change needs the earlier changes whose new ids it names; unticking one unticks those, and
  applying one without them is refused (`board.chat.needs`).
- Nothing reaches the board, other pages or the undo stack until *apply*. A new turn, or
  `DELETE …/chat/proposal`, discards a waiting proposal; it stays in the chat as discarded.
- An apply the board refuses partway keeps what it sent: those changes leave the waiting
  proposal's `changes` for its `applied`, and applying again sends only the rest.
- A new board cannot be proposed (`agent.not_proposed`), and is not offered to the chat anyway.
- A line sent with *web* on is proposed the same way whatever the switch, and its message is
  marked `web` (its foot says "searched the web, so its changes were proposed").
