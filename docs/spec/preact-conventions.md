# Preact rules and conventions

How the browser tools' pages are built. The rules were drawn from
`sprite-workbench`'s `src/sprite_workbench/ui/static/` when it was an app of its
own; it is now the build stages' pages, which `asset-workbench` mounts, and both
follow the same conventions so they read as one codebase. When this document is vaguer than the code, the code wins;
extend this file rather than diverging from it.

The design language the pages wear — tokens, components, classes — lives in
[`../design/`](../design/README.md). This file is about the JavaScript: how a
page is wired, where state lives, and how it talks to the server. Which shared
component to use for a control, and the contract a reusable one keeps, is
[`ui-components.md`](ui-components.md).

## The stack, and the no-build rule

Preact with htm, vendored, run as native ES modules. There is **no build step,
no node, and nothing fetched at run time** — the page serves itself to a browser
on the local machine and loads only its own files.

| file                      | what                   | version |
| ------------------------- | ---------------------- | ------- |
| `vendor/preact.module.js` | the component runtime  | 10.23.2 |
| `vendor/hooks.module.js`  | `useState` and friends | 10.23.2 |
| `vendor/htm.module.js`    | the `html` templates   | 3.1.1   |

The three vendored files are the only dependencies. `hooks.module.js` imports
the bare specifier `preact`, and `index.html`'s import map is the only wiring
that resolves it. To update a library, download the file over the one in
`vendor/` and keep `vendor/README.md`'s version table in step — nothing else
touches them.

`index.html` is deliberately tiny: it sets `data-theme` on `<html>` before the
stylesheet paints (so there is no flash of the wrong theme), declares the import
map, and loads `app.js` as a module. A `<noscript>` says the page needs
JavaScript.

## Types: JSDoc, checked by tsc, nothing built

The modules stay `.js`. `tsc` only reads them (`apps/asset-workbench/tsconfig.json`,
`noEmit`); node is a tool for checking, never for serving, and the installer ships
none. `tests/ui/test_types.py` runs the check (skipped without `npx`).

- **Opt in per module.** A module is checked once its first line is `// @ts-check`;
  the rest are read for their types but not checked. `lib/api.js`, `lib/html.js`,
  `lib/hooks.js`, `lib/format.js`, the controls of `ui/` (`toggles.js`, `select.js`, `menus.js`, `fields.js` and
  the rest), `ui/dialog.js`, `ui/banner.js` and
  `ui/nav_rail.js` are. A new
  module in `lib/` or `ui/` starts with it.
