# Structuring a no-build Preact front-end

How to lay out the files of a page once it outgrows a handful of modules.
[`preact-conventions.md`](preact-conventions.md) says how a module is written; this
says where it lives. `asset-workbench` (about 920 modules) follows it; the build steps'
pages, which came from sprite-workbench, sit under `stages/build/` (edit has its own
`model/`, `redraw/` and `tools/`; the sheet's parts are `pack/` and `animate/`).

## What the guides agree on

Preact has no layout of its own, and its [no-build guide](https://preactjs.com/guide/v10/no-build-workflows)
only asks for an `index.html`, an import map and a module entry. The layouts people
actually use for Preact and React apps share three ideas:

- **Group by what the code is for, not by what it is.** One folder per domain or
  step (a feature folder) beats one folder of all components and one of all hooks,
  because a change touches one folder instead of five
  ([feature-based structure](https://www.educative.io/courses/learn-react/np/feature-based-folder-structures)).
- **Put what several features share outside them.** Shared components, hooks and
  helpers sit in their own folders, so a feature never reaches into another feature
  ([Bulletproof React's layout](https://dev.to/meijin/bulletproof-react-is-a-hidden-treasure-of-react-best-practices-3m19)).
- **Imports run one way.** Shared code, then features, then the app; never back up
  and never sideways between features. Teams enforce this with a lint rule
  (`import/no-restricted-paths`); with no bundler (esbuild compiles one file at a time and
never follows an import) we enforce it with a test.

## The layout

```
static/
  index.html  style.css  app.tsx    the page, its styles, and the entry that mounts the shell
  app/                              the shell: the App, its state as hooks, its title bar and views
  vendor/                           third-party code, untouched (see vendor/README.md)
  lib/                              no UI: hooks.ts, api.ts, view.ts, pointer.ts
  ui/                               generic, domain-free UI: form controls, icons, banner
  state/                            app-wide state behind a provider and a hook (jobs)
  shared/                           domain-aware pieces used by more than one stage
  stages/                           one module (or folder) per step of the flow
  panels/                           the shell's surfaces and the places that are not steps: activity, jobs,
                                    log, settings, board, levels, story, recipes, game, the guide
```

**Dependency direction** (a layer may import only from layers above it in this list):

```
vendor → lib → ui → state → shared → stages, panels → app.tsx, app/
```

| layer     | holds                                                                   | may import        |
| --------- | ----------------------------------------------------------------------- | ----------------- |
| `lib/`    | generic hooks, the server client, words and formatters                  | `vendor/`         |
| `ui/`     | widgets that know nothing about renders, prompts or projects            | `lib/`, `vendor/` |
| `state/`  | a provider + hook for something there is exactly one of                 | `lib/`, `ui/`     |
| `shared/` | domain widgets two or more stages need (lightbox, marks, job panel)     | the layers above  |
| `stages/` | a step's page and its private parts                                     | the layers above  |
| `panels/` | the history rail, the jobs page, settings, the places that are no steps | the layers above  |
| `app/`    | what is open, which step is current (`app.tsx` mounts it)               | everything        |

`stages/` and `panels/` never import each other. If a second stage needs something a
first one has, it moves down to `shared/`.

## Where a new file goes

1. Does it know about renders, prompts, projects or jobs? **No** → `ui/` if it draws
   something, `lib/` if it doesn't.
2. Is it app-wide state with a provider? → `state/`.
3. Do two or more stages use it? → `shared/`. Before writing a control at all, check
   [`component-catalog.md`](component-catalog.md#1-i-need-to) for the one that already exists.
4. Otherwise it belongs to the one stage or panel that uses it. Keep it beside that
   stage; when a stage passes about 300 lines or three parts, make it a folder
   (`stages/build/` plus its parts) and let one entry file be the only one the
   rest of the app imports (`build/build.tsx`, `catalog/catalog.tsx`,
   `panels/board/board.tsx`, `panels/level/levels.tsx`, `panels/settings/settings.tsx`,
   `stages/prompts/prompts.tsx`, `stages/generate/generate.tsx`). Generate's older parts
   predate the rule and sit flat as `stages/generate_*.tsx`.

## Rules that keep it working without a build

- **Import with relative paths and the `.js` extension**, `../ui/icons.js` (the compiled
  `icons.tsx`), never from the root. The browser resolves them as written.
- **The import map maps the vendor only** (`preact`, `preact/jsx-runtime`, in `index.html`).
  The build pages are asset-workbench's own and import the shared modules by relative path.
- **Name a file for what it exports.** `lightbox.tsx` exports `Lightbox`; a file named
  `utils.ts` or `helpers.ts` is a sign something has not found its home.
- **One concern per module, and a comment block saying why** (as in
  `preact-conventions.md`). Components, their hooks and their small helpers may share
  a file while it stays under about 300 lines. The general controls are one family to
  a file (`ui/toggles.tsx`, `ui/select.tsx`, `ui/menus.tsx`, `ui/fields.tsx`, …), never one
  `components.tsx` of everything.
- **CSS stays in one `style.css`** for now (the build pages' own rules in `build.css`, served
  under `.build-scope`), grouped by the same names as the folders
  (a `/* ---- shared/lightbox ---- */` banner per section), because the design tokens
  are shared and a build step to bundle per-folder files is what we are avoiding.
- **The structure is checked.** `tests/ui/test_ui_layers.py` reads every module's
  imports and fails on one that points the wrong way. A new layer or a new allowed
  import is a change to that test and to this file, together.

## Moving a file

`git mv` it, fix the relative imports in it and in everything that imports it, update
the import map if it appears there, run the suite. The layer test and the page tests
fail loudly on a path you missed, because a bad module path stops the whole page from
loading.
