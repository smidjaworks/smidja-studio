# Model prompts

What asset-workbench sends a model in its own words: the writer's system prompts, the user
messages its builders put together, the JSON reply contracts, and the words it adds to an image
prompt. They are *model prompts*, since "prompts" is already the make stage, the prompt library
and the place. They are kept as files, never as literals in the code.

- The library: `libs/workbench-prompts` (stdlib only; it knows nothing of the app or of models).
  Its README has the API.
- The app: `src/asset_workbench/model_prompts/` (base, not an area). `__init__.py` holds
  `PROMPTS` (a `Registry` over the files beside it), `render`, `json_reply` and `forge_parts`; the
  files are `<group>/<id>.md`.

## A file

```text
+++
id = "story.writer.system"
kind = "system"
target = "writer"
title = "quest steps: what the writer is asked"
hint = "The writer breaks a paragraph about a quest into steps."

[vars.max_steps]
type = "int"
sample = 12
+++
You help someone plan a video game's story. ... At most $max_steps steps; ...
```

- TOML front matter between `+++` lines: `id`, `kind`, `target`, `title` (required), `hint`,
  `editable` (default true), and `[vars.<name>]` with `type` (`str`, `int`, `list` with a
  `separator`), `sample` (required) and `required` (default true).
- The body is a `string.Template`: `$name`, `${name}`, `$$` for a dollar. Braces are plain text,
  so a JSON shape needs no escaping. Exactly one trailing newline is taken off, so a body is the
  literal it replaced, byte for byte.
- At load the body's variables must be the declared ones and every sample must render; a broken
  file fails the import of `model_prompts`, so the server does not start with one.
- No conditionals. An optional section is a prompt of its own (`motion.note`, `motion.keeps`, `writer.rules`), and
  the builder decides whether to add it and how to join the parts.

## Ids, kinds, targets

- An id is dotted by what it belongs to: `board.chat.system`, `chat.turn`,
  `story.writer.characters`, `motion.still`, `variant.original`, `song.rules`, `palette.clause`, `forge.method`,
  `refine.improve.system`, `likeness.question`, `tags.map.system`, `describe.preset.all`.
  The group folder is the first part (`writer/` holds what several writers share:
  `writer.answer_json`, and `writer.rules`, the user's rules as chat edit and the improve step
  both give them).
- What a tool says back to a model is a prompt too, since the model reads it: the board's chat
  (`board.chat.*`) has its system prompt, the turn with the board (`.turn`, `.with_selection`),
  a call refused or not run (`.refused`, `.stopped`, `.limited`), and what a model that
  cannot be offered tools is told instead: the tools as text and how to write a call
  (`.written`, with its contract `.written.reply`) and what a written call answered
  (`.written.answer`).
- `kind` says what the piece is: `system`, `message` (part of a user message), `question` (what
  a vision model is asked), `contract` (a reply's shape the code parses), `fragment` (words
  added to an image prompt), `rules`, `word`, and for prompt-forge's pieces `method`, `axes`,
  `model rules`.
- `target` says what reads it: `writer` (the writer's text model), `vision` (the describe
  pipeline's model) or `image` (an image model).
- A **contract** is `editable = false`, and only a contract is (`test_model_prompts.py`). The
  JSON replies share one lead-in, `writer.answer_json` (`Answer with one JSON object and
  nothing else: $shape`), and each has its shape (`board.chat.written.reply`, `chat.reply`,
  `story.writer.reply`, `refine.improve.reply`, `likeness.{compare,groups,add}.reply`,
  `tags.map.reply`); `json_reply(render, shape_id)` puts them together, and the builder joins it
  to its system prompt. The other contracts are `tags.format` (tags split on commas) and
  `describe.labelled` (the answer split into `label: text` lines).

## Variants

A variant is the same prompt for one case, its own file `<id>@<variant>.md`, with the same kind,
variables and `editable`. A render asks for a variant and gets the prompt itself when there is
none: `render("chat.kind", target)` is "a video" for `h3`, "a music" for `music`, "an image"
otherwise; `render("song.rules", song)` is the lyrics or instrumental mode's rules, and nothing
for an idea. Variant names are the caller's (a target model, a mode); the library never reads
them.

## Rendering

A builder takes a `Render` (`model_prompts.render`, or a fake) as it takes the model client, never
`PROMPTS` itself: `board_chat.build_messages(board, kept, text, chosen, prompts=render)`. The route
passes `model_prompts.render`. A render checks the values: every one declared, every required
one given, each of its type; a list is joined with its separator.

prompt-forge stands alone and does not know the library. Its `system_prompt`, `build_messages`
and `generate_variations` take `parts=` (`{"method": text, ...}`, the names in
`prompt_forge.system.PARTS`); the app passes `forge_parts(render)`, its `forge.*` prompts. They are
copies of prompt-forge's `resources/` today (a built-in forge's is its file after the front
matter), and `test_model_prompts.py` fails when they drift.

