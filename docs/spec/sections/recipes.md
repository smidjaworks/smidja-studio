# Recipes

## Purpose
A recipe is a named plan of steps run on the server: *asset from a board* reads a board or one
of its groups, describes its pictures, writes prompts from it into a generate tab of its own,
renders them and stops for the person to keep what fits; *walk sheet from a board* goes on from
the kept clip to a frame set, its picked frames, the background removed, its strays cleaned, one
size with the feet on one line (so the sheet plays steady), a packed sheet and a walk animation; *clip to sheet* is that tail on a kept clip; *pixel
clip to sheet* is a tail of its own for drawn pixels (below), *picture to game piece* the same cut
on a kept picture; *refine a picture* is the prompts
step's refine loop (render · describe · improve, round and round) as a recipe. A run is a recipe
made on something ("Ember · asset from a board" is the recipe on the Ember group) and names
its recipe. Recipes are universal: the planner (a model) and a person compose them from the
same steps, and a plan is kept as a recipe of the game by name.

Designed on the recipes canvas (https://claude.ai/artifact/LUH6hhmJEze6iMzBPcvJ91): rows A-F
(a run from the board), R (the planner writes the steps), L (refine as a recipe, one job line
under everything), V (the place, V2 picked 2026-11-08: a pipeline of steps across the top, the
chosen step's form below, the planner a band at the foot).

## What the person sees
- **The recipes place** (`panels/recipes/`, feature `recipes`, experimental and off until turned
  on in settings › features; between board and generate in the rail).
- **Runs as tabs** (`run_tabs.tsx`, recipes canvas https://claude.ai/artifact/7JQoA3uEUPRWQJxUM6GAJw,
  4A3 picked 2026-11-10): the shared `TabStrip` over the place, as generate's run tabs. *All runs*
  first (`fixed`, never closes), then a tab per run that goes or waits for you (it joins once; a
  closed tab stays closed) and per run opened from all runs, those waiting for you first; then the
  new run being set up. A run's tab says its name, the step it is on (or when it ended), a ring of
  its steps done with *2/5*, *waits for you* (`.k-wait`, warn) or its end state (`.k-failed` when it
  failed); its title the run's number among its recipe's (*run 2*) and when it started. × closes a
  tab, the run stays in all runs. *+ new run* opens *plan it from a line…* (the start page) or a
  recipe in the new run's tab. The run's state is said on its tab and the running step's under the
  step; the head no longer repeats it (the place said *running* three times before).
- **All runs** (`all_runs.tsx`): a `PageHead` (*all runs*, the count, *n going · m wait for you*, a
  `Segmented` *all / going / ended*) and a `ListRow` per run (`lead` the tab's ring) under *waits
  for you*, *going* and *ended*: its name and number, *step 3 of 5, write prompts* or what it ended
  with (the error when it failed), when it started or ended; *open* (filled when it waits for you)
  and *stop the run* until it ends (while it goes, waits its turn, waits for you, or stands
  *cut off*). With no runs on the line the tab is the start page.
- **A run a restart cut off** (`interrupted`) is a run on its way, not one that ended
  (`shared/recipe_runs.ts` `isLive`): it keeps its tab (which says *cut off* and the step it
  was on), is listed under *going*, its answered steps are ticked and the step it was cut off at
  says *cut off*; the head offers *stop the run* and *resume* (the line's resume: that run
  goes first, from that step), and the line is read as often as while a run goes.
- **A run that failed or was stopped** says so at the step it ended at (the first not
  answered): that step's note reads *failed* or *stopped* and its form is the one shown; the
  steps after it are still to come, as it never got to them (`model.ts` `stepState`). Its head
  offers **run again**: a new run of the same plan under the same name, from its first step
  (`POST /recipe-runs` with the run's steps and recipe), opened in its tab. An ended run never
  goes on from where it ended; a run a refine loop owns has no *run again* here.
- **A run ComfyUI did not answer** is cut off, not failed (`interrupted`, as after a restart,
  its head saying why): the line holds with `reason` *comfy*, the held note says *ComfyUI was
  not reachable for the run …, which goes on from the step it was on. Start ComfyUI again, then
  resume.*, and the jobs page's rows say *ComfyUI was not reachable*. *Resume* runs that step
  again; *stop the run* ends it and frees the line.
- **The held line's note** (`app/recipe_held_note.tsx`, the render line's `HeldLineNote` of
  `app/held_note.tsx`): while the recipes line is paused with runs waiting or cut off, a note
  over the project's steps (a refine loop runs on this line too) and over the recipes place says
  *Recipes are paused:* and why (the restart, the run it cut off by name, how many wait), with
  *resume* (`POST /recipe-runs/resume`) and *clear the line* (stops each run it holds). Both
  notes show in both places; when rendering is held too the recipes note says so (*resume
  both*), since a run that renders waits for the render line. The note reads the line itself
  (every 2.5 s while runs are on it, 5 s while none), whether or not the recipes place is on.
- **The head**: on a run's tab the run's name, its number, when it started (and the error when it
  failed) and its buttons at the right of the second line; on the new run's tab the recipe (a chip
  select, grouped *built in* and *yours*, with *start over* at the top) and what the run is made on
  (the whole board, or a group of it); *run the recipe* starts one and opens its tab, *stop the
  run* stops it. While an action on a run is asked (run,
  run the plan, then…, stop, go on) its buttons wait, so a double press starts one run; the run
  it answered shows at once. A run state the page does not know reads as itself.
- **The start page** (`start.tsx`, empty-state canvas https://claude.ai/artifact/GYP9EjbJUQtc4b6SCVWAb8,
  C picked 2026-11-09) is the all runs tab while the line has no runs, and the new run's tab with
  nothing chosen. The place opens on the newest run that waits for you, else one going, else all
  runs. A `PageHead` (*recipes*, the counts), the
  place's `EmptyState` (*what should the board become?*), the planner's box with *made on* and
  *plan it* (its one filled button; the plan opens the place as its draft, the exchange then told
  in the band; a plan that failed says why under the box), start lines as `Chip`s that fill the box, and *or open a recipe*: a `ListRow` per
  recipe (its steps' labels, what it runs on, its steps and runs) that opens it; when the recipes
  cannot be read, an inline `CouldNotLoad` says why with *try again* (desktop look canvas
  2026-12-04, A4). *Start over* comes back
  here.
- **The steps across the top** are the shared `Stepper`: each step's label, with what it gives
  (*gives notes*), *stops for you* or *running* under it; a done step ticked, the one waiting for you marked `!`. The
  chosen step's **form** sits below (`.rc-form`): its inputs drawn from the step's schema with the
  shared fields (a number, a text, a select, a switch; their labels in the page's words), an
  input an earlier step fills as a tag (`span.chip.info`, *from step read*), and *stop for me
  after it*. A number field left empty is no knob: the step's own value runs. *Read the board*'s form shows what it will
  read where the run is made on (pictures, notes, pages, colours, groups: `board_scope.ts`, the
  group and the groups inside it, as `_scoped` reads it; a board that cannot be read says so
  instead of counting nothing). Changed inputs are the next run's knobs;
  while a run is shown the form is read-only.
- **Made so far** (`.rc-side`) beside it, an inline `EmptyState` (*nothing run yet*) until a step
  answers: then a card per step that answered, in a line or two (the
  prompts, the renders as thumbnails), with *open the tab →* and *open assets →*.
- **While the run waits for you** a band under the strip (`WaitBand`: `.replace-ask.wait-band`, `.rc-parked` its margin)
  says which step and why (*keep what fits in assets, then go on*), with *open assets →* and
  *go on*. The line is read again every 0.7 s while a run is on it and every 5 s while none is
  (so a run an agent started shows up), not while the tab is hidden and at once when it is shown
  again (`shared/recipe_runs.ts`, `useRecipeRuns`).
- **The planner** is a band at the foot (`.rc-planner`, the board chat's look and its parts,
  `shared/agent_log.tsx`): a line (*say what to make, or change a step…*, Enter sends as in the
  chat, shift+Enter a new line; *plan it*, the start page's verb too) goes to `POST /recipes/plan`
  with what the run is made on and the plan as it is (the draft, else the chosen recipe's steps);
  a board or a group there is not is refused before the model is asked;
  a plan that answers after another recipe was chosen is told in the band but not made the
  draft. The model, offered the steps as tools in plan mode
  (`recipes/planner.py`: a call is written down as a step and answered with its id and what it
  gives, nothing runs), writes the plan. Its calls show as rows, its words under them, the
  plan's problems as a warning. The plan becomes the place's **draft**: the strip shows it (head
  hint *planned*), its knobs are edited like a recipe's, *run the plan* runs it as it is shown
  (`POST /recipe-runs`) and *save as a recipe…* names it among the game's (`POST /recipes`; a `question` dialog, its foot
  saying how many steps). The
  exchange lives on the page; the plan is what is kept. Prompts `recipes.plan.system`,
  `recipes.plan.turn`; the refused/stopped words are the board chat's; model use `recipes.plan`.
- **Then…** (canvas D1): after a run whose prompts were for a clip has kept one, the head offers
  the recipes made on a clip (*clip to sheet*); picking one runs it on the kept clip (`on.render`)
  and the place follows the new run.
- **In assets**, while a run waits to have its renders kept, a band at the head (`RunAskBand`,
  `shared/run_ask.tsx`; the `.replace-ask` look) names the run, says *keep what fits here, then go
  on*, and offers *open recipes →* and *go on* (canvas C2). After a loop's round (`recipe.wait.round`) both bands
  offer *another round* (`again`, the default) and *finish the loop* (`given: {again: false}`),
  and the head has *stop the run* for a run that waits for you. It reads the recipes line through the
  same `useRecipeRuns` (every 2.5 s while a run goes, 5 s while none does, never while the tab is
  hidden) while assets is open, and not at all while the recipes place is off.
- A run is a row of the jobs page while it is on its way ([shell](shell.md): going, with
  *open the run →* and *stop*; waiting its turn, with *take it off*; parked, under *waits for you*
  with *answer…*; and the line held after a restart, with *resume*): *open the run →* and *answer…*
  go to this place and open that run's tab (`shared/recipe_run_ask.ts`, taken by `useRunAsk` once
  the line has the run).
- A run is a line in the history rail too (`recipe` events: started, waits for you, ran,
  stopped, failed), and the tab it wrote prompts into appears in generate, named after the run, beside
  the tab the person is on, which stays the active one (`GenerateTabs.add`).

## State
- **Recipes** are the built-in ones (`recipes/builtin.py`, read-only) and the game's own in
  `.asset-workbench/recipes.json` (`recipes/recipes.py`, `Recipes`): `{id, name, takes, steps}`,
  `takes` one of `board`, `prompt`, `clip`, `still`.
- **A plan** (`recipes/plan.py`) is a list of steps `{id, step, args, stop}` or loops
  `{id, loop: {steps, until, max, stop_each}}`. An arg `{"from": "s1"}` is that step's answer
  (`{"from": ["s5", "s1"]}` the first that has one: how a loop feeds a round to the next);
  `stop: true` parks the run after the step (among a run's `knobs`, `stop` sets that, no arg). An
  arg left out or emptied stands at its schema's default (`Step.called`). `check_plan` refuses with every problem named
  (`recipe.plan_invalid`, each in `errors`: unknown step, bad `from`, wrong kind, loop limits);
  an entry naming `loop` is a loop whatever it holds (`plan.is_loop`, which the walk asks too), and
  a `step` that is not a name is an unknown step.
- **Steps** are registered by the areas that do them (`recipes/steps.py` `@step(id, gives,
  takes, stops, label, schema)`): `read_board` (core) gives a `reading`; `describe`,
  `write_prompts`, `render`, `keep` (make, `features/make/recipe_steps.py`) give `notes`,
  `prompts`, `renders`, `kept`; `extract`, `pick`, `remove_bg`, `clean`, `size`, `pack`, `animate`
  (frames, `features/frames/recipe_steps.py`, through `sprite_work.py`, which the agent's sprite
  tools go through too) take a kept clip to a frame set (`start` and `end`, in seconds, decode a
  span of it), its frames that stand out (the pick page's suggestions, spread over the clip, or
  with `way: poses` the frames that say the movement best, `loop` from one round of it), the
  background removed, the strays a cut leaves taken out (a set with none goes on as it is), every
  frame's character at one height with its feet on one line (frame-sizer's normalise, every frame),
  a sheet and an animation (`loop`), each through the build flow as the build pages save, never
  changing the set the person has open (`extract` names its set after the run, `-2` when that is
  taken, and `remove_bg`, `clean` and `size` each save the next version of the set they are handed,
  answering the set, its frames and the version; `remove_bg` takes `sample_from` (`top`: the colour is
  read off the upper edge alone, for what stands on the lower one), halo's `halo_width` and
  `halo_tolerance`, and `everywhere`, for a background far
  from the sprite's colours); a step that renders asks for the background in settings; `assign` (catalog) puts what
  was made into a catalog slot (a sheet as its first animation, an animation file by itself:
  `catalog_assign.assign`'s own rule, the page's and the agent's tool's too); the refine loop's `refine.*` (refine), which run only in a run
  their owner asks for (`steps.is_owned`): they are not listed nor offered to the planner, and
  check in no other plan. A step's `schema` is its
  args as JSON Schema, from which the page draws its form; an arg not in it is a link from an
  earlier step. A step that needs the person answers `Wait` and the run parks; its `parked`
  says where (`at`) and why, in English (`why`) and as a code the page words (`code`:
  `recipe.wait.keep`, `recipe.wait.look` after a step marked stop, `recipe.wait.round` after a
  loop's round, with `round`).
- **Runs** are jobs on the game's `recipes` line (`recipes/runs.py` `RecipeLine`, a
  `jobs/line.py` `Line`; `recipe_runs.json`): one at a time per game; their progress (answers by
  step, what is done, each loop's rounds, where it parked) is written after every step, so a run
  resumed after a restart or *go on* never makes a step's answer twice. A step's own jobs are
  named after the run, the step and the round (`StepContext.job_for`), so a resumed walk finds
  a render it already made, and each round's render is its own. *Write prompts* closes the tab
  it opened when the writing fails or the run is stopped. A step's own work takes
  its turn on the other lines (a render on the render line), so pausing or stopping that line
  holds the recipe too, and stopping a run stops the render it waits on. Pausing the recipes
  line itself (`POST /recipe-runs/pause`) holds the running run before its next step, and
  between a step's parts (`StepContext.check`: the board's pause on the run's own job), until
  the line is resumed; a run held so can still be stopped. A restart that leaves
  runs waiting or cut off opens the line paused (`reason` *restarted*), as the render line
  does: `POST /recipe-runs/resume` lets it go on, a cut-off run first, from the step it was on.
  A run that something else owns (a refine loop's session) is resumed there, never by the line.
  Stopping or removing the last run a restart held lets the line go (`Line._release_own_hold`):
  the hold was for those runs, and the next one asked takes its turn.
  A step that finds ComfyUI not answering (*describe* and *render* ask it first, and a render
  that loses it mid-way says the same) raises `comfy_batch.Unreachable`; the run does not fail
  for it: `Line.keeps_job` leaves it on the line `interrupted` with its `error`, the line
  pauses with `reason` *comfy*, no event is told, and resume runs that step again (the steps
  answered are kept, and their tab). A run something else owns fails as before. A run that
  ended is never resumed: the page runs its plan again as a new run.
  A line whose file cannot be written goes on in memory and logs it.
- **Events** `recipe` (workbench-events, version 2): `started`, `parked` (at a step; version 1
  said `waiting`, which on the line means waiting its turn, and is upgraded on read), `done`,
  `stopped`, `failed`, with the run's id, recipe and name. A run stopped while it is not walking (parked
  for you, cut off, or back in line after either) is told `stopped` too
  (`RecipeLine.stop_entry`); one taken off the line before it ever began is told nothing, as
  it was never told `started`.

## API
`GET /recipes` (the recipes and the steps as described), `POST /recipes` (save a plan by name),
`POST /recipes/remove`, `POST /recipes/{id}/run` (`on: {board, group}`, or `on: {render}` for a
recipe made on a clip or a still, `name`, `knobs` by step id; a recipe made on a prompt is the
refine loop's and is refused, `recipe.takes_prompt`, as is a clip recipe with no render,
`recipe.needs_render`, a board not open `board.missing`, a group the board has not `recipe.no_group`: `recipes.start_run`, which the agent tool `run_recipe` goes through too), `POST /recipe-runs` (a plan as it is), `GET /recipe-runs` (the line; the agent tool `list_runs` reads it too),
`POST /recipe-runs/go-on` (`id`, `given`: `kept` ids, `again` for a loop), `/stop`, `/remove`,
`/pause`, `/resume` (the line, as `GET` answers it). Codes `recipe.*`, and `line.not_parked`,
`line.running` as 409 ([errors](../errors.md)). A run is audited as a job (`RecipeRunner.run`,
its steps' calls under it); the routes are logged as requests, as any changing request is
([log](log.md)). Both removes answer `{removed: id}`.

## The pixel recipes
*Pixel clip to sheet* (on a clip) and *picture to game piece* (on a still), 2026-12-25: what a
game's scripts did with the command-line tools, as data (`builtin._hard_cut`). Nothing is resampled
smoothly and no figure is measured.
- The cut: `remove_bg` (`pixel`, `everywhere`, tolerance 48) on one colour for the whole set
  (`one_color`, read at `every` so many pixels of the edge; or `color`, named by the run), then two
  `clean` steps, `inside` (enclosed, tolerance 60, patches to 4000) and `edge` (tolerance 90, to 400).
  Both clean with the colour the cut answered, not each frame's own: a clip's background drifts, and
  the two differ by some pixels a sheet.
- Before it, `sequence` (`frames`) or `one_frame` (the picture as a set of one); after it `shadow` (a
  drawn shadow's `color`), `place` (`size` and `at`, corners with a space between) and `cell` (`crop`,
  `after`, `room`, then `to` with its `fit`, or `width`, or `height`: one of the three). Each passes the set on as it is when a run names nothing, so
  one recipe serves a walk and a jump. `pack` takes `columns`.
- *Picture to game piece* has `lay` (the step `warp`: `floor`, or `wall` with `wide`, and the `tile`)
  between its size and the pack, for what is drawn flat. It tilts and shrinks in one go, so such a
  run leaves the size out: a drawing shrunk before loses twice.
- An arg of a built-in that is None is one a run is meant to give: `list_recipes` names it.

## Code
- `src/asset_workbench/recipes/`: `steps.py`, `plan.py`, `planner.py`, `runs.py`, `recipes.py`, `builtin.py`.
- `src/asset_workbench/jobs/`: `line.py` (the line any long job is on), `lines.py` (a studio's).
- `features/core/recipe_steps.py`, `features/make/recipe_steps.py`, `features/frames/recipe_steps.py`,
  `features/catalog/recipe_steps.py`, `features/make/routes/recipes.py`,
  `features/refine/refine_runner.py` (`refine_recipe`, the `refine.*` steps).
- Tests: `tests/core/test_job_line.py`, `tests/make/test_recipes_engine.py`,
  `tests/make/test_recipes.py`, `tests/core/test_recipe_tools.py` (the agent tools), `tests/refine/test_refine_runner.py`,
  `tests/e2e/make/test_recipes_place.py`, `tests/e2e/make/test_recipes_held.py`.

## Left to build
*walk cycle* (an H3 clip from a kept still), the history rail's own live
card for a run (canvas C1; today the run's job shows there like any job), a run made on a clip or
a still from the place (today the place runs recipes made on a board; a clip recipe runs from a plan or an agent).
