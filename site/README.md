# site

The public project page: what Smidja Studio (asset-workbench) is, the nine tools under it, how to
start, and links into this repository. One static page, plain HTML and CSS, no build
step. It is not published yet; any static host can serve the folder as it is (GitHub
Pages' "deploy from a branch" serves only `/` or `/docs`, not `site/`).

The design is board E of the project-page canvas (2026-10-24): the pixel direction in
plum dusk, asset-workbench's everyday theme. The colour tokens at the top of `style.css`
are plum dusk's values from [`docs/design/README.md`](../docs/design/README.md); change
them there first, then here.

## Preview

```powershell
python -m http.server -d site 8000   # then open http://127.0.0.1:8000
```

Opening `index.html` straight from disk works too.

## Where the media come from

`docs/demos/` and the examples' `out/` folders are not tracked, so the page keeps
copies. Replace a copy when its source changes.

| file                      | source                                                                                      |
| ------------------------- | ------------------------------------------------------------------------------------------- |
| `assets/hero.mp4`         | a montage cut with ffmpeg from the six Sii runs (1-6), ten 4.8 s pieces with 0.3 s fades    |
| `assets/hero-poster.jpg`  | frame at 2 s of `hero.mp4` (`ffmpeg -ss 2 -i hero.mp4 -frames:v 1 hero-poster.jpg`)         |
| `assets/stage-frame.png`  | `tools/background-remover/examples/input/frame_000005_t0.208s.png`                          |
| `assets/stage-cutout.png` | `tools/background-remover/examples/out/cutouts/frame_000005_t0.208s.png`                    |
| `assets/stage-halo.png`   | the same input frame through `remove-background -m halo -t 24`                              |
| `assets/stage-pixel.png`  | `tools/background-remover/examples/out/pixel-hard.png` (the examples page only)             |
| `assets/fox-walk.png`     | `tools/sprite-packer/examples/out/fox-walk.png`                                             |
| `assets/fox.gif`          | `tools/animation-builder/examples/out/fox.gif`                                              |
| `assets/logo.svg`         | `apps/asset-workbench/branding/smidja-studio/smidja-studio-logo.svg`                        |

The `out/` files are what each tool's `examples/run.ps1` writes; run it to make them.

`assets/places/<place>.jpg` are the windows of the page's places section (board, recipes,
generate, pick, edit, sheet, assets, catalog): the running app in plum dusk at 1440x860, on the
guide's game, saved as JPEG (`ffmpeg -i shot.png -q:v 3 <place>.jpg`). Take them again when a
place's look changes. A place added there needs its tab and its panel in `index.html`; without
the page's script the panels stand one under the other.

The guide's media in `assets/guide/` are one run each: `<run>.mp4` and a still per step,
`<run>-<n>.jpg`. Each run is its own recording (`guide-runs/<run>/scenario.yaml`). *Before you
start* comes first: it shows the settings for ComfyUI and the LLM on an empty game of its own and
leaves nothing behind, and *a board for a cast* follows the catalog run, on a new game of its own
too (its layout follows where the model puts things: look at every still after a take). *On the
edit page* is last, on a copy of Sii's game (`J:/smidja-demo/sii2-game-edit`), opened in place:
copy it afresh before each take. Each run between
carries on in the game the one before it made: *start on
the board* starts a new game, which is then copied to `J:/smidja-demo/sii2-game`; the runs after
it open that folder in place, so back
it up before a take (a take changes it). Open only that folder as the game: a backup opened as
a game of its own lists its renders a second time under its own name. Record each with the
`demo-record` skill, in this order, then copy it in; the script prints each step's start time
for `docs-src/guide.md`:

```powershell
$rec = "uv run --project apps/asset-workbench --with pyyaml python .claude/skills/demo-record/scripts/record_demo.py"
iex "$rec -o J:/smidja-demo/setup site/guide-runs/before-you-start/scenario.yaml"
iex "$rec -o J:/smidja-demo/board site/guide-runs/start-on-the-board/scenario.yaml"
cp -r J:/smidja-demo/board/run/project J:/smidja-demo/sii2-game
iex "$rec -o J:/smidja-demo/character site/guide-runs/make-the-character/scenario.yaml"
iex "$rec -o J:/smidja-demo/board2 site/guide-runs/more-of-the-board/scenario.yaml"
iex "$rec -o J:/smidja-demo/walk site/guide-runs/make-her-walk/scenario.yaml"
iex "$rec -o J:/smidja-demo/sheet site/guide-runs/sheet-and-animation/scenario.yaml"
iex "$rec -o J:/smidja-demo/catalog site/guide-runs/into-the-catalog/scenario.yaml"
iex "$rec -o J:/smidja-demo/cast site/guide-runs/a-board-for-a-cast/scenario.yaml"
cp -r J:/smidja-demo/sii2-game J:/smidja-demo/sii2-game-edit
iex "$rec -o J:/smidja-demo/on-the-edit-page site/guide-runs/on-the-edit-page/scenario.yaml"
python site/guide-media.py J:/smidja-demo/setup before-you-start
python site/guide-media.py J:/smidja-demo/board start-on-the-board
python site/guide-media.py J:/smidja-demo/character make-the-character
python site/guide-media.py J:/smidja-demo/board2 more-of-the-board
python site/guide-media.py J:/smidja-demo/walk make-her-walk
python site/guide-media.py J:/smidja-demo/sheet sheet-and-animation
python site/guide-media.py J:/smidja-demo/catalog into-the-catalog
python site/guide-media.py J:/smidja-demo/cast a-board-for-a-cast
python site/guide-media.py J:/smidja-demo/on-the-edit-page on-the-edit-page
```

