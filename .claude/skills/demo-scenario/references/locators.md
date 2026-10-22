# Locators that work on asset-workbench's pages

These were lifted from `apps/asset-workbench/tests/e2e/`, where every one of them is
exercised against the real page. Prefer a role and name over a CSS class. When a feature
isn't covered here, grep the e2e tests for it before reading the page source: a selector a
test already relies on is one that works.

```powershell
rg -n "get_by_role|get_by_label|locator\(" apps/asset-workbench/tests/e2e/**/test_<area>*.py
```

Names starting with `^` are `name_re`. Everything else is a plain `name` (add `exact: true`
where it's marked *exact*).

## Shell: rail, tabs, steps, views

| what                  | target                                                                   |
| --------------------- | ------------------------------------------------------------------------ |
| a step in the stepper | `{role: button, name: <step>, within: {role: navigation, name: stages}}` |
| the step that is on   | `{css: ".step.on .step-name"}`                                           |
| rail: catalog place   | `{css: ".place-catalog"}`                                                |
| rail: library place   | `{css: ".place-library"}`                                                |
| rail: prompts place   | `{css: ".place-prompts"}`                                                |
| activity bar          | `{role: button, name_re: "^activity"}`                                   |
| a project tab         | `{css: ".tabs .tab", has_text: "<label>"}`                               |
| snackbar after a save | `{css: ".snackbar"}`                                                     |

The steps are `pipeline`, `prompts`, `generate` and `gallery` (make), then `pick`, `edit`,
`pack` and `animate` (build). Addresses: `#/projects/workflow/<step>`, `#/projects/catalog`,
`#/library`, `#/prompts`, or `/?stage=<step>`.

## Landing page (nothing open)

| what                    | target                                                      |
| ----------------------- | ----------------------------------------------------------- |
| heading                 | `{role: heading, name: "make something worth animating"}`   |
| start from an idea      | `{role: button, name_re: "from an idea"}`                   |
| start from footage      | `{role: button, name_re: "from footage"}`                   |
| path box in the browser | `{css: "[title='type or paste a path, then press Enter']"}` |
| open the folder         | `{role: button, name: "open folder"}`                       |

## Make: pipeline, prompts, generate

| what                 | target                                                                    |
| -------------------- | ------------------------------------------------------------------------- |
| the pipeline chooser | `{css: ".dialog[aria-label='choose a pipeline']"}`                        |
| a pipeline in it     | `{role: button, name_re: "<file>.json"}` within the chooser               |
| use it               | `{role: button, name: "use this pipeline"}`                               |
| on to prompts        | `{role: button, name_re: "continue to prompts"}`                          |
| anchor prompt        | `{label: "anchor prompt (or a rough idea)"}`                              |
| write the variations | `{role: button, name: generate, exact: true}`                             |
| a written prompt row | `{css: ".prow"}`, its text `{css: ".ptext"}`                              |
| save them            | `{role: button, name: "save prompts"}`                                    |
| render               | `{role: button, name_re: "^render \\d+ images?$"}`                        |
| a finished render    | `{css: ".rbox img"}`; the job line `{css: ".job-title"}`                  |
| refine a prompt      | `{role: button, name: "refine this prompt"}` → dialog `"refine a prompt"` |
| describe an image    | `{role: button, name: "from an image"}` → dialog `"describe an image"`    |

## Gallery and library

| what                         | target                                                                                                          |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------- |
| a tile                       | `{css: ".gallery-grid .gallery-tile", nth: 0}`                                                                  |
| select a tile                | `{css: ".gallery-tile .thumb img", nth: 0}` (click)                                                             |
| open the full view           | `dblclick` a tile → dialog `"image details"`                                                                    |
| close a dialog               | `{role: button, name: close, exact: true}`                                                                      |
| group by look                | `{role: button, name: "by look"}`                                                                               |
| build sprites from selection | `{css: ".bulk-build"}`, name the set `{label: "frame set name"}`, confirm `{css: ".dialog-footer .btn.filled"}` |
| library kind filter          | `{css: ".lib-kinds .fchip", has_text: sheets}`                                                                  |
| library drawer               | `{css: ".lib-drawer"}`                                                                                          |

## Build: pick, pack, animate

| what                      | target                                                                                                                                    |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| import a folder of images | `{role: button, name: "from a folder of images"}`, then `{label: path}` + `press Enter`, then `{role: button, name: import, exact: true}` |
| frame set chooser         | `{role: combobox, name: "frame set"}`                                                                                                     |
| a frame on pick           | `{css: ".build-scope img[src*='/build/pick/thumb/']"}`                                                                                    |
| save the sheet            | `{role: button, name: "save sheet"}`                                                                                                      |
| sheet layout              | `{role: group, name: layout}`                                                                                                             |

## Catalog

| what                  | target                                                                                                                                                          |
| --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| a catalog tab         | `{role: tab, name_re: "^Characters"}`                                                                                                                           |
| a row                 | `{css: ".cat-r[role=row]"}`; coverage `{css: ".cat-pct"}`                                                                                                       |
| portrait tile         | `{css: ".pt"}`                                                                                                                                                  |
| choose a portrait     | `{role: button, name: "choose a portrait"}` → dialog `"choose a file to link"`, pick `{css: ".pc .pc-pick"}`, confirm `{role: button, name: "use as portrait"}` |
| portrait at full size | `{role: button, name: "view the portrait at full size"}`                                                                                                        |
| save                  | `{role: button, name: save, exact: true}`                                                                                                                       |
