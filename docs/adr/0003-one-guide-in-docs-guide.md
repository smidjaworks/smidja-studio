# ADR 0003: the guide has one source, `docs/guide/`, shared by the site and the app

- **Status:** accepted (2026-11-17)
- **Deciders:** ppincak
- **Touches:** `docs/guide/` (new: the sources, the generator, the media, the built output),
  `site/` (its docs, stylesheet and media become a generated copy), `apps/asset-workbench`
  (`features/core/routes/guide.py`, `ui/help_tip.tsx`, `lib/guide_help.ts`,
  `lib/locales/cs/help.js`, `installer/build.ps1`), `scripts/affected-tests.py`
- **Related:** `docs/guide/README.md`, `site/README.md`, `docs/spec/sections/shell.md` (the guide
  in the app), `docs/design/patterns.md` (Help for a setting), `docs/spec/i18n.md`

## Context

The user docs and the guide lived in the project site: markdown in `site/docs-src/`, built by
`site/build-docs.py` into `site/docs/*.html`, the runs' clips in `site/assets/guide/`. When the
app took them into its guide drawer (2026-11-16), it served them from `site/` in a checkout,
and the installer copied them out of `site/`. CLAUDE.md's rule, *`site/` links into the repo;
nothing links to or imports from it*, stopped being true: the app read the site.

The "?" popovers (`HelpTip`) added a second copy of the words. Each held one or two sentences
written by hand that said what the first lines of its guide section said, in other words
(*generate › Seed strategy* in `stages/generate/setup.tsx` and in `docs-src/app-generate.md`;
the render options in `shared/render_options.tsx` and in `app-assets.md`). Nothing checked the
two against each other, nor that the section a ? points at exists.

## Decision

1. **The guide is its own place: `docs/guide/`.** `src/` the markdown (was `site/docs-src/`),
   `build.py` the generator (was `site/build-docs.py`), `media.py` and `media/` the runs' clips
   and stills (were `site/guide-media.py` and `site/assets/guide/`), `runs/` their recording
   scenarios (were `site/guide-runs/`), `style.css` and `docs.css` the pages' stylesheets,
   `figures/` the examples' pictures no tracked file holds. All moved with `git mv`.
2. **What it builds is `docs/guide/html/`,** laid out as the site serves it (`docs/*.html`,
   `style.css`, `assets/`), plus `help.json`. It is committed, since neither the site nor the
   app has a build step for it. `build.py --check` fails when any of it is stale.
3. **The site keeps a generated copy.** A static host serves `site/` as its root, so a relative
   link cannot reach `../docs/guide/`. `build.py` therefore also writes `site/docs/`,
   `site/assets/docs/`, `site/assets/guide/` and `site/style.css`, byte for byte what it wrote
   into `html/`; nobody edits them, and `--check` fails on a hand edit. The site's own page keeps
   its own rules in `site/home.css` (hand-written), over the shared `style.css`. So the site
   still links into the repo (its copy comes from `docs/guide/`), and nothing links to the site.
4. **The app reads only `docs/guide/html/`** in a checkout, and the copy the installer makes of
   it in an install. `site/` is no longer read by anything.
5. **A ? says its section's help line.** A section a ? points at opens with
   `> help: <sentence>`, plain words, shown as the section's first paragraph. The build gathers
   them into `html/help.json`, `{"<page>#<heading id>": "<sentence>"}`, served at
   `/guide/help.json`; `HelpTip` takes its section as a literal `guide={{ page, anchor }}` and
   shows that line. The hand copies are gone.
6. **Czech stays in the page's catalogs, keyed by the English.** The help lines are words read
   from a file and drawn with `tw()`, as the rail's and the agent tools' are
   ([i18n](../spec/i18n.md)); `lib/locales/cs/help.js` holds them below a mark. Keying them by
   the English (not by `page#anchor`) is the rule i18n.md keeps on purpose: a changed help line
   is a changed key, so the test fails until its Czech is written again, where a key by id would
   have kept the old Czech for the new English without a word.
7. **Tests hold the places.** `tests/ui/test_guide_places.py`: every `{page, anchor}` the page's
   modules name is a page and heading of the built guide; every `HelpTip` names its section as a
   literal and has a help line; the Czech help lines are exactly the guide's. `test_i18n.py`
   counts the help lines among the sentences asked for.

## Considered

- **The site links to `../docs/guide/html/` directly.** Works from disk, not on a host that
  serves `site/` alone, which is how the site is meant to be served.
- **The site is served from the repository's root, or a publish step assembles it.** The site
  has no build step on purpose; a root-served site would publish the whole repository.
- **A symlink `site/docs → ../docs/guide/html/docs`.** Windows checkouts make it a text file
  without developer mode, and a host may not follow it.
- **`help.json` bundled into the page's modules.** The guide's build would then write into the
  app's sources, and the guide would know the app. Served with the guide, it reaches an install
  the same way the pages do.

## What it costs

- **Two committed copies of the built guide** (about 15 MB of clips each) in the working tree.
  Git stores each blob once, so the repository does not grow; a checkout's disk does.
- **`build.py` knows the site's layout** (`SITE_COPY`). It is the one place that writes into
  `site/`, and only what it also writes into `html/`.
- **The guide's stylesheet is the site's base.** `docs/guide/style.css` holds the tokens, bar,
  buttons, cards and foot both use; the site's page adds only `home.css`. A change to the
  site's bar is now made in `docs/guide/`.
- **A help line must read in two places**, the popover and atop its section; some sections
  were reworded so their first paragraph is the popover's sentence and the rest goes on from it.
- **The drawer still knows the guide's class names and tokens** (`guide_frame.css`,
  `FRAME_TOKENS`), as before; `docs/guide/README.md` names them.

## Since: the pages stand alone (2026-11-19)

The pages were first written short, each sending its reader to the section's spec or the
tool's README for the full detail. Those are written for whoever changes the code, and a
user sent there met routes and file names. The repository now keeps two sets of documents
apart: the specs, design system, ADRs and READMEs for contributors and agents, and
`docs/guide/src/` for users, self-contained and in a conversational voice. A user page
links only to other user pages; `build.py` stops on a link from one into the repository,
and no longer puts a link to the spec under a page's title. The cost is that a fact a
user needs is now written twice, once in each voice, and a change to a section's
behaviour must reach both.
