# Preact rules and conventions

How the page is built. The rules were drawn from sprite-workbench's page when it was an app
of its own; its pages are now asset-workbench's build steps (`stages/build/`), and the whole
page follows the same conventions so it reads as one codebase. When this document is vaguer than the code, the code wins;
extend this file rather than diverging from it.

The design language the pages wear — tokens, components, classes — lives in
[`../design/`](../design/README.md). This file is about the JavaScript: how a
page is wired, where state lives, and how it talks to the server. Which shared
component to use for a control, and the contract a reusable one keeps, is
[`ui-components.md`](ui-components.md).

## The stack: vendored Preact, TypeScript compiled one file at a time

Preact, vendored, run as native ES modules, with **nothing fetched at run time** — the page
serves itself to a browser on the local machine and loads only its own files. The modules moved
from `.js` with htm templates to `.ts` / `.tsx` (decided 2026-11-02; `docs/design/decisions.md`),
one at a time; every module that draws or does anything is TypeScript now. The `.js` left is
data: the Czech words under `lib/locales/`.

| file                           | what                                    | version |
| ------------------------------ | --------------------------------------- | ------- |
| `vendor/preact.module.js`      | the component runtime                   | 11.2.0  |
| `vendor/hooks.module.js`       | `useState` and friends                  | 11.2.0  |
| `vendor/jsx-runtime.module.js` | what compiled TSX calls (`jsx`, `jsxs`) | 11.2.0  |

The vendored files are the only run-time dependencies. `hooks.module.js` and
`jsx-runtime.module.js` import the bare specifier `preact`, and the compiled TSX imports
`preact/jsx-runtime`; `index.html`'s import map resolves both. To update a library, download
the file over the one in `vendor/` and keep `vendor/README.md`'s version table in step.

**The compile.** esbuild (pinned, `ESBUILD_VERSION` in `ui/pagebuild.py`) turns each `.ts`
and `.tsx` under `static/` into one `.js` under `src/asset_workbench/ui/compiled/` (untracked)
at the same relative path: no bundle, no import followed, so every module keeps importing the
others by the `.js` URL it always did (`import { Switch } from "../ui/toggles.js"` reaches
`toggles.tsx`'s output), and a `.js` module (the locales) is served as it is. The
static route serves a source `.js` first and the compiled one where there is none; a module is
one kind or the other (`tests/ui/test_pagebuild.py`). `compiled/manifest.json` keeps each
source's SHA-256: the server compiles on start those that changed (with the esbuild node's `npx`
fetches, or an `esbuild` of that version on the PATH) and stops with the command to run when it cannot.

| command                     | what                                                     |
| --------------------------- | -------------------------------------------------------- |
| `task workbench:page`       | compile what changed (`uv run asset-workbench-page`)     |
| `task workbench:page:watch` | compile again on every save, beside `task workbench:dev` |
| `task workbench:types`      | the type check, in Docker (`tests/ui/test_types.py`)     |

node is for compiling and checking, never for serving: the installer compiles before it packs
and the install carries the compiled `.js`, so it never needs node. The Docker test image has
esbuild and tsc on its PATH; `tests/conftest.py` compiles once before a run.

`index.html` is deliberately tiny: it sets `data-theme` on `<html>` before the
stylesheet paints (so there is no flash of the wrong theme), declares the import
map, draws the start's cover (`#boot`, ended by `lib/boot.ts`, taken away on an early error) and
loads `app.js` (`app.tsx`, compiled) as a module. A `<noscript>` says the page needs
JavaScript.

## Types: TypeScript, strict; the locales on JSDoc

tsc only checks (`noEmit`), in two passes over one tree, both run by `tests/ui/test_types.py`
(skipped without `npx`), each counting only its own kind's errors:

