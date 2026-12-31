# site

The public project page: what Smidja Studio (asset-workbench) is, the fourteen tools under it, how to
start, and links into this repository. One static page, plain HTML and CSS, no build
step. Any static host can serve the folder as it is; GitHub Pages gets it from the `gh-pages`
branch, which `task site:publish` writes ([Publishing](#publishing)).

The design is the 07+ game box of the site's retro canvas
(https://claude.ai/artifact/Njysg5SVUyXdFKR3YfdMyR, 2026-12-20): the page drawn as a boxed game
in plum dusk, asset-workbench's everyday theme. The box itself (front and, turned over, its back),
the back of the box in light cardboard (the features), an instruction booklet with a page for
each place, the five stages, the parts list beside the system requirements, a note from the
maker, and "Insert the game". The headings are Jersey 10, the small print Silkscreen, the text
Inter and JetBrains Mono, all from Google Fonts. Its colours are plum dusk's values from
[`docs/design/README.md`](../docs/design/README.md), written as tokens at the top of `home.css`;
a changed dusk token is copied there by hand.

## Preview

```powershell
task site:serve                      # or: python -m http.server -d site 8000
```

then open http://127.0.0.1:8000.

Opening `index.html` straight from disk works too.

## Where the media come from

The page's pictures are copies; replace one when its source changes.

| file                      | source                                                                                 |
| ------------------------- | -------------------------------------------------------------------------------------- |
| `assets/idol.webp`        | the idol dancing: `build-animation --fps 24` over her sheet, `idol-dance.webp`         |
| `assets/idol-still.png`   | the frame the stages show, for whoever asked for less motion                           |
| `assets/idol-sheet.png`   | her 24 frames through `pack-sprites` (`idol-dance.png`): the cover's backdrop, stage 4 |
| `assets/stage-frame.png`  | `picked/frame_102.png`, as the clip was decoded                                        |
| `assets/stage-cutout.png` | the same frame in `clean/`, cut out and the green taken from its edge                  |
| `assets/stage-sized.png`  | the same frame through `size-frames --to art` (245x279, art pixel 2), off the sheet    |
| `assets/maker.png`        | her first frame off the sheet, beside the maker's note                                 |
| `assets/logo.svg`         | `apps/asset-workbench/branding/smidja-studio/smidja-studio-logo.svg`                   |

The idol was animated by MiniMax H3 on green (`#2abd40`): it is nowhere in her, and neither her
white ears and tail nor her plum shorts come near it. The clip is not in the repository. Everything
made of it is in `J:\smidja-demo\idol-dance-green`: `frames/` (the clip, 24 frames a second),
`picked/` (94 to 117, one round of the dance, whose last frame runs into its first), `cutouts/`
(`remove-background -m pixel --everywhere -t 60` with the green), `clean/`
(`green-out-of-edges.py`: no pixel greener than its red or blue, and specks dropped), `sized/`
(`size-frames --to art`), then `pack-sprites --columns 6 --colors 64` and `build-animation --fps 24`
over the sheet. The shared palette is what keeps the loop small. `game/` is the demo game the
guide's sheet, animation and layers pictures (`docs/guide/figures/place-*.png`) were taken in.

`assets/places/<place>.jpg` are the pages of the instruction booklet, one for each of seven
places of the app's rail (board, generate, edit, layers, assets, catalog, sound): the running app in plum
dusk at 1440x860, on the isolated demo game "Sora" (`J:\smidja-demo\sora-game`; edit on the game
the guide's runs made, her dance at v4, and layers and assets with the dance above in it; sound on the game the *make her speak* run left, as her
lines stand by character with one open), saved as JPEG
(`ffmpeg -i shot.png -q:v 3 <place>.jpg`). Take them again when a place's look changes. A place
added there needs its line in the booklet's contents and its page in `index.html`; without the
page's script the pages stand one under the other and the contents are links down to them.

The page shows nothing experimental (what `feature_registry.py` marks so: recipes, story,
the board's chat, web search, Comfy Cloud), so take the shots with those switched off in settings ›
features. The one exception is sound (the owner's choice, 2026-12-31): voices will be a core
feature, so they have a page and a card, each marked *experimental* (`.exp`) until the app's mark goes. The sheet place and animate have no page or card either, by the owner's choice
(2026-12-21), though the app cannot switch the sheet off and its rail shows it. All of them stay in
the docs and the guide.

The back of the box ("what it does") is a wall of cards, one per thing the app does, each a
picture, a name, a line, the place it lives in and a link to its docs page. A card's picture is
`assets/cards/<card>.jpg`, 800x450: the one detail it names, cut from a 1440x860 shot of Sora
and scaled (`ffmpeg -i shot.png -vf crop=W:H:X:Y,scale=800:450 -q:v 3`), so it reads at card
size. A new feature is one more `a.fcard`.


## The GitHub address

Every link to the repository spells out `https://github.com/smidjaworks/smidja-studio`, the
repository's remote (`origin`), as does the update check's feed in asset-workbench's
`services/updates.py`. A rename changes all of them. The Go modules' paths
(`github.com/ppincak/smidja-studio/apps/...` in `go.mod`) are import names, not links, and keep
the repository's first name.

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
| `style.css`     | the guide's base stylesheet (tokens, bar, buttons, foot)   |

Never edit them here: change the source in `docs/guide/` and run
`python docs/guide/build.py`, which rewrites both (`--check` fails on a copy edited by hand).
`index.html` does not load `style.css`: what it draws (the box, the back of the box, the
booklet, the stages, the parts list, the quick start) is all in `home.css`, written by hand and
standing alone, so a change to the guide's look never reaches it. The page's own pictures, the
places, the cards and the logo are this folder's own (above).

## Publishing

```powershell
task site:publish                   # python scripts/site-publish.py: to origin's gh-pages
task site:publish -- --dry-run      # build the commit, push nothing
```

Run by hand, when the owner wants it; no GitHub Actions workflow builds or publishes anything.
It publishes a commit, so it refuses while this folder or `docs/guide/` has uncommitted changes,
and while the guide's copy here is not what `docs/guide/build.py` writes (`--check`). The site has
no build step: what goes out is this folder as the last commit holds it, less this README, plus
`.nojekyll` so GitHub serves the files as they are. What git ignores here never goes out. `gh-pages` holds only that, one commit per publish named after the commit
it came from; the checkout and `main` are not touched, and the same site again pushes nothing.

Once, after the first publish: the repository's Settings › Pages › Build and deployment ›
Source: Deploy from a branch, `gh-pages`, `/ (root)`. The address is
`https://smidjaworks.github.io/smidja-studio/`; every link on the page is relative, so it works
there. Only `og:image` and `og:url` in `index.html` spell it out, since what draws a link's preview
takes no relative address: a domain changes both. A domain later is the same setting's Custom domain, whose `CNAME` file on the branch each
publish keeps.
