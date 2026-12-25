# Colour

Every colour is a token on `:root`. Dark is the base block; `[data-theme="light"]`
and `[data-theme="dusk"]` override it. Component CSS reaches for a token and never
names a value (see [`../drift.md`](../drift.md) for where it still does). A theme's
block also holds for any element that names it (`data-theme="light"`): settings ›
appearance draws each theme's card that way, in the theme's real tokens. The
values below are copied from the stylesheets; [`../tokens.json`](../tokens.json)
holds the same values as data and `tests/ui/test_design_system.py` fails when a
token is defined that this page does not name.

## Roles

Colours are named by what they do, not by what they look like, so a theme can
move them freely.

### Surfaces

From the back of the window to the front. Each step is two or three shades from
the next; a border, not a shadow, separates them.

| token               | what it is                                                                |
| ------------------- | ------------------------------------------------------------------------- |
| `--bg-app`          | the page behind everything                                                |
| `--bg-bar`          | the title bar, the places rail, the set bar, a dialog's or palette's foot |
| `--bg-panel`        | panels, toolbars, dialogs, drawers, the current tab                       |
| `--bg-panel-raised` | what sits on a panel: tiles, cells, chips, tonal buttons, a toast         |
| `--bg-panel-hover`  | the hover of a raised surface, the lit row in a list                      |
| `--bg-input`        | inputs and the select box                                                 |
| `--bg-log`          | the log dock's body, one step darker than the page so it reads as a well  |

### Borders

| token             | what it is                                                    |
| ----------------- | ------------------------------------------------------------- |
| `--border-subtle` | the hairline between panels, rows and bars                    |
| `--border-strong` | the border of controls and raised surfaces; a waiting segment |
| `--border-input`  | a control's border on hover and while open                    |

### Text

| token              | what it is                                                        |
| ------------------ | ----------------------------------------------------------------- |
| `--text-primary`   | headings, values, the current label                               |
| `--text-body`      | body copy, a tonal button's label, a value in a fact              |
| `--text-secondary` | field labels, subtitles, a text button, an icon at rest           |
| `--text-tertiary`  | hints, captions, a place at rest, the folder path, waiting        |
| `--text-faint`     | the faintest marks: key glyphs, dots, the flow arrows in the rail |

### Accents

Each accent has one meaning. An accent with a `-bg` companion is a tint for the
fill behind it (a result line, a held row, a selected filter); text on that tint
is the accent itself.

| token                 | means                                                                      | never                        |
| --------------------- | -------------------------------------------------------------------------- | ---------------------------- |
| `--accent-brand`      | the one primary action of a view; the current place, tab and step; running | decoration, a second action  |
| `--accent-brand-text` | text and icons drawn on the brand accent                                   |                              |
| `--accent-brand-ink`  | the brand accent as text or an icon on a page's surface: darker in light   | a fill or a border           |
| `--accent-info`       | selected, focused, playing, the current phase; sliders and checks          | decoration, a call to action |
| `--accent-info-bg`    | the tint behind something selected or being edited                         |                              |
| `--accent-ok`         | done, kept, rendered                                                       | an action that is not done   |
| `--accent-ok-bg`      | the tint behind a done tick or a kept count                                |                              |
| `--accent-warn`       | paused, held, a warning toast, a toggle that holds something               | an error                     |
| `--accent-warn-bg`    | the tint behind a held row or a pressed hold                               |                              |
| `--accent-danger`     | failed, an error, the yes that removes                                     | an interruption on purpose   |
| `--accent-danger-bg`  | the tint behind an error result                                            |                              |