The walk and the sheet runs name frames by number (the front pose and the turn they drop,
`frame_000` to `frame_015` now). Those follow the clip the walk run renders, and its prompt is written by the LLM
anew each take, so the same seed does not give the same clip: look at the picks again after a
new take. The walk on the page is joined from two recordings for that reason, the clip of one
take (steps 1-4) and the pick steps recorded again on its game; `guide-media.py` reads the
joined video's `manifest.json` like any other.

Record into a short folder outside the repository (`-o`): the page's toasts show where files
were written, and that path ends up in the video. A new file there needs `git add` before
`build-docs.py` will use it.

## The GitHub address

Every link to the repository spells out `https://github.com/ppincak/smidja-studio`, the
repository's remote (`origin`), as does the update check's feed in asset-workbench's
`services/updates.py`. A rename changes all of them.

## Docs

`docs/` is the user documentation the page's docs and examples cards open: an overview, one
page per section of the app, one per tool and one of examples. `build-docs.py` (stdlib only)
writes every `docs/*.html` from markdown (`docs-src/` and the tools' examples), and copies the tracked
pictures it shows into `assets/docs/`; `docs/docs.css` is written by hand. The pages are
committed, since the site has no build step when it is served. After changing a source,
regenerate and commit the result with it:

```powershell
python site/build-docs.py           # rewrite what changed
python site/build-docs.py --check   # exit 1 when a page is stale (also runs its doctests)
```

`scripts/affected-tests.py` runs the check when one of the sources changed, and always with `--all`.

The app serves the same pages in its guide drawer (a setting's **?** › *read more in the guide →*,
or *open the guide* in its palette), read-only under `/guide/`, from this folder in a checkout and
from a copy the installer puts in the package (`installer/build.ps1`). Only `docs/`, `assets/`,
`style.css` and `index.html` are served; a page goes out without its Google Fonts links, and the
drawer hides the bar and the foot (`ui/static/guide_frame.css` in asset-workbench, which names
`.bar`, `.foot`, `.doc .source` and `.wrap.docs`: keep those names, or change both). A setting's
**?** links to a heading's id here (`#### Send it as a picture` is `#send-it-as-a-picture`), so
renaming a heading a **?** names breaks its link: search asset-workbench's `ui/static` for the id
first. The app reads the files and never imports or runs anything from `site/`.

| page                    | made from                                                          |
| ----------------------- | ------------------------------------------------------------------ |
| `docs/index.html`       | the generator itself (`GROUPS`, `TOOLS`, the map's `MAP_IN`/`OUT`) |
| `docs/guide.html`       | `docs-src/guide.md` and the media in `assets/guide/`               |
| `docs/app-<name>.html`  | `docs-src/app-<name>.md`                                           |
| `docs/tool-<name>.html` | `docs-src/tool-<name>.md`                                          |
| `docs/examples.html`    | every `tools/*/examples/README.md`, plus the pictures in `FIGURES` |

The `docs-src/` pages are written for a user, by hand, and kept short: what the section or
tool is for, what you can do there, its keys or options. The section's spec
(`docs/spec/sections/`) and the tool's README hold the full detail, and each page links to
them. A change a user would notice updates its `docs-src/` page in the same commit. Write them
plainly: present tense, no superlatives, no design-board references, no code names (files,
routes, components, preference keys). A new section in `GROUPS` or tool in `TOOLS` needs its
page; the generator stops without one. `GROUPS` follows the app's rail (make, kept, plan, then
what is around every place); a section that lives inside another in the app (compose's steps,
disk under game) is listed in `NESTED`, so the side list nests it and the map leaves it out.

Links to a markdown file with a page go to that page; every other link into the repository
goes to GitHub, `blob/main` for a file and `tree/main` for a folder. A picture is copied only
when git tracks it, so the docs never point into an untracked `out/`.

The guide is written in its own shape: a `#` title, a short intro, then chapters. A chapter is
a `##` heading with only runs under it; a run is a `###` heading, the run's video as
`![what it shows, N seconds](../assets/guide/<run>.mp4)` (the length goes in the run list), and
numbered steps that start with their time in the video, ``1. `0:04` **Pick frames.** ...``.
The page has no docs side list: the runs stand listed by chapter beside the run shown, with the
intro under them. Without its script every run stands one under the other with each step's
still; with it one run shows, the one the address names, and a step plays the video from its
time. A line out of that shape stops the generator.
