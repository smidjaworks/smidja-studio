# site

The public project page: what Smidja Studio (asset-workbench) is, the ten tools under it, how to
start, and links into this repository. One static page, plain HTML and CSS, no build
step. It is not published yet; any static host can serve the folder as it is (GitHub
Pages' "deploy from a branch" serves only `/` or `/docs`, not `site/`).

The design is board E of the project-page canvas (2026-10-24): the pixel direction in
plum dusk, asset-workbench's everyday theme. The colour tokens at the top of `style.css`
(written in `docs/guide/style.css`, see below) are plum dusk's values from
[`docs/design/README.md`](../docs/design/README.md); change them there first, then in
`docs/guide/style.css`.

## Preview

```powershell
python -m http.server -d site 8000   # then open http://127.0.0.1:8000
```

Opening `index.html` straight from disk works too.

## Where the media come from

`docs/demos/` and the examples' `out/` folders are not tracked, so the page keeps
copies. Replace a copy when its source changes.

| file                      | source                                                                                        |
| ------------------------- | --------------------------------------------------------------------------------------------- |
| `assets/hero.mp4`         | ten 4.8 s pieces with 0.3 s fades cut with ffmpeg from the guide's runs (`docs/guide/media/`) |
| `assets/hero-poster.jpg`  | frame at 42.5 s of `hero.mp4`, Sii in the catalog (`ffmpeg -ss 42.5 -i hero.mp4 ...`)         |
| `assets/stage-frame.png`  | `tools/background-remover/examples/input/frame_000005_t0.208s.png`                            |
| `assets/stage-cutout.png` | `tools/background-remover/examples/out/cutouts/frame_000005_t0.208s.png`                      |
| `assets/stage-halo.png`   | the same input frame through `remove-background -m halo -t 24`                                |
| `assets/fox-walk.png`     | `tools/sprite-packer/examples/out/fox-walk.png`                                               |
| `assets/fox.gif`          | `tools/animation-builder/examples/out/fox.gif`                                                |
| `assets/logo.svg`         | `apps/asset-workbench/branding/smidja-studio/smidja-studio-logo.svg`                          |

The `out/` files are what each tool's `examples/run.ps1` writes; run it to make them.

The hero's pieces, in order (run, start in seconds): start-on-the-board 10 and 19,
make-the-character 40, make-her-walk 41 and 63, sheet-and-animation 4, on-the-edit-page 30,
sheet-and-animation 26 and 37, into-the-catalog 38; joined with `xfade` and encoded as H.264
at CRF 30 without sound. Cut it again when the runs are recorded again.

`assets/places/<place>.jpg` are the windows of the page's places section, one for each of ten
places of the app's rail (board, recipes, generate, edit, sheet, layers, assets, catalog, levels,
story; prompts, game and guide have none): the
running app in plum dusk at 1440x860, on a copy of the guide's game, saved as JPEG
(`ffmpeg -i shot.png -q:v 3 <place>.jpg`). Take them again when a place's look changes. A place
added there needs its tab and its panel in `index.html`; without the page's script the panels
stand one under the other.

The features section under it ("What it does") is a wall of cards, one per thing the app does,
each a picture, a name, a line, the place it lives in and a link to its docs page. A card's
picture is `assets/cards/<card>.jpg`, 800x450: the one detail it names, cut from a 1440x860
shot of the app and scaled (`ffmpeg -i shot.png -vf crop=W:H:X:Y,scale=800:450 -q:v 3`), so it
reads at card size. A new feature is one more `a.fcard`. `assets/fox-still.png` is the first
frame of `fox.gif`, shown to whoever asked for less motion.

## The GitHub address

Every link to the repository spells out `https://github.com/ppincak/smidja-studio`, the
repository's remote (`origin`), as does the update check's feed in asset-workbench's
`services/updates.py`. A rename changes all of them.

## Docs and the guide: a generated copy

The docs and the guide the page links to (`docs/`) are not written here. Their one source is
[`docs/guide/`](../docs/guide/README.md), which the app serves too
([ADR 0003](../docs/adr/0003-one-guide-in-docs-guide.md)). A static host serves this folder as
its root, so the page cannot link up into `../docs/guide/`; instead `docs/guide/build.py`
writes a copy of what it builds into this folder:

| here            | from `docs/guide/`                                         |
| --------------- | ---------------------------------------------------------- |
| `docs/`         | the pages (`html/docs/`), made from `src/`, and `docs.css` |
| `assets/docs/`  | the pictures the pages show (`html/assets/docs/`)          |
| `assets/guide/` | the guide's clips and stills (`html/assets/guide/`)        |
| `style.css`     | the base stylesheet both use (tokens, bar, buttons, foot)  |

Never edit them here: change the source in `docs/guide/` and run
`python docs/guide/build.py`, which rewrites both (`--check` fails on a copy edited by hand).
What only this page draws (the hero, the stages, the places, the features, the inventory, the quick start)
is in `home.css`, written by hand, on top of `style.css`. The page's own pictures, the places
and the logo are this folder's own (above).