- **`.ts` / `.tsx`: strict** (`apps/asset-workbench/tsconfig.json`, `isolatedModules`, since
  esbuild compiles each file alone). A component's props are a `type NameProps` above it, and
  the component says what it returns:

  ```tsx
  import type { JSX } from "preact";

  type AddDialogProps = { onClose: () => void; onAdded: (id: string) => void };

  export function AddDialog({ onClose, onAdded }: AddDialogProps): JSX.Element {
    return <div class="dialog">…</div>;
  }
  ```

  That is Preact's `FunctionComponent<Props>` (React's `React.FC<Props>`) said in the
  signature: one props object, destructured, typed by name. One that may draw nothing
  returns `JSX.Element | null`. TSX checks the props where a component is used,
  `<Switch chekced={on} />` fails, and an element's attributes against Preact's own JSX types
  (`vendor/jsx.d.ts`); the class attribute stays `class`, as in `style.css`'s names.
- **`.js`: JSDoc** (`tsconfig.js.json`, strict off but `strictNullChecks`), for the locales
  left: a module is checked once its first line is `// @ts-check`.
- **Short global names** (`Children`, `AnyRef`, `StateSetter<T>`, the controls' `Choice`,
  `InputHandler`, `Segment`, `MenuItem`) live in `types/page.d.ts`, so no module needs an
  import for them.
- **API answers come from the schema.** `types/api.d.ts` is generated from
  `schemas/workbench-api` (`sh schemas/workbench-api/generate-types.sh`, untracked; the test
  makes it when it is missing or older than the schema). A route in `lib/api.ts` says what it
  answers in its signature, `(id: string): Promise<Answer<"operationId">>`, and takes its body
  as `BodyOf<"operationId">`; a `.ts` module names a schema's shape as `Schema<"Editor">` or a
  call's as `Answer<"getEditors">` / `BodyOf<"setEditorPath">` (`types/wire.d.ts`; not `Body`,
  which is the DOM's fetch interface and wins over a global alias). A page reading a field the
  schema does not have fails the check, so a route change that updates the schema also updates
  the types.
- **The vendored files** are declared by hand beside them (`vendor/*.d.ts`), which tsc reads
  instead of the minified `.js`. A state or ref started as `null` or `[]` is `any` unless it
  is told: `useState<Answer<"getEditors"> | null>(null)`,
  `useRef<HTMLInputElement | null>(null)`. Since Preact 11 `JSX` holds
  only the element types: an event, style or ARIA type is imported from `preact`
  (`import type { TargetedEvent, CSSProperties, AriaRole } from "preact"`), and an
  element's `role` is checked against the roles HTML allows it. A style writes its unit
  (`` `${x}px` ``): a bare number gets no `px` outside `preact/compat`.
- **No `any`**, but where props are spread onto an element of any kind, and there with a
  comment saying so. What the wire carries is `Answer<>`, `BodyOf<>` or `Schema<>`; a value
  whose shape is not known yet is `unknown`, narrowed where it is read. `lib/api.ts` types
  every route's answer, so a caller's `.then((answer) => …)` is typed without a cast.

## Shape: one job per function, short, named for what it holds

The rules every module keeps; `tests/ui/test_shape.py` holds the length line for every
`.ts` and `.tsx` module.

- **One job per function.** A component renders. Its state, effects and server calls go in a
  `use…` hook beside it (`useAnimationEditor` for `AnimationEditor`), and pure logic (what a sheet
  holds, how a list is grouped) in a `*_model.ts` the hook and a test can both read, as the
  sheet's `pack_model.ts` and `animate_model.ts` do.
