# Scenario format

One YAML file per demo, at `docs/demos/<slug>/scenario.yaml`. demo-scenario writes it,
demo-record (`.claude/skills/demo-record/scripts/record_demo.py`) plays it. This file is the
only description of the format; change it and the runner together.

```yaml
title: "asset-workbench 5.1: the page keeps its place"
covers: v5.0..HEAD            # the range the features came from, for the record
slug: v5-1                    # optional; defaults to the scenario's folder name
viewport: {width: 1440, height: 860}
theme: dusk                   # dusk | light | dark (dark mode)
needs_comfy: true             # false skips the ComfyUI preflight (no render, no describe)
project: empty                # see "project" below
stage: pipeline               # --stage for the launch: open, pipeline, prompts, generate, gallery only
start: /                      # the first address, relative to the game's page
scenes:
  - card: "asset-workbench 5.1\nthe page keeps its place"
    hold: 3
  - caption: "The address now follows the page"
    actions:
      - click: {role: button, name: gallery, within: {role: navigation, name: stages}}
      - pause: 1
    hold: 2.5
  - caption: "Rendering eight variations through ComfyUI"
    speed: 6
    actions:
      - click: {role: button, name_re: "^render \\d+ images?$"}
      - wait_for: {css: ".gallery-tile .thumb img", timeout: 900}
```

## Top level

| key           | default                      | meaning                                                                                                             |
| ------------- | ---------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `title`       | required                     | what the demo is called; repeat it on the opening card                                                              |
| `covers`      | none                         | the git range or tag the features came from                                                                         |
| `slug`        | the folder name              | names the output: `out/<slug>.mp4`                                                                                  |
| `viewport`    | `{width: 1440, height: 860}` | browser size, which is also the video size                                                                          |
| `theme`       | `dark`                       | `dusk`, `light` or `dark`: written to localStorage and the isolated home's preferences before the page loads        |
| `needs_comfy` | `true`                       | when true, the recording refuses to start without ComfyUI                                                           |
| `features`    | the user's own switches      | settings › features turned on or off for this recording by id, e.g. `{voices: false}`                               |
| `project`     | `empty`                      | what the app opens on                                                                                               |
| `stage`       | the app's own choice         | `--stage`: `open`, `pipeline`, `prompts`, `generate`, `gallery` only; a build step goes in `start` (`/?stage=pick`) |
| `start`       | `/`                          | the first address, e.g. `/#/library` or `/?stage=gallery`                                                           |
| `scenes`      | required                     | the scenes, in order                                                                                                |

### `project`

- `empty`: a new empty folder (the app shows its first step, "choose a pipeline").
- `"path/to/folder"` (relative to the repo root): opened **in place**. The app writes its
  state into that folder's `.asset-workbench/`, so only point at a throwaway folder.
- `{seed: path/to/clip.mp4}`: a new folder with that file (or folder) copied in. This
  is the way to give the build steps footage to work on.

Inside text, `{{project}}` expands to the project folder's absolute path and `{{repo}}` to
the repo root's. That's how a `fill` gets a path for the "from footage" or "from a folder of
images" dialogs.

## Scenes

| key       | default | meaning                                                                   |
| --------- | ------- | ------------------------------------------------------------------------- |
| `caption` | none    | the subtitle shown for the whole scene (one short sentence)               |
| `card`    | none    | a full-screen title card instead of the page; `\n` splits title and lines |
| `actions` | `[]`    | what happens, in order                                                    |
| `hold`    | `2.5`   | seconds to stay on the scene after the last action, so it can be read     |
| `speed`   | `1`     | above 1 fast-forwards the scene in the final video (use for render waits) |

Every scene has a `caption` or a `card`. The caption is set **before** the actions run, so
the viewer reads what is about to happen while it happens. A viewer reads about 3 words per
second, so a scene should last at least `words / 3` seconds of real time **after** dividing
by `speed`. Raise `hold` if it doesn't.

What the page plays is kept beside the silent video (demo-record's *Sound*), so whoever cuts it can
lay it in. Only at speed 1: press play in a scene without a `speed`, and let its actions or `hold`
last until the sound is over.

## Actions

Each action is a one-key mapping.

| action       | argument                                  | what it does                                              |
| ------------ | ----------------------------------------- | --------------------------------------------------------- |
| `goto`       | `"#/library"`, `"/?stage=pick"`, full URL | navigate; `#…` and `/…` are joined to the game's URL      |
| `reload`     | `true`                                    | reload the page                                           |
| `back`       | `true`                                    | browser Back                                              |
| `click`      | a target (+ `modifiers`, e.g. `[Shift]`)  | move the visible cursor there, then click                 |
| `dblclick`   | a target                                  | the same, with a double click                             |
| `rightclick` | a target                                  | the same, with the right button (a thing's menu)          |
| `hover`      | a target                                  | move the cursor there and hover                           |
| `drag`       | a target + `dx`, `dy` (pixels)            | press on it, move by that much, let go                    |
| `fill`       | a target + `text`                         | put the text in at once                                   |
| `type`       | a target + `text` (+ `delay` ms, 45)      | type it key by key; use it when the typing is the point   |
| `press`      | `key` (+ an optional target)              | a key, e.g. `Enter`, `Escape`, `ArrowRight`               |
| `scroll`     | a target, or `{y: 400}`                   | scroll a target into view, or wheel by `y` pixels         |
| `wait_for`   | a target (+ `state`, default `visible`)   | wait until it's there; `state: hidden` waits for it to go |
| `pause`      | seconds                                   | do nothing, so the viewer can look                        |

Any action that has a target also takes `timeout` in **seconds** (default 15). Waits for a
real render or a real LLM answer need minutes, e.g. `timeout: 900`.

## Targets

Each target names exactly one of these, which map to Playwright the same way the e2e tests
use them:

| key                | Playwright                                    |
| ------------------ | --------------------------------------------- |
| `role` + `name`    | `get_by_role(role, name=name)`                |
| `role` + `name_re` | `get_by_role(role, name=re.compile(name_re))` |
| `label`            | `get_by_label(label)`                         |
| `text`             | `get_by_text(text)`                           |
| `css`              | `locator(css)`                                |

These modifiers can be added to any of them:

- `exact: true` for an exact name, label or text match.
- `has_text: "..."` filters to the elements that contain that text.
- `nth: 2` picks a match (0-based). Without it, the **first** match is used.

`click`, `dblclick`, `rightclick`, `hover` and `drag` also take `at: {x: 150, y: 430}`, a point
in pixels from the target's top-left corner, for one spot on a big target such as the edit
picture (`{css: "canvas.pixels"}`). Without it they land on the target's middle.
- `within: <target>` searches inside another target, e.g.
  `{role: button, name: prompts, within: {role: navigation, name: stages}}`.
