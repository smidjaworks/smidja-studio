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

## Later

Docs, examples and guidelines are the locked cards at the bottom of the page. They are
meant to be filled from files the repository already has: `docs/spec/sections/*.md`,
`tools/*/README.md`, `tools/*/examples/`, `CONTRIBUTING.md` and `docs/spec/`. If they are
generated from that markdown, the generator lives here, stdlib only.