- **Short.** A component or a hook stays near **50 lines**, a plain function near **30**, a
  file near **250** (past that it becomes a folder, `preact-structure.md`). The test fails
  past **80**: a longer one is split into small named, typed parts in the same module (a
  row, a menu's items, the effect that follows a run), with no change in behaviour.
  `BASELINE` there names what was over it when it came in, each with a reason; it only
  shrinks.
- **Names say what a value is:** `frameIndex`, `selectedRun`, `sheetSize`, never `v`, `s`,
  `p`, `tmp` or `data2`. One letter is for a loop index or a coordinate (`i`, `x`, `y`) and
  nothing else.
  - A boolean reads as a question: `isPlaying`, `hasSheet`, `canDrop`.
  - A handler is `onX` as a prop and `handleX` inside the component that defines it.
  - Props are `type NameProps`; a hook's options `type UseNameOptions` when it has several.
  - No abbreviation the page does not already use (`anim`, `prefs`, `knobs` and `ref` stay).

## A module never goes back to `.js`

A new module is `.ts` (nothing drawn) or `.tsx`. Imports keep naming `.js`, the URL the
compile serves. When a module is changed much it is also brought to the Shape above
(`tests/ui/test_shape.py`).

## Modules: one concern each

Each module is one concern, and carries a prose comment block saying what the module is for and why — not what
each line does.
The shared modules and their jobs (kept in folders; see
[`preact-structure.md`](preact-structure.md)):

| module            | owns                                                                                                 |
| ----------------- | ---------------------------------------------------------------------------------------------------- |
| `app.tsx`         | mounts everything else; its `app/` holds what is open and which step is current (the host's)         |
| `api.ts`          | the wire: every route the server answers, named by surface, each typed by its operation              |
| `hooks.ts`        | shared hooks (`useDebounced`, `useAnswer`, `useFileDrop`; the host's `useTheme`)                     |
| `banner.tsx`      | the one snackbar, via a context provider and `useBanner()`                                           |
| `progress.tsx`    | the one progress bar, via a context provider and `useProgress()` (the host's)                        |
| `chrome.tsx`      | `StageHead`, the heading row every stage opens with; the title bar, tabs and stepper are the host's  |
| `zoom_box.tsx`, … | the build pages' own pieces, one file each (`zoom_box.tsx`, `frame_lightbox.tsx`) |
| `format.ts`       | small pure formatters (path tail; the host's byte count and date)                                    |
| `icons.tsx`       | inline Lucide SVGs, each drawn in `currentColor`                                                     |
| `stages/*`        | one module per step; a step that grows past one file becomes a folder                                |

Once a front-end has more than a dozen modules it stops being flat: see
[`preact-structure.md`](preact-structure.md) for the folders (`lib/`, `ui/`, `state/`,
`shared/`, `stages/`, `panels/`) and the one-way import rule. The module names above
are unchanged; only where they live differs.

Import order in every module: the vendor runtime/hooks first, then `api.js` /
`format.js`, then local modules. Keep it consistent so a diff
never churns the import block.

## Markup: TSX

A component writes its markup as JSX, which esbuild compiles to Preact's automatic runtime
(`import { jsx } from "preact/jsx-runtime"`, written by the compile, never by hand). Nothing
calls `h(...)` by hand.

```tsx
import type { JSX } from "preact";

type StageHeadProps = { title: string; count?: number; actions?: Children };

export function StageHead({ title, count, actions }: StageHeadProps): JSX.Element {
  return <div class="stage-head">
    <span class="stage-title">{title}</span>
    {count != null && <span class="count">{count}</span>}
    {actions && <><span class="grow"></span><div class="actions">{actions}</div></>}
  </div>;
}
```

- Conditionals are `{cond && <p />}` or a ternary; a falsy branch renders nothing. Return
  `null` for "draw nothing at all".
- Lists are `array.map(...)` with a stable `key={...}` on each item.
- A dynamic class is joined with `classes()` (`lib/format.ts`), which drops the names that do not
  apply: `class={classes("cell", on && "selected", className)}`. Class names are the real ones
  from `style.css` — see [`../design/components.md`](../design/components.md).

## Components

A component is a function named in `PascalCase` that takes **one props object,
destructured in the signature**, and returns one JSX tree. Content is passed
as the `children` prop.

- **Presentational by default.** `chrome.tsx` and `ui/slider.tsx` hold no state;
  they take values and callbacks and render. The shell (`app/`) owns what is open and
  which step is current, and passes it down.
- **Stages own their own local state.** A stage component (`stages/build/pick.tsx`,
  etc.) holds its selection, its knobs and its view state with hooks, fetches on
  mount, and calls an `onSaved` / `onContinue` callback up to the shell when the
  chain needs to re-aim.
- **Callbacks are `onX` props**, matching the DOM's own `onClick` / `onInput` /
  `onChange`. Read values off `event.currentTarget`.
- **Remount to reset.** The shell gives a stage a `key` of `stage + ":" + input`,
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
  (`stages/build/edit/store.ts`), so a stage switch — which remounts the component —
  does not throw the work away. Reach for this only when persistence *across a
  remount* is the point; otherwise state belongs in the component.
- **Derive, don't duplicate.** Values like the active id or the selected count
  are computed during render from the state that already exists, not held in a
  second `useState` that can drift.

## The wire: everything through `api.ts`

No stage spells a URL. `lib/api.ts` is the single transport, in two layers: the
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
  for a file; the build steps' `postImage` (`stages/build/api.ts`) for a preview picture.
  `postImage` returns an object URL; the caller revokes it when done.
- **A refusal is a `ServerError` carrying the server's error.** The helpers read
  `{code, message, params, errors}` off a non-OK response and throw it (`status`,
  `code`, `params`, `errors`, and the message as `e.message`), so a stage's `.catch`
  can hand it straight to the banner, which says it with `errorText(e)` in the
  page's language ([errors](errors.md), [i18n](i18n.md)).
- **`query(params)`** builds the query string, dropping `null` / `undefined` —
  the one place params are serialised.
- Routes are grouped into an object per surface (the build steps' `pick`,
  `edit`, `pack`, `compose`, `animate`, in `stages/build/api.ts` over `lib/api.ts`'s transport;
  `gallery`, `settings`, `projects` and the rest in `lib/api.ts`). Add a route to its group; do
  not inline a path in a stage.

## Singletons via context: banner and progress

Two things there is exactly one of — the snackbar and the progress bar — are
held by a provider mounted once at the root in `app.tsx`
(`<FlagsProvider><BannerProvider><ServerHealthProvider><ComfyHealthProvider><ChecksProvider><UpdatesProvider><ProgressProvider><RefineProvider><App/>`), and reached anywhere
through a hook.

- **`useBanner()`** returns the toaster, `showBanner`: say the kind,
  `showBanner.done(text)` for a finished write, `.error(textOrError)` for a
  refused save or a bad value (it stays until closed), `.warn` and `.info`.
  Each takes `ToastOptions` (`action`, `link`, `sticky`, `ms`, `key`) and answers a
  function that closes the toast. This is the one way the page reports
  anything. Never fail silently.
- **`useProgress()`** returns `track(label, (id) => api.call(..., id))` for the
  requests that take a while (opening a project, decoding a video). It sends the
  progress id to the server, polls `/progress/{id}` every 250ms until the
  request settles, and hands the promise back so the caller keeps its own
  `.then` / `.catch`.

## Shared hooks

`lib/hooks.ts` holds the patterns more than one stage needs (the build steps' own sit in
`stages/build/stage_hooks.ts`):

- **`useDebounced(callback, ms)`** — the latest callback fires after the delay,
  so a closure over fresh state is safe to pass on every render.
- **`useTypedQuery(ms)`** — a search box's words as typed (`typed`, `setTyped`) and `q`, the
  trimmed words asked a pause after the typing stops; `searchNow` sets both at once.
- **`useKnobs(defaults, onChange, { ms, initial, key })`** (`stages/build/stage_hooks.ts`) —
  the store-then-refetch pattern pick, pack and animate share: knob values live locally (strings for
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

Icons are hand-copied from Lucide (ISC) and inlined in `ui/icons.tsx`, the same
"copy just what's used" approach as `vendor/`. Each is a small function taking a
`size` prop, rendering an `<svg stroke="currentColor" aria-hidden="true">`. Add
an icon by copying its paths in; do not add an icon package. The size is a name from
`ICON` (`xs` 10, `sm` 12, `md` 14, `lg` 16, `xl` 18; the roles are in
`component-catalog.md`), and a fold's chevron, a menu's ⋯ or a close's ✕ is an icon, never
a text glyph.

## Accessibility and interaction

- Give interactive non-button elements a `role`, `tabIndex` and key handlers
  (a compact `ImageTile`'s picture is a `div` with `role="button"`, so it wires
  `Enter` / `Space` itself).
- Manage focus with a ref when the keyboard drives a grid or a lightbox, and
  `event.preventDefault()` on keys the page handles (arrows, space). Something that takes the
  focus as it shows and gives it back as it goes uses `useFocusInAndBack` (`ui/focus_back.ts`);
  a group where one item is chosen keeps one tab stop and moves by the arrows (`ui/roving.ts`).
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
