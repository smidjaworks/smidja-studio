# vendor

The page runs on two small MIT-licensed libraries (their notices: `LICENSE-preact` here and
htm's header; the root `THIRD_PARTY_NOTICES.md` lists them), vendored so the workbench
never fetches anything at run time:

| file                  | what                                            | version | fetched from                                                               |
| --------------------- | ----------------------------------------------- | ------- | -------------------------------------------------------------------------- |
| preact.module.js      | the component runtime                           | 11.2.0  | https://unpkg.com/preact@11.2.0/dist/preact.mjs                            |
| hooks.module.js       | useState and friends                            | 11.2.0  | https://unpkg.com/preact@11.2.0/hooks/dist/hooks.mjs                       |
| jsx-runtime.module.js | what compiled TSX calls (`jsx`, `jsxs`)         | 11.2.0  | https://unpkg.com/preact@11.2.0/jsx-runtime/dist/jsxRuntime.mjs            |
| htm.module.js         | the `html` templates                            | 3.1.1   | https://unpkg.com/htm@3.1.1/dist/htm.module.js                             |
| jsx.d.ts              | Preact's JSX namespace, for the type check      | 11.2.0  | https://unpkg.com/preact@11.2.0/src/jsx.d.ts (its one import repointed)    |
| dom.d.ts              | each element's attributes, for the type check   | 11.2.0  | https://unpkg.com/preact@11.2.0/src/dom.d.ts (its one import repointed)    |

`hooks.module.js` and `jsx-runtime.module.js` import the bare specifier `preact`,
and esbuild's compiled TSX imports `preact/jsx-runtime`; `index.html` maps both
with an import map — that is the only wiring the files need.

To update: download the files over the ones here, keeping the versions in this
table in step, and check `*.d.ts` beside them still declare what the page uses:
they are hand-written types for the type check (tsc reads them instead of the
minified files) and are never loaded by the page. `jsx.d.ts` and `dom.d.ts` are
Preact's own, with `from './index'` changed to `from './preact.module.js'`, which
re-exports `dom.d.ts` as Preact's index does. Since Preact 11 the package ships only
`.mjs` files; they keep the local `.module.js` names, so the import map and the
`.d.ts` files beside them stay as they are. Event, style and ARIA types
(`TargetedEvent`, `CSSProperties`, `AriaRole`, ...) are imported from `preact`, not
read off `JSX`; and a numeric style value gets no `px` (that is `preact/compat`'s),
so a page style writes its unit.
