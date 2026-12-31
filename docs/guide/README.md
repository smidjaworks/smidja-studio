# The guide

The user documentation: an overview, one page per section of the app, one per tool, one of
examples, and the guide's runs (a video each, step by step). It has one source, this folder,
and two readers: the app serves what it builds in its guide drawer and its **?** popovers, and
the project site ([`site/`](../../site/README.md)) carries a copy of it
([ADR 0003](../adr/0003-one-guide-in-docs-guide.md)).

```
docs/guide/
  src/              the pages, markdown written by hand: app-<section>.md, tool-<tool>.md, guide.md
  build.py          the generator (stdlib only): src/ -> html/, and the site's copy
  style.css         the pages' base stylesheet (tokens, bar, buttons, cards, foot), by hand
  docs.css          the docs pages' own rules (the booklet: paper, page numbers), by hand
  figures/          pictures the examples page shows that no tracked file holds, and the pages' stills
  media.py          a recorded run -> media/<run>.mp4 and a still per step
  pick_figures.py   the pick page's figures: real picks of a clip, drawn as strips
  media/            the runs' clips and stills
  runs/<run>/       each run's recording, scenario.yaml (the demo-record skill)
  html/             what build.py writes; never edit it
    docs/*.html       the pages, and docs.css
    style.css         copied from style.css
    assets/logo.svg   the app's logo (apps/asset-workbench/branding/)
    assets/docs/      the pictures the pages show, copied from where git holds them
    assets/guide/     the runs' clips and stills, copied from media/
    help.json         every help line, by "<page>#<heading id>"
    search.json       every section of the app's and tools' pages and every run, with its words
```

## Building

`html/` is committed, since neither the site nor the app builds it. After changing a source,
regenerate and commit the result with it:

```powershell
python docs/guide/build.py           # rewrite what changed
python docs/guide/build.py --check   # exit 1 when a file is stale (also runs its doctests)
```

`scripts/affected-tests.py` runs the check when anything here, the site's copy or a tool's
examples changed, or the models' licences (asset-workbench's `model_licences.json`, which the
licence tables are written from), and always with `--all`; a change under `src/` or `html/` also
runs asset-workbench's tests that read the built guide (`tests/ui/` and the `page` mark).

`build.py` writes `html/` and the site's copy of it: `site/docs/`, `site/assets/docs/`,
`site/assets/guide/` and `site/style.css`, byte for byte what it wrote into `html/`. A static
host serves `site/` as its root, so the site cannot link up into `docs/guide/`; the copy is the
least bad way to keep one source. Never edit the copy: `--check` fails on it like on `html/`.
`help.json`, `search.json` and the logo stay out of it (the site keeps its own logo).

| page                    | made from                                                          |
| ----------------------- | ------------------------------------------------------------------ |
| `docs/index.html`       | the generator itself (`GROUPS`, `TOOLS`, the map's `MAP_IN`/`OUT`) |
| `docs/guide.html`       | `src/guide.md` and the media in `media/`                           |
| `docs/app-<name>.html`  | `src/app-<name>.md`                                                |
| `docs/tool-<name>.html` | `src/tool-<name>.md`                                               |
| `docs/examples.html`    | every `tools/*/examples/README.md`, plus the pictures in `FIGURES` |

## Writing a page

The repository has two sets of documents. The specs, the design system, the ADRs and the
READMEs are written for whoever changes the code, people and agents alike: terse, exact, full of
names. The `src/` pages here are the other set, written by hand for someone using the app who
has never seen the code, and they read differently on purpose:

- **Speak to the reader as "you".** Open a page with what the place is for and when you would
  come to it, then go through what you do there in the order you do it. Keys and options come
  after the tasks, not instead of them.
- **Full sentences, short paragraphs.** Say why a setting matters and what happens when you
  leave it alone. Keep a list for what is a list (keys, steps, a set of choices); a row of
  fragments joined by semicolons is a paragraph not yet written.
- **Everyday words.** A word the app shows (frame set, pipeline, seed, anchor) is explained
  the first time a page uses it. What the app writes on a button or tab stays exactly as the
  app shows it, in bold.
- **A page stands alone.** It tells the whole of what a user needs and links only to other
  pages here and to the guide's runs, never to a spec, a README or source: the build stops on
  such a link. The spec is where you learn what to write, not where the reader is sent.
- **Still true:** present tense, no superlatives, no design-board references, no code names
  (files, routes, components, preference keys).

A change a user would notice updates its `src/` page in the same commit. A new section in
`GROUPS` or tool in `TOOLS` needs its page; the generator stops without
one, and on an option of a tool's command line its page never names. `GROUPS` follows the app's rail (make, kept, plan, then what is around every place); a
section that lives inside another in the app (the frame places under build, disk and godot under
game) is listed in `NESTED`, so the side list nests it and the map leaves it out.

**Page ids keep their old names.** A page is named after its section's id, not its title: the
sheet place's page is `app-pack.md` and the layers place's `app-compose.md` (titled *Sheet* and
*Layers*), pick, now an action of edit, keeps `app-pick.md`, and the frame sets chip of the assets
keeps `app-framesets.md`. `lib/nav.json`'s `guide.page`, `app/steps.ts` and every ?'s anchor name
them so; renaming one means renaming it in all of those and in `GROUPS`, with nothing to redirect
an old link.

A link names another page's source (`app-pick.md`, `guide.md#make-her-dance`, and `index.md` for
the overview, which has no source of its own). The tools' examples, which the examples page is
built from, may link into the repository: such a link goes to GitHub, `blob/main` for a file and
`tree/main` for a folder, and must name something git holds (the build stops otherwise, as it does on a link to a page or a
heading that is not there). A picture is copied only when git tracks it, so the docs never point into an
untracked `out/`.

