# Locators that work on asset-workbench's pages

Selectors go stale with the page, so this file keeps few and says where the live ones are.
Prefer a role and name over a CSS class, and take both from something that runs:

1. **A guide run that films the same place.** `docs/guide/runs/*/scenario.yaml` are in this
   skill's own format and were filmed on the app: `before-you-start` (settings, the pipeline
   chooser), `start-on-the-board`, `make-the-character` and `make-her-dance` (generate, assets,
   pick), `sheet-and-animation`, `into-the-catalog`, `on-the-edit-page`.
2. **The browser test of the feature.** A selector a test relies on is one that works:

   ```powershell
   rg -n "get_by_role|get_by_label|locator\(" apps/asset-workbench/tests/e2e -g "test_*<word>*.py"
   ```

3. **The page source**, for the `aria-label`, role or visible text, when neither has it.

A few the runs use everywhere (`name` is the whole name with `exact: true`, `^` is a `name_re`):

| what                         | target                                                                      |
| ---------------------------- | --------------------------------------------------------------------------- |
| a place on the rail          | `{css: ".place-catalog"}`, `.place-sheet`, `.place-assets`                  |
| a step of generate           | `{css: ".step", has_text: "render"}`                                        |
| a new generate tab           | `{role: button, name: "new tab"}`                                           |
| the pipeline chooser         | `{role: dialog, name: "choose a pipeline"}`                                 |
| a written prompt             | `{css: ".prow", nth: 0}`                                                    |
| a run that has rendered      | `{css: ".job-title", has_text: "Rendered"}` with a long `timeout`           |
| on to the next step or place | `{css: ".step-handoff"}`                                                    |
| an asset, and selecting it   | `{css: ".gallery-tile", nth: 0}`, click `{css: ".gallery-tile .thumb img"}` |
| the picture edit works on    | `{css: "canvas.pixels"}`                                                    |
| save the sheet               | `{role: button, name: "save sheet"}`                                        |
| a row of the catalog         | `{css: ".cat-item", has_text: "<name>"}`                                    |
| an empty board               | `{css: ".bd-empty"}`                                                        |
| settings                     | `{role: button, name: "settings"}`                                          |

Places are addresses too: `goto: "#/board"`, `#/generate`, `#/assets`, `#/edit`, `#/sheet`,
`#/catalog`.
