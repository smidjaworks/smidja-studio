# vendor

The page runs on two small MIT-licensed libraries, vendored so the workbench
never fetches anything at run time:

| file                  | what                                       | version | fetched from                                                                |
| --------------------- | ------------------------------------------ | ------- | --------------------------------------------------------------------------- |
| preact.module.js      | the component runtime                      | 10.23.2 | https://unpkg.com/preact@10.23.2/dist/preact.module.js                      |
| hooks.module.js       | useState and friends                       | 10.23.2 | https://unpkg.com/preact@10.23.2/hooks/dist/hooks.module.js                 |
| jsx-runtime.module.js | what compiled TSX calls (`jsx`, `jsxs`)    | 10.23.2 | https://unpkg.com/preact@10.23.2/jsx-runtime/dist/jsxRuntime.module.js      |
| htm.module.js         | the `html` templates                       | 3.1.1   | https://unpkg.com/htm@3.1.1/dist/htm.module.js                              |
| jsx.d.ts              | Preact's JSX namespace, for the type check | 10.23.2 | https://unpkg.com/preact@10.23.2/src/jsx.d.ts (its one import repointed)   |

`hooks.module.js` and `jsx-runtime.module.js` import the bare specifier `preact`,
and esbuild's compiled TSX imports `preact/jsx-runtime`; `index.html` maps both
with an import map — that is the only wiring the files need.

To update: download the files over the ones here, keeping the versions in this
table in step, and check `*.d.ts` beside them still declare what the page uses:
they are hand-written types for the type check (tsc reads them instead of the
minified files) and are never loaded by the page. `jsx.d.ts` is Preact's own,
with `from './index'` changed to `from './preact.module.js'`.