### Clips

A task is sometimes shown faster than told. A page can carry a short clip of it, 20 to 40
seconds, on a line of its own under the paragraph that tells of the task:

```markdown
![the wand and the lasso on one frame, 28 seconds](../media/edit-select.mp4)
```

The words before the length are the caption; the length is shown beside it. The clip and its
poster (`<clip>-1.jpg`) come from `media.py` like a run's and must be in git; the build stops on
one that is missing or says no length. A clip that is heard says so in the same line
([Sound](#sound)). Keep a clip to one task: when its flow changes, that one
clip is recorded again, not a run (*The runs' media* below; a clip's scenario lives in
`runs/<clip>/` too, with one caption scene).

### Pictures

A page can show a still of its place where the picture carries the explanation, on a line of its
own under the paragraph it belongs to:

```markdown
![the sheet place: the settings on the left, the preview of the packed frames on the right](../figures/place-sheet.png)
```

The file lives in `figures/` as `place-<place>.png` and must be in git (an untracked picture is
left out, its alt shown as text). Take it at 1440×860 in plum dusk on the guide's game, cropped to
the part the paragraph is about; the alt says what is to be seen, for whoever cannot see it. One
still a page is plenty: it goes stale with the place, so retake it when the layout moves.

### Help lines

A setting's **?** in the app (`HelpTip`) says one or two sentences and opens the guide at its
section. Those sentences are written once, here: the section opens with a help line,

```markdown
#### Seed scope

> help: How often the seed changes: for every image, once for each prompt, or once for the whole run.

Choose **image** and every picture gets a seed of its own ...
```

The page shows it as the section's first paragraph; `build.py` also writes it to `help.json`
under `app-generate#seed-scope`, which the app serves at `/guide/help.json` and the ? shows. A
help line is one line of plain words (no markup: the popover shows text), right under its
heading, and reads as well alone in the popover as atop the section; the rest of the section goes
on from it without saying it again. The build stops on a help line anywhere else or with markup.

- A **?** names its section as a literal, `guide={{ page: "app-generate", anchor: "seed-scope" }}`.
  `tests/ui/test_guide_places.py` fails when a page or heading the app names is not in the built
  guide, or a ?'s section has no help line.
- **Renaming a heading** changes its id (`#### Send it as a picture` is `#send-it-as-a-picture`)
  and breaks every ? and link to it: search asset-workbench's `ui/static` for the id first.
- **Czech.** The help lines are translated in asset-workbench's `lib/locales/cs/help.js`, below
  its mark, keyed by the English as every word of the page is ([i18n](../spec/i18n.md)). A changed
  help line is a changed key: write its Czech in the same commit. The test fails while the lines
  there and the guide's disagree, either way.

### The guide's own shape

The guide is written in its own shape: a `#` title, a short intro, then chapters. A chapter is
a `##` heading with only runs under it; a run is a `###` heading, the run's video as
`![what it shows, N seconds](../media/<run>.mp4)` (the length goes in the run list), and
numbered steps that start with their time in the video, ``1. `0:04` **Pick frames.** ...``.
A step that happens in a place of the app names it after the time, ``1. `0:04` `→ edit`
**Pick frames.** ...``: the place's id in the app's `lib/nav.json`, or `settings`. Inside the
app the step then carries a button, *open edit →*, which goes to that place with the guide
kept open beside it; the site, with no app to open, hides it. A step about the title bar or
a dialog names none.
The page has no docs side list: the runs stand listed by chapter beside the run shown, with the
intro under them. Without its script every run stands one under the other with each step's
still; with it one run shows, the one the address names, and a step plays the video from its
time. A line out of that shape stops the generator.

### Sound

Most runs are silent and their players start muted. A run that is worth hearing says *with sound*
in its video's words:

```markdown
![Make her speak, 62 seconds, with sound: three lines written, recorded and picked](../media/make-her-speak.mp4)
```

Its player is not muted and a line under the video tells the reader it is heard. Nothing plays by
itself: a video starts when its play button or a step's time is pressed, sound or not. The words and
the file have to agree, so the build stops when a line says *with sound* over a silent mp4, or an mp4
has a sound track its line does not name. What is said stands in the captions too: a guide is often
read with the sound off.

The sound comes from the app's own files, since a headless browser's cannot be recorded. While it
films, `record_demo.py` notes each audio and video element that is heard, when it starts and when it
stops, and saves the file it plays in `sounds/` beside the video; the manifest's `sounds` say where
in the finished video each belongs. `media.py` lays them in there, evens the whole out to -16 LUFS
with one gain, so a whisper stays quieter than a cheer, and writes AAC at 128 kbit/s. A recording
that played nothing makes a silent mp4, as before. A sound that starts in a scene with a `speed` is
left out, with a note: let the page play only in scenes at their own speed.

## The runs' media

The guide's media in `media/` are one run each: `<run>.mp4` and a still per step,
`<run>-<n>.jpg`. Each run is its own recording (`runs/<run>/scenario.yaml`). *Before you
start* comes first: it shows the settings for ComfyUI and the LLM on an empty game of its own and
leaves nothing behind, and *a board for a cast* follows the catalog run, on a new game of its own
too (its layout follows where the model puts things: look at every still after a take). *On the
edit page* is last, on a copy of Sora's game (`J:/smidja-demo/sora-guide-edit`), opened in place:
copy it afresh before each take. Each run between carries on in the game the one before it made:
*start on the board* starts a new game, which is then copied to `J:/smidja-demo/sora-guide`; the
runs after it open that folder in place, so back it up before a take (a take changes it). Open
only that folder as the game: a backup opened as a game of its own lists its renders a second
time under its own name. Record each with the `demo-record` skill, in this order, then copy it
in; the script prints each step's start time for `src/guide.md`. The runs are filmed in the
Smidja Studio window (`--window`: `apps/desktop-shell/Smidja Studio.exe`, built by
`task shell:build`, on the page this checkout serves), since the window is the way in the
guide describes. The window must not be running already, the screen must stay unlocked and
nothing may cover the window while it films: ffmpeg films that part of the screen.

*Make the character* starts from a picture that exists already: Sora in a white and silver outfit
(an earlier render of her), imported into the assets and recoloured there with the bar's **edit**
on qwen image 2.1. **import…** opens the system's file window; a take answers it with the file
`DEMO_PICK` names (the window run never shows the file window). The edit is asked for on green, since
the dance is cut out of it later, and it skips the pipeline's prompt enhancer, as the bar does unless
told otherwise: with it the same edit took most of an hour here and came back in other colours. Its
seed is new each time, so look at her before you go on.

The takes of 2026-12-20 (runs 0-8 but the window run, and the clips), of 2026-12-21
(the edit run and the clips again) and of 2026-12-31 were filmed headless,
not in the window, since nothing may open a window on the desktop and Windows Sandbox reaches
neither ComfyUI nor the LLM's key. A small wrapper outside the repository ran `record_demo.py` with
the page told it stands in the window (a stand-in `chrome.webview` that answers nothing, so the page
draws the window's title bar and buttons as the frameless window does), the copied home's web
search and sound features off and its update check never (none of them answered, and the status bar
would have said *1 more needs a look*), and `DEMO_PICK` answering the page's file chooser.

*Give her a voice* and *make her speak* are filmed on a copy of the game the catalog run left
(`J:/smidja-demo/sora-guide-voice`), the second in the game as the first left it, with smidja-voice
serving at `http://127.0.0.1:8645` and the graphics card free. Voices and takes come out new every
time, while the scenarios say which one is used: listen to all of them (`sounds/` beside the video),
look at what the app heard in each, and film again, from a fresh copy, until the named one is the
best. Pitch is worth measuring when nobody can listen: a grown woman's voice is about 180 to 300 Hz,
and *bright*, *high* and *young* in one description give a squeak of 450. Both say *with sound*
([Sound](#sound)).

```powershell
$rec = "uv run --project apps/asset-workbench --with pyyaml python .claude/skills/demo-record/scripts/record_demo.py"
iex "$rec -o J:/smidja-demo/setup docs/guide/runs/before-you-start/scenario.yaml --window"
iex "$rec -o J:/smidja-demo/window docs/guide/runs/the-window/scenario.yaml --window"
iex "$rec -o J:/smidja-demo/board docs/guide/runs/start-on-the-board/scenario.yaml --window"
cp -r J:/smidja-demo/board/run/project J:/smidja-demo/sora-guide
iex "$rec -o J:/smidja-demo/character docs/guide/runs/make-the-character/scenario.yaml --window"
iex "$rec -o J:/smidja-demo/board2 docs/guide/runs/more-of-the-board/scenario.yaml --window"
iex "$rec -o J:/smidja-demo/dance docs/guide/runs/make-her-dance/scenario.yaml --window"   # a paid render
iex "$rec -o J:/smidja-demo/sheet docs/guide/runs/sheet-and-animation/scenario.yaml --window"
iex "$rec -o J:/smidja-demo/catalog docs/guide/runs/into-the-catalog/scenario.yaml --window"
cp -r J:/smidja-demo/sora-guide J:/smidja-demo/sora-guide-voice
iex "$rec -o J:/smidja-demo/voice docs/guide/runs/give-her-a-voice/scenario.yaml"
iex "$rec -o J:/smidja-demo/speak docs/guide/runs/make-her-speak/scenario.yaml"
iex "$rec -o J:/smidja-demo/cast docs/guide/runs/a-board-for-a-cast/scenario.yaml --window"
cp -r J:/smidja-demo/sora-guide J:/smidja-demo/sora-guide-edit-src   # as the sheet run left it
cp -r J:/smidja-demo/sora-guide-edit-src J:/smidja-demo/sora-guide-edit
iex "$rec -o J:/smidja-demo/on-the-edit-page docs/guide/runs/on-the-edit-page/scenario.yaml --window"
python docs/guide/media.py J:/smidja-demo/setup before-you-start
python docs/guide/media.py J:/smidja-demo/window the-window
python docs/guide/media.py J:/smidja-demo/board start-on-the-board
python docs/guide/media.py J:/smidja-demo/character make-the-character
python docs/guide/media.py J:/smidja-demo/board2 more-of-the-board
python docs/guide/media.py J:/smidja-demo/dance make-her-dance
python docs/guide/media.py J:/smidja-demo/sheet sheet-and-animation
python docs/guide/media.py J:/smidja-demo/catalog into-the-catalog
python docs/guide/media.py J:/smidja-demo/voice give-her-a-voice
python docs/guide/media.py J:/smidja-demo/speak make-her-speak
python docs/guide/media.py J:/smidja-demo/cast a-board-for-a-cast
python docs/guide/media.py J:/smidja-demo/on-the-edit-page on-the-edit-page
python docs/guide/build.py
```

*Make her dance* renders its clip on Comfy Cloud, a paid render of about a minute, so probe its
steps on a copy of the game first. The prompt is typed in full and the seed is fixed; the clip still
follows her picture, which is new with each take of the run before. Pick finds the round by itself:
measure it before you keep the take (the frame after the round should differ from its first by less
than two neighbours do; here 7 against 31). The clip and its raw frames stay out of the repository;
the screen recording and the cut sprites are what may go in.

*Sheet and animation* cuts at tolerance 96, which suits this clip's green (`#1cb706`): lower leaves
green between her strands of hair, 112 takes pieces out of the microphone. The pinholes 96 makes
there are filled by the strays step. The colours step needs a group called *green*; when another
clip gives none, leave the step out.

The takes of 2026-12-31 worked on copies outside `J:/smidja-demo`, one copy of the game kept after
each run, so any run can be taken again from the game the one before it left.

The edit run and the edit clips (`edit-background`, `edit-select`, `edit-anchors`) click points
on the canvas, measured at the scenario's viewport: measure them again from a screenshot when
the editor's layout moves, or the clip and with it her pose. Each takes a fresh copy of the game
after the sheet run (`sora-guide-edit-src`), whose sora-dance is at v5: v2 is the
24 picks on green, v3 their cut, v4 the strays taken out, v5 the art size. The edit run and
`edit-background` go back to v2 and cut again, as v6; `edit-select` works on v3, where slips of the
green are left, and `edit-anchors` on v4. The slips are small, so the wand's scenes zoom in: `hover`
moves only the drawn cursor, so a click on the picture comes before the `scroll`, and from there on
a point is the frame's pixel times the zoom (400% after five steps).

Run 0 shows settings' **workflow folder**, a path with the user's name in it, and the window
run's **about the app** shows the checkout it was filmed from (its version and Python lines),
which an installed copy never shows. Both are blurred in the take before `media.py` copies it in,
for the frames that show them (measure them again after a new take; a box under 36 pixels tall
takes a blur radius under 8):

```powershell
ffmpeg -i before-you-start.unblurred.mp4 -filter_complex "[0:v]crop=770:30:334:583,boxblur=7:3[b];[0:v][b]overlay=334:583:enable='between(t,6.84,12.05)'" -c:v libx264 -crf 16 -an before-you-start.mp4
ffmpeg -i the-window.unblurred.mp4 -filter_complex "[0:v]crop=320:24:326:272,boxblur=5:3[a];[0:v]crop=420:24:326:337,boxblur=5:3[b];[0:v][a]overlay=326:272:enable='gte(t,17.1)'[v1];[v1][b]overlay=326:337:enable='gte(t,17.1)'" -c:v libx264 -crf 18 -an the-window.mp4
```

A run that starts on edit starts at `/?stage=edit`, never `/#/projects/edit`: in the window the
page is already loaded, a hash alone does not load it again, and the app's own return to the
place it was last in can win.

Record into a short folder outside the repository (`-o`): the page's toasts show where files
were written, and that path ends up in the video. A new file in `media/` needs `git add` before
`build.py` will use it.

`figures/` holds what the examples page shows of a tool whose example writes it only into its
untracked `out/` (`stage-cutout.png` is `tools/background-remover/examples/out/cutouts/frame_000005_t0.208s.png`,
`stage-pixel.png` is `out/pixel-hard.png`). Replace one when its example changes; run the tool's
`examples/run.ps1` to make them. The pick page's `pick-fox-*.png` are what `pick-frames` keeps of
a short clip with and without skipping blur, drawn by `pick_figures.py` (its docstring
has the commands); draw them again when frame-picker's picking changes, and the page's numbers
with them.

## In the app

asset-workbench serves `html/` read-only under `/guide/` (`features/core/routes/guide.py`): in a
checkout from this folder, in an install from the copy `installer/build.ps1` puts in the package.
It reads the files and never imports or runs anything from here. A page goes out without its
Google Fonts links.

The guide drawer and the guide place show a page through one frame
(`ui/static/panels/guide_frame.tsx`), which dresses the page it loads, and so knows a few of the
guide's names. Keep them, or change both sides:

- `ui/static/guide_frame.css` hides and adjusts the guide's frame by its classes: `.bar`, `.foot`,
  `.doc .source`, `.wrap.docs`, `.wrap.guide` and `.doc h1`-`h4`. The pages are drawn as the site's
  instruction booklet, cream paper on the plum desk; `docs.css` names the paper's colours as its
  own tokens (`--paper`, `--paper-deep`, `--ink`, `--ink-muted`, ...), and `guide_frame.css` sets
  them to the app's panel tokens and lays the sheets flat, so the drawer keeps the app's theme.
- `FRAME_TOKENS` in `guide_frame.tsx` sets the app's theme on the page by the tokens
  `style.css` declares (`--bg-app`, `--text-body`, `--accent-brand`, `--font-ui`, ...): the guide
  and the app name their colours alike, so the page takes the app's theme. A token renamed here
  is one the drawer no longer sets.
- `TITLE_TAIL` in `guide_frame.tsx` strips ` · Smidja Studio docs`, what `build.py` puts after a
  page's name in its `<title>`.