- **Types are JSDoc.** A component's props are one `@param {{ ... }} props` after its
  prose comment; a hook or helper gets `@param` / `@returns`. Short global names
  (`Children`, `AnyRef`, `StateSetter<T>`, the controls' `Choice`, `InputHandler`, `Segment`,
  `MenuItem`) live in `types/page.d.ts`, so no comment
  carries an import path (sprite-workbench's copies must read the same).
- **API answers come from the schema.** `types/api.d.ts` is generated from
  `schemas/workbench-api` (`sh schemas/workbench-api/generate-types.sh`, untracked;
  the test makes it when it is missing or older than the schema). A route in `api.js`
  says what it answers with `/** @returns {Promise<Answer<"operationId">>} */`
  (`types/wire.d.ts` also has `Body<op>` and `Schema<name>`), and a page reading a
  field the schema does not have fails the check. So a route change that updates the
  schema in the same commit also updates the types.
- **The vendored files** are declared by hand beside them (`vendor/*.d.ts`), which tsc
  reads instead of the minified `.js`. A state or ref started as `null` or `[]` is
  `any`; a cast narrows it: `useRef(/** @type {HTMLInputElement | null} */ (null))`.
- **What is not checked:** inside an `html` template. `<${Switch} chekced=${on} />`
  passes; the props are checked in the component's own body, not where it is used.

## Modules: one concern each

Each `.js` file is one concern, opens with `"use strict"`, and carries a prose
comment block saying what the module is for and why — not what each line does.
The shared modules and their jobs, as asset-workbench and sprite-workbench's
stage pages have them (asset-workbench keeps them in folders; see
[`preact-structure.md`](preact-structure.md)):

| module          | owns                                                                                                |
| --------------- | --------------------------------------------------------------------------------------------------- |
| `app.js`        | what is open and which step is current; mounts everything else (the host's)                         |
| `html.js`       | `htm.bind(h)`, exported as `html` — bound once, shared everywhere                                   |
| `api.js`        | the wire: every route the server answers, named by surface                                          |
| `hooks.js`      | shared hooks (`useDebounced`, `useKnobs`; the host's `useTheme`)                                    |
| `banner.js`     | the one snackbar, via a context provider and `useBanner()`                                          |
| `progress.js`   | the one progress bar, via a context provider and `useProgress()` (the host's)                       |
| `chrome.js`     | `StageHead`, the heading row every stage opens with; the title bar, tabs and stepper are the host's |
| `components.js` | the shared widgets (the knob row, the option strip, the lightbox)                                   |
| `format.js`     | small pure formatters (path tail; the host's byte count and date)                                   |
| `icons.js`      | inline Lucide SVGs, each drawn in `currentColor`                                                    |
| `stages/*.js`   | one module per step; a step that grows past one file becomes a folder                               |

Once a front-end has more than a dozen modules it stops being flat: see
[`preact-structure.md`](preact-structure.md) for the folders (`lib/`, `ui/`, `state/`,
`shared/`, `stages/`, `panels/`) and the one-way import rule. The module names above
are unchanged; only where they live differs.

Import order in every module: the vendor runtime/hooks first, then `html.js`,
then `api.js` / `format.js`, then local modules. Keep it consistent so a diff
never churns the import block.

## Markup: the `html` tagged template

Every component writes its markup with the `html` tagged template from
`html.js` — never JSX (there is no compiler) and never `h(...)` by hand.

```js
import { html } from "./html.js";

export function StageHead({ title, count, actions }) {
  return html`<div class="stage-head">
    <span class="stage-title">${title}</span>
    ${count != null && html`<span class="count">${count}</span>`}
    ${actions && html`<span class="grow"></span><div class="actions">${actions}</div>`}
  </div>`;
}
```

- A child component is `<${Component} prop=${value} />`, and its closing tag is
  the bare `<//>`.
- Conditionals are `cond && html\`...\`` or a ternary; a falsy branch renders
  nothing. Return `null` for "draw nothing at all".
- Lists are `array.map(...)` with a stable `key=${...}` on each item.
- A dynamic class is a string expression: `class=${"cell" + (on ? " selected" : "")}`.
  Class names are the real ones from `style.css` — see [`../design/components.md`](../design/components.md).

## Components

A component is a function named in `PascalCase` that takes **one props object,
destructured in the signature**, and returns one `html` tree. Content is passed
as the `children` prop.

- **Presentational by default.** `chrome.js` and `components.js` hold no state;
  they take values and callbacks and render. `app.js` owns what is open and
  which step is current, and passes it down.
- **Stages own their own local state.** A stage component (`stages/pick.js`,
  etc.) holds its selection, its knobs and its view state with hooks, fetches on
  mount, and calls an `onSaved` / `onContinue` callback up to `app.js` when the
  chain needs to re-aim.
- **Callbacks are `onX` props**, matching the DOM's own `onClick` / `onInput` /
  `onChange`. Read values off `event.currentTarget`.
- **Remount to reset.** `app.js` gives a stage a `key` of `stage + ":" + input`,
  so moving to a different stage or folder remounts it clean rather than leaking
  the last one's state.

## State and lifecycle

Hooks come from `vendor/hooks.module.js`: `useState`, `useEffect`, `useRef`,
plus `useContext` / `useCallback` where a provider needs them.

- **Fetch in `useEffect` on mount** (`[]` deps, or `[version]` to re-fetch after
  a save), store into `useState`, and `.catch` into the banner.
- **`useRef`** for values that must not trigger a render: the last-clicked index,
  a DOM node for focus management, a debounce timer.
- **Module-level state is deliberate, and commented as such.** The edit stage
  keeps its per-folder frames and undo history in a module `Map`
  (`stages/edit/store.js`), so a stage switch — which remounts the component —
  does not throw the work away. Reach for this only when persistence *across a
  remount* is the point; otherwise state belongs in the component.
- **Derive, don't duplicate.** Values like the active id or the selected count
  are computed during render from the state that already exists, not held in a
  second `useState` that can drift.

## The wire: everything through `api.js`

No stage spells a URL. `api.js` is the single transport, in two layers: the
`fetch` helpers underneath, and the routes named by surface on top.

```js
export const pick = {
  frames: () => getJson("/pick/frames.json"),
  group: (knobs) => postJson("/pick/group", knobs),
  save: (indices) => postJson("/pick/save", { indices }),
  thumbUrl: (index, w) => `/pick/thumb/${index}${query({ w })}`,
};
```

- **JSON in, JSON or an image out.** `getJson` / `postJson` for data, `getBlob`
  / `postImage` for pictures. `postImage` returns an object URL; the caller
  revokes it when done.
- **A refusal is a `ServerError` carrying the server's error.** The helpers read
  `{code, message, params, errors}` off a non-OK response and throw it (`status`,
  `code`, `params`, `errors`, and the message as `e.message`), so a stage's `.catch`
  can hand it straight to the banner, which says it with `errorText(e)` in the
  page's language ([errors](errors.md), [i18n](i18n.md)).
- **`query(params)`** builds the query string, dropping `null` / `undefined` —
  the one place params are serialised.
- Routes are grouped into an object per surface (sprite-workbench's `pick`,
  `edit`, `pack`, `compose`, `animate`; asset-workbench's `gallery`, `settings`,
  `projects` and the rest). Add a route to its group; do
  not inline a path in a stage.

## Singletons via context: banner and progress

Two things there is exactly one of — the snackbar and the progress bar — are
held by a provider mounted once at the root in `app.js`
(`<${BannerProvider}><${ServerHealthProvider}><${ComfyHealthProvider}><${ProgressProvider}><${RefineProvider}><${App}/>`), and reached anywhere
through a hook.

- **`useBanner()`** returns the toaster, `showBanner`: say the kind,
  `showBanner.done(text)` for a finished write, `.error(textOrError)` for a
  refused save or a bad value (it stays until closed), `.warn` and `.info`.
  Each takes `ToastOptions` (`action`, `sticky`, `ms`, `key`) and answers a
  function that closes the toast. This is the one way the page reports
  anything. Never fail silently.
- **`useProgress()`** returns `track(label, (id) => api.call(..., id))` for the
  requests that take a while (opening a project, decoding a video). It sends the
  progress id to the server, polls `/progress/{id}` every 250ms until the
  request settles, and hands the promise back so the caller keeps its own
  `.then` / `.catch`.

## Shared hooks

`hooks.js` holds the patterns more than one stage needs:

- **`useDebounced(callback, ms)`** — the latest callback fires after the delay,
  so a closure over fresh state is safe to pass on every render.
- **`useKnobs(defaults, onChange, { ms, initial })`** — the store-then-refetch
  pattern pick, pack and animate share: knob values live locally (strings for
  number fields, so an empty one can mean "auto"), `set(name, value)` stores one
  and tells `onChange` the whole set a debounced moment later, and `setKnobs`
  takes the server's own values back. The knobs arrive with the data and re-run
  the server as they turn — previews never happen on the client.
- **`useTheme()`** — the look, shared by the title bar and settings: the everyday
  theme (`everyday`, `setEveryday`), dark mode (`dark`, `toggleDark`) and the
  one painted (`theme`); it starts from what `index.html` set on `<html>` and
  persists to the server's preferences and `localStorage`.

## Theme

One data attribute, three token sets. `index.html` sets
`document.documentElement.dataset.theme` before first paint; `style.css` defines
the dark tokens under `:root` and overrides them under `:root[data-theme="dusk"]`
(plum dusk, the default) and `:root[data-theme="light"]`; `useTheme()` sets the
attribute and saves the choice. Icons never carry a theme
of their own — they draw in `currentColor` and inherit their container's colour.

## Storage is best-effort

`localStorage` and `sessionStorage` can be blocked or full. **Every read and
write is wrapped in `try`/`catch`**, and the page works without it — a lost theme
or a lost selection is a disappointment, not a stop. The catch block says so in
a comment rather than swallowing silently.

## Icons

Icons are hand-copied from Lucide (ISC) and inlined in `icons.js`, the same
"copy just what's used" approach as `vendor/`. Each is a small function taking a
`size` prop, rendering an `<svg stroke="currentColor" aria-hidden="true">`. Add
an icon by copying its paths in; do not add an icon package. The size is a name from
`ICON` (`xs` 10, `sm` 12, `md` 14, `lg` 16, `xl` 18; the roles are in
`component-catalog.md`), and a fold's chevron, a menu's ⋯ or a close's ✕ is an icon, never
a text glyph.

## Accessibility and interaction

- Give interactive non-button elements a `role`, `tabIndex` and key handlers
  (the project tab is a `div` because its close control is a nested button, so
  it wires `Enter` / `Space` itself).
- Manage focus with a ref when the keyboard drives a grid or a lightbox, and
  `event.preventDefault()` on keys the page handles (arrows, space).
- Progress and other live regions carry the right ARIA (`role="progressbar"`,
  `aria-valuenow`).
- `loading="lazy"` and `draggable="false"` on grid thumbnails; `alt` from the
  frame name.

## Naming and comments

- Components `PascalCase`, hooks `useSomething`, handler props `onSomething`,
  everything else `camelCase`. CSS classes are the lowercase-kebab names in
  `style.css`.
- Comments explain **why**, in prose, matching the Python side's voice. The
  module's opening block says what it is for; inline comments justify a choice
  (why module state, why a try/catch, why a remount key) rather than narrating
  the obvious.