Green is always *done*, never an action on offer. An image stopped on purpose is
grey stripes, never red. See [`interaction.md`](interaction.md#status-colours).

### Kinds

What a pipeline makes. The colour marks the kind wherever it is shown (a tile's
corner, a pipeline row, the generate tab's dot) and nothing else.

| token          | kind  |
| -------------- | ----- |
| `--kind-image` | image |
| `--kind-video` | video |
| `--kind-audio` | audio |
| `--kind-text`  | text  |

### Identity

Six colours for who a thing is for (a character's round mark in the catalog).
Assigned by index, so the same character keeps its colour. Plum dusk uses dark's.

| token               | first use                  |
| ------------------- | -------------------------- |
| `--id-0` … `--id-5` | catalog marks (`.av-1..5`) |

### Overlays and shadows

| token                 | what it is                                                         |
| --------------------- | ------------------------------------------------------------------ |
| `--scrim`             | the wash behind a dialog or the viewer                             |
| `--rail-scrim`        | the light wash behind the sliding history rail (still clicks)      |
| `--on-media-bg`       | the wash under a mark on a picture (a tile's tick box, star)       |
| `--on-media-text`     | a mark's ring or icon on that wash; both the same every theme      |
| `--on-media-veil`     | the dim over a picture outside a crop being drawn                  |
| `--checker-ground`    | the see-through squares behind a picture with no background        |
| `--checker-panel`     | the same, smaller and lighter, for a swatch on a panel             |
| `--mark-fill`         | a level's marker (a spawn, an exit) on the level's art             |
| `--mark-ink`          | the marker's outline and label on that fill                        |
| `--mark-box`          | play mode's box around the player; the three alike every theme     |
| `--window-close`      | the desktop window's close on hover: Windows' own red, every theme |
| `--window-close-text` | the close's glyph on that red                                      |
| `--shadow-panel`      | a panel's shadow; none in the dark themes                          |
| `--shadow-snackbar`   | the lift of what floats: a toast, a dialog, a menu, the log        |
| `--shadow-thumb`      | a switch thumb's shadow; none in the dark themes                   |

The see-through squares behind a picture with no background are two named gradients, sized
where used (`background: var(--checker-ground) 0 0 / 12px 12px`): `--checker-ground` in
`--bg-panel-raised` and `--bg-app`, `--checker-panel` in `--bg-panel-hover` and `--bg-panel` for
a small swatch on a panel. Edit's canvas keeps its own (`--checker-dark`, `--checker-base`).

### The edit stage

Defined in the build steps' stylesheet (`build.css`), used only by the edit workspace.

| token            | what it is                                        |
| ---------------- | ------------------------------------------------- |
| `--edit-bg`      | the workspace behind the canvas                   |
| `--checker-base` | the light square of the transparency checkerboard |
| `--checker-dark` | the dark square                                   |
| `--grid-line`    | the pixel grid over the canvas                    |
| `--rail-on-bg`   | the current tool's and layer's fill (an ember)    |
| `--rail-on-fg`   | the current tool's icon                           |

A kept frame's mark on the canvas (`.keyed-mark`) is `--accent-ok`, its tick `--bg-app`.

## Values

Plum dusk first: it is the default. Generated with `python scripts/design-tokens.py`
and pasted; the shapes and fonts are listed here too because they are tokens.

| token                 | plum dusk                      | dark                            | light                            |
| --------------------- | ------------------------------ | ------------------------------- | -------------------------------- |
| `--bg-app`            | `#2a2226`                      | `#14161a`                       | `#f4f4f2`                        |
| `--bg-bar`            | `#2f262a`                      | `#181a1f`                       | `#ffffff`                        |
| `--bg-log`            | `#1e1719`                      | `#0f1114`                       | `#f3f0ec`                        |
| `--bg-panel`          | `#33292d`                      | `#1b1e24`                       | `#ffffff`                        |
| `--bg-panel-raised`   | `#3d3135`                      | `#20232a`                       | `#eceeec`                        |
| `--bg-panel-hover`    | `#46393d`                      | `#26282d`                       | `#e3e5e2`                        |
| `--bg-input`          | `#2f262a`                      | `#1b1e24`                       | `#ffffff`                        |
| `--border-subtle`     | `#3a2f33`                      | `#24262c`                       | `#e0e1de`                        |
| `--border-strong`     | `#4a3c40`                      | `#2a2d34`                       | `#d4d5d2`                        |
| `--border-input`      | `#5a4a4f`                      | `#33363e`                       | `#c4c6c2`                        |
| `--text-primary`      | `#f2e6df`                      | `#e6e6e8`                       | `#1c1d1f`                        |
| `--text-body`         | `#dccbc3`                      | `#c7cad1`                       | `#33353a`                        |
| `--text-secondary`    | `#b8a49a`                      | `#8b8f98`                       | `#6a6d70`                        |
| `--text-tertiary`     | `#a69289`                      | `#82868e`                       | `#747679`                        |
| `--text-faint`        | `#5e4f52`                      | `#3f434b`                       | `#c0c2c0`                        |
| `--accent-brand`      | `#f08a4b`                      | `#e2793f`                       | `#e2793f`                        |
| `--accent-brand-text` | `#1f1208`                      | `#1a1200`                       | `#1a1200`                        |
| `--accent-brand-ink`  | `#f08a4b`                      | `#e2793f`                       | `#a94d17`                        |
| `--accent-info`       | `#7a9cf5`                      | `#5e8cf5`                       | `#2f7de0`                        |
| `--accent-info-bg`    | `#33304a`                      | `#1b2740`                       | `#e5eefb`                        |
| `--accent-danger`     | `#f06a5f`                      | `#e2534d`                       | `#d0433c`                        |
| `--accent-danger-bg`  | `#4a2a2a`                      | `#3a2322`                       | `#fbe8e7`                        |
| `--accent-ok`         | `#9ad49a`                      | `#7fd18a`                       | `#2f8a44`                        |
| `--accent-ok-bg`      | `#34402f`                      | `#2a3a2f`                       | `#e3f3e6`                        |
| `--accent-warn`       | `#f0bb5a`                      | `#e0a93b`                       | `#8a5a00`                        |
| `--accent-warn-bg`    | `#4a3a22`                      | `#3a311b`                       | `#fbf0d6`                        |
| `--kind-image`        | `#9ab8ff`                      | `#7fb0ff`                       | `#2a63c4`                        |
| `--kind-video`        | `#d6b0ff`                      | `#c4a5ff`                       | `#7240c9`                        |
| `--kind-audio`        | `#7fd8c8`                      | `#5fd4c8`                       | `#0d7a70`                        |
| `--kind-text`         | `#c0aea6`                      | `#a3a6ae`                       | `#63666c`                        |
| `--id-0`              | `#e8834a`                      | `#d9702f`                       | `#c4601f`                        |
| `--id-1`              | `#d0604c`                      | `#b8452f`                       | `#a8382a`                        |
| `--id-2`              | `#6aa877`                      | `#4f8f5a`                       | `#3d7a49`                        |
| `--id-3`              | `#7592c8`                      | `#5b78a6`                       | `#476a99`                        |
| `--id-4`              | `#a083d2`                      | `#8566b8`                       | `#7352a8`                        |
| `--id-5`              | `#c9a24a`                      | `#b08a2e`                       | `#8f6c14`                        |
| `--scrim`             | `rgba(20, 10, 12, .62)`        | `rgba(0, 0, 0, .7)`             | `rgba(0, 0, 0, .55)`             |
| `--rail-scrim`        | `rgba(20, 10, 12, .28)`        | `rgba(0, 0, 0, .28)`            | `rgba(0, 0, 0, .18)`             |
| `--on-media-bg`       | `rgba(20, 22, 26, .66)`        | `rgba(20, 22, 26, .66)`         | `rgba(20, 22, 26, .66)`          |
| `--on-media-text`     | `#e6e6e8`                      | `#e6e6e8`                       | `#e6e6e8`                        |
| `--on-media-veil`     | `rgba(0, 0, 0, .25)`           | `rgba(0, 0, 0, .25)`            | `rgba(0, 0, 0, .25)`             |
| `--mark-fill`         | `#f6e27a`                      | `#f6e27a`                       | `#f6e27a`                        |
| `--mark-ink`          | `#1d1a14`                      | `#1d1a14`                       | `#1d1a14`                        |
| `--mark-box`          | `#4ad0e5`                      | `#4ad0e5`                       | `#4ad0e5`                        |
| `--window-close`      | `#c42b1c`                      | `#c42b1c`                       | `#c42b1c`                        |
| `--window-close-text` | `#ffffff`                      | `#ffffff`                       | `#ffffff`                        |
| `--shadow-panel`      | `none`                         | `none`                          | `0 1px 2px rgba(0, 0, 0, .03)`   |
| `--shadow-snackbar`   | `0 8px 20px rgba(0, 0, 0, .3)` | `0 8px 20px rgba(0, 0, 0, .25)` | `0 10px 24px rgba(0, 0, 0, .12)` |
| `--shadow-thumb`      | `none`                         | `none`                          | `0 1px 2px rgba(0, 0, 0, .2)`    |
| `--radius-sm`         | `6px`                          | `6px`                           | `6px`                            |
| `--radius-md`         | `8px`                          | `8px`                           | `8px`                            |
| `--control-sm`        | `28px`                         | `28px`                          | `28px`                           |
| `--control-md`        | `34px`                         | `34px`                          | `34px`                           |
| `--control-xs`        | `24px`                         | `24px`                          | `24px`                           |
| `--title-bar-h`       | `44px`                         | `44px`                          | `44px`                           |
| `--status-bar-h`      | `26px`                         | `26px`                          | `26px`                           |
| `--font-ui`           | the same in every theme        |                                 |                                  |
| `--font-mono`         | the same in every theme        |                                 |                                  |
| `--edit-bg`           | `#241d20`                      | `#111216`                       | `#f4f4f2`                        |
| `--checker-base`      | `#33292d`                      | `#111216`                       | `#f4f4f2`                        |
| `--checker-dark`      | `#3d3135`                      | `#1a1c21`                       | `#e6e7e4`                        |
| `--grid-line`         | `rgba(255, 235, 225, .16)`     | `rgba(255, 255, 255, .16)`      | `rgba(0, 0, 0, .22)`             |
| `--rail-on-bg`        | `#4a2f22`                      | `#2a2015`                       | `#fbe6d8`                        |
| `--rail-on-fg`        | `#ffb27f`                      | `#f0a875`                       | `#b8541f`                        |

## Outside the system on purpose

A few colours belong to something else and are not tokens:

- the ComfyUI blue (`#172dd7`, and its 12% wash `rgba(23, 45, 215, .12)`) on
  `.btn.comfy`'s hover, and its yellow (`#F0FF41`) in the ComfyUI mark (`IconComfy`),
  ComfyUI's own colours;
- the colours a picture or a swatch *is* (a palette chip, a board swatch, the
  colour picker), which are data;
- white on a solid accent (`.btn.danger`, a checked switch's thumb, a
  suggested cell's number) and on a picture's dark caption (`.lightbox .cap`);
- thin white or black lines and washes laid over a picture or a level's art, which must read
  on whatever is under them, not on the theme: the level's grid, cut lines and ghosts, a
  brush's ring, the colour picker's point, the stepper's interrupted stripes, a play button's
  lift over a track tile, a swatch's hairline;
- black behind a clip and in compare, white behind a picture that asks for it
  (`#000`, `#fff`): the media's own backdrop, not the chrome's.

Anything else written as a value in component CSS is drift (see
[`../drift.md`](../drift.md)).

## Adding a colour

1. Name it by role (`--accent-…`, `--bg-…`, `--kind-…`), not by hue.
2. Give it a value in all three blocks (dark, light, dusk) unless dark's is
   truly right for another theme (`--on-media-*` and `--mark-*` sit on pictures,
   which no theme changes).
3. `python scripts/design-tokens.py`, then add it to the role table and the
   value table above.
