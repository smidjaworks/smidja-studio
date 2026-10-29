# site

The public project page: what Smidja Studio (asset-workbench) is, the eight tools under it, how to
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
| `assets/hero.mp4`         | `docs/demos/site-hero/out/site-hero.mp4`, recorded with the `demo-record` skill, theme dusk |
| `assets/hero-poster.jpg`  | frame at 2 s of `hero.mp4` (`ffmpeg -ss 2 -i hero.mp4 -frames:v 1 hero-poster.jpg`)         |
| `assets/stage-frame.png`  | `tools/background-remover/examples/input/frame_000005_t0.208s.png`                          |
| `assets/stage-cutout.png` | `tools/background-remover/examples/out/cutouts/frame_000005_t0.208s.png`                    |
| `assets/stage-pixel.png`  | `tools/background-remover/examples/out/pixel-hard.png`                                      |
| `assets/fox-walk.png`     | `tools/sprite-packer/examples/out/fox-walk.png`                                             |
| `assets/fox.gif`          | `tools/animation-builder/examples/out/fox.gif`                                              |
| `assets/logo.svg`         | `apps/asset-workbench/branding/smidja-studio/smidja-studio-logo.svg`                        |

The `out/` files are what each tool's `examples/run.ps1` writes; run it to make them.

## The GitHub address

Every link to the repository spells out `https://github.com/ppincak/smidja-studio`, the
repository's remote (`origin`), as does the update check's feed in asset-workbench's
`services/updates.py`. A rename changes all of them.

## Docs

`docs/` is the user documentation the page's docs and examples cards open: an overview, one
page per section of the app, one per tool and one of examples. `build-docs.py` (stdlib only)
writes every `docs/*.html` from markdown the repository already has, and copies the tracked
pictures it shows into `assets/docs/`; `docs/docs.css` is written by hand. The pages are
committed, since the site has no build step when it is served. After changing a source,
regenerate and commit the result with it:

```powershell
python site/build-docs.py           # rewrite what changed
python site/build-docs.py --check   # exit 1 when a page is stale (also runs its doctests)
```

`scripts/affected-tests.py` runs the check when one of the sources changed, and always with `--all`.

| page                    | made from                                                          |
| ----------------------- | ------------------------------------------------------------------ |
| `docs/index.html`       | the generator itself (`GROUPS`, `TOOLS`)                           |
| `docs/app-<name>.html`  | `docs/spec/sections/<name>.md`, the parts written for a user       |
| `docs/tool-<name>.html` | `tools/<name>/README.md`, without `## Tests`                       |
| `docs/examples.html`    | every `tools/*/examples/README.md`, plus the pictures in `FIGURES` |

A section spec is cut by its headings: `## Purpose`, `## What the person sees` and any other
`##` about using the section are kept; the lead under the title, `State`, `Routes`,
`Code map`, `Events`, `Kinds`, `Decisions and open`, `Adding a ...` and the other parts
written for whoever changes the code are dropped (`DROP_SECTION` in the generator). In what is
kept, source files, routes and preference keys come out of parentheses, and a table loses its
`file` and `component` columns. The rule is the generator's docstring.

Links to a markdown file with a page go to that page; every other link into the repository
goes to GitHub, `blob/main` for a file and `tree/main` for a folder. A picture is copied only
when git tracks it, so the docs never point into an untracked `out/`.

## Later

Guidelines is the one locked card left. It is meant to be filled the same way, from
`CONTRIBUTING.md` and `docs/spec/`.