A forge the person imports (settings › LLM, `forges.py`; docs/spec/sections/prompts.md, Forges) has
no model prompt: the registry's ids are its files', fixed when it loads, so an imported forge is
read-only here and its own rules are what the writer is sent. A forge's words go only into
prompt-forge's system prompt for the writer, followed by its reply contract, and never into a turn
that offers tools (`tests/core/test_forges_stay_out_of_tool_turns.py`).

## Layers

The library's `PromptState` lays any number of override layers over the defaults
(`PROMPTS.state(user_layer, game_layer)`, each `{id or id@variant: text}`, the last on top). The
order a text is found in: the variant in the layers, the variant's default, the prompt in the
layers, the prompt's default. A layer is read as it is (a locked prompt's text, an unknown id's
and a text that does not check are ignored); `overrides_after(changes)` checks the changes, keeps
unknown ids (a newer version's) and keeps only what differs from what is under it. An override
may leave out a variable that is not required, never use one not declared.

The app keeps one layer, the user's: `settings.json`'s `model_prompts` (global, never per game;
user 2026-11-06). `web/app.py` hands `model_prompts.use_layer` the `PromptService`'s reader of it,
and `model_prompts.render` reads it on every call, so an edit reaches the next message with no
restart (a test server's fixture hands it `None` again as it stops). The settings form does not
take the key: `GET /model-prompts` answers every prompt's words (`title`, `hint`, `kind`, `target`,
`editable`), its text now, its `default` and `edited`; `POST /model-prompts` takes
`{changes: {key: text | null}}` (`services/prompt_service.py`), refused with `model_prompts.unknown`
(404), `.locked`, `.unknown_variable`, `.missing_variable` or `.bad_template`, nothing written. The
page edits them in settings › model prompts (`panels/model_prompts_section.tsx`, TODO canvas
2026-11-06, P1) and, after a change, builds its own pieces from the new texts
(`takeModelPrompts`).

## Tests

- `tests/core/test_model_prompts_golden.py`: the messages every migrated builder sends for fixed
  inputs, against `model_prompts_golden.json`, written before the move and never edited by hand.
  A change meant to alter what a model reads rewrites it (`AW_GOLDEN_WRITE=1`), and the diff is the
  review.
- `tests/core/test_model_prompts.py`: every file loads and renders, each id is used by the code
  (no orphans), contracts are locked, `forge.*` equals prompt-forge's resources.
- `tests/core/test_no_inline_prompts.py`: no `.py` of the app holds a system prompt constant, a
  system message with a literal, a JSON contract, "You are a" or a vision question constant.
  `NOT_YET` names a module not moved yet, with why; it is empty, and only shrinks.
- The e2e tests that pin exact strings (`test_song_prompts.py`, the board writer's) still pass.

## The page's own pieces

The page builds some of what a model reads itself: a side's view and the instruction for it, the
game's camera, the edit presets, a move's words, its ways and what its clip keeps, the missing
directions' clip note, what a clip's motion is drafted from, the board's describe question and
make's kind line, and the quick nudges (`view.*`, `edit.*`, `move.*`, `rotate.still`,
`board.describe`, `make.kind_line`, `nudge.*`). They are model prompts like the server's, and
`GET /model-prompts` hands every prompt's text and variables to the page. `lib/model_prompts.ts`
reads them once as the page starts (`app.tsx` waits for `loadModelPrompts()`) and
`modelPrompt(id, values, variant)` fills a text as the server does: `$name`, `$$`, a list joined by
its separator, a variable that is not required left empty. A value the prompt does not declare is
passed over (a move without a way is asked with one). A module-level list names a prompt's id
(`EDIT_PRESETS`' `prompt`, `KEEPS`' `prompt`) and reads its text when it is used, since every
import runs before the page's start has read them. `tests/core/test_page_prompts.py` pins each to
what the page wrote before they moved; the orphan check reads the page's `.ts`/`.tsx` too.

## Still to move

- The server is done. Describe's built-in presets take their default texts from
  `describe.preset.<id>` and stay editable through `describe_presets.json` (the refine loop's old
  fallback question was the `all` preset again, and is that preset now). The small block heads of
  the data lists a builder writes (`image 1:`, `frame 2:`, `picture 3:`, `look 1:`, `(nothing)`)
  are still in the code.
