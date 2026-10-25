# vendor

The page runs on two small MIT-licensed libraries, vendored so the workbench
never fetches anything at run time and no node toolchain is needed to change
it:

| file             | what                  | version | fetched from                                                |
| ---------------- | --------------------- | ------- | ----------------------------------------------------------- |
| preact.module.js | the component runtime | 10.23.2 | https://unpkg.com/preact@10.23.2/dist/preact.module.js      |
| hooks.module.js  | useState and friends  | 10.23.2 | https://unpkg.com/preact@10.23.2/hooks/dist/hooks.module.js |
| htm.module.js    | the `html` templates  | 3.1.1   | https://unpkg.com/htm@3.1.1/dist/htm.module.js              |

`hooks.module.js` imports the bare specifier `preact`, which `index.html`
maps to `preact.module.js` with an import map — that is the only wiring the
three files need.

To update: download the three files over the ones here, keeping the versions
in this table in step, and check `*.d.ts` beside them still declare what the
page uses: they are hand-written types for the type check (tsc reads them
instead of the minified files) and are never loaded by the page.
