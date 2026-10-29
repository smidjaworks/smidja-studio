# Drift

Where the stylesheets break the system today, recounted on 2026-10-29 (first
counted 2026-10-27). Nothing here was changed when it was written down: the system
was codified as it runs, and each item is a small change of look to be made on
purpose, one at a time, with a look at the page. Strike an item when it is fixed;
`test_design_system.py` keeps new font sizes and odd spacings from joining the
list unannounced.

Counts are rules in `apps/asset-workbench/.../style.css` (aw) and
`libs/sprite-workbench/.../style.css` (sw); line numbers are as of the recount and
move with every edit, so search for the selector.

## Colour

| what                                                                                                             | where                                        | do                                                                                                        |
| ---------------------------------------------------------------------------------------------------------------- | -------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| light text on a dark wash over a picture: `#e6e6e8` on `rgba(20, 22, 26, .66–.78)` or `rgba(0, 0, 0, .45)`       | aw 836, 1994, 3040, 3042, 3334; sw 744       | a token pair `--on-media-text` / `--on-media-bg`, the same in every theme (a picture is not themed)       |
| `#fff` on `rgba(0, 0, 0, .55–.6)` over a picture: compare's A / B tag (`.cmp-tag`), a clip's drop (`.clip-drop`) | aw 2696, 3137                                | the same `--on-media-*` pair                                                                              |
| a tile's tick box (`.sel-box`): a `#9a9ea8` ring and a `#fff` tick over the picture                              | aw 1997                                      | the same `--on-media-*` pair                                                                              |
| `#c7cad1` (dark's `--text-body`) written out                                                                     | sw 652, 690, 732, 1072, 1523 (edit's HUD)    | the HUD is always dark: the same `--on-media-*` pair                                                      |
| `#9aa0aa`, `#17181c`, `#00aaff`, `#8fd3ff` on edit's HUD                                                         | sw 707, 738, 739, 1264, 1524                 | `--on-media-*`, and `--accent-info` for the selected chip                                                 |
| level markers `#f6e27a` / `#1d1a14`, boxes `#4ad0e5`                                                             | aw 3656, 3657, 3697                          | marker colours are data-like; name them `--mark-*` in every theme                                         |
| `#e5675a` as the fallback of `--accent-danger`                                                                   | aw 2517                                      | the token is always defined in aw: drop the fallback                                                      |
| `#101012` behind an animation's "dark" backdrop                                                                  | aw 3448 (and `#f1f1ee` 3449)                 | a chosen backdrop is data, keep; say so in a comment                                                      |
| `#fff` on a solid accent (danger button, switch thumb, a round mark's initials on `--id-*`)                      | aw 9, sw 14                                  | allowed (see colour.md); a `--on-accent` token would make it themable                                     |
| `var(--accent-warn, #e0a93b)` and other fallbacks                                                                | sw, 30 in 21 rules                           | allowed: the fallbacks keep the standalone sprite-workbench page whole                                    |
| `rgba(229, 176, 74, .15)`, a warn wash written out on a level's missing sprite or prop                           | aw 3648, 3652, 3690                          | `--accent-warn-bg`                                                                                        |
| `rgba(0, 0, 0, .18)` behind `.md code` and a code block                                                          | aw 4006, 4008                                | `--bg-panel-raised`, or a token for a code well                                                           |
| the animation player's pixel grid drawn on its canvas in `rgba(128, 128, 128, .25)` (`shared/anim_play.js`)      | aw JS                                        | on a picture: the `--on-media-*` pair, read from the stylesheet as the level's seams read `--accent-warn` |
| the selection's ants and the anchors' handles in fixed black and white                                           | sw 702–704, 1537–1550                        | on a picture, so the same `--on-media-*` pair                                                             |
| light theme: white on brand orange is 3.0:1                                                                      | `.btn.filled` and other brand fills in light | dark text on it, or a darker light-theme brand (`#b8541f`, light's `--rail-on-fg`, reaches 4.9:1)         |
| dark theme: `--accent-info` text on a panel is 3.7:1                                                             | links, the pin, info text in dark            | fine for rings and borders; for text, a lighter info in dark only                                         |

## Type

| size   | rules       | do                                                                                        |
| ------ | ----------- | ----------------------------------------------------------------------------------------- |
| 11.5px | aw 24, sw 7 | per rule: a secondary line is 12, a caption 11                                            |
| 10px   | aw 5, sw 15 | 10.5 (edit's HUD, badges, `.dd-group`)                                                    |
| 9px    | aw 1, sw 6  | 10.5 bold for a badge                                                                     |
| 9.5px  | aw 1        | `.place-badge`: 10.5 bold                                                                 |
| 8px    | aw 1, sw 2  | the flow arrow becomes an icon; edit's tool keys 10.5                                     |
| 13.5px | aw 2        | 13                                                                                        |
| 15px   | aw 4        | 14 for a section head (catalog and drawer h2, `.shape-title`, empty state, `.cmdk-input`) |
| 17px   | aw 1        | 16                                                                                        |
| 18px   | aw 1        | the empty glyph's box; the icon sets it, drop the font size                               |
| 26px   | aw 1        | 24                                                                                        |

## Shape

| radius                          | rules        | do                                                                                                                                                                      |
| ------------------------------- | ------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 10px, 12px                      | aw 17, sw 1  | a chip or tag drawn round with a fixed radius (`.fchip`, `.tag-chip`, `.cmp-tag`) is a pill: 999px; a panel (`.cat-list-box`, `.anim-stage`, `.pt`, `.clip-panel`) is 8 |
| 13px, 14px                      | aw 7         | 14 is the empty glyph's square, keep; the rest take their role's radius                                                                                                 |
| 9px, 7px                        | aw 8, sw 1   | an inner radius is the outer minus the border (8 − 1 = 7, right); 9 → 8                                                                                                 |
| `4px`, `8px`, `6px` written out | aw 96, sw 19 | `--radius-sm` / `--radius-md` where it is the token's role; 4 is an inner radius and stays                                                                              |
| 11px, 17px                      | aw 2         | a pill (`.rf-chip`, `.fchip` in the catalog) drawn with a fixed radius: 999px                                                                                           |

## Spacing

The stylesheets use 6 and 10 as often as 8 and 12, so the scale in
[`foundations/layout.md`](foundations/layout.md#spacing) is the 2px grid they use.
`18px` is between the drawer's parts, its own step (see layout.md); elsewhere take
16 or 20. The odd values left, counted as values in `gap`, `padding` and `margin`
(a `padding: 13px 14px 13px` counts 13 twice); the test fails when a count grows:

| value | count        | do                                                         |
| ----- | ------------ | ---------------------------------------------------------- |
| 3px   | aw 31, sw 17 | 2 or 4; a chip's `2px 7px` padding keeps its height with 2 |
| 5px   | aw 30, sw 4  | 4 or 6                                                     |
| 7px   | aw 23, sw 8  | 6 or 8 (a pill's side padding is 8)                        |
| 9px   | aw 16, sw 3  | 8 or 10                                                    |
| 11px  | aw 2         | 10 or 12                                                   |
| 13px  | aw 3         | 12 or 14 (`.prow`, 581)                                    |
| 21px  | aw 1         | 20                                                         |
| 22px  | aw 10        | 20 or 24                                                   |
| 26px  | aw 2         | 24 or 28                                                   |

## Stacking and motion

- `.newer-pop` (aw 2627) takes z 20, the drawer's rung; `.jobs-pop` shares 32 with
  the ctrl+K palette, which never shows with it; sw `.cp-point` takes 99, on no
  rung: 6, inside its component.
- sw's selection ants march at .6s, the one loop under .7s.
- The same `jspin` turn runs at .8s on a job's spinner (`.jspin`, aw 1228) and
  1.1s on the jobs ring and the loading ring (aw 1160, 2134): one speed.

## Elsewhere

- **sprite-workbench copies the shared tokens.** Its stylesheet repeats the
  shared `:root` blocks so its pages run alone. Its copy has the accents and
  their washes, but not `--bg-log`, `--kind-*` or `--rail-scrim`, which no
  stage uses; a stage that takes one gives it a fallback. The host's tokens win inside
  asset-workbench (`web/scopecss.py`), so the copy only matters standalone.
- **Glyphs.** The rail's flow arrow (`.place.flow::after`, "▾", aw 547) is a text
  glyph, which [`foundations/icons.md`](foundations/icons.md) rules out.
- **The project site** (`site/style.css`) is a hand copy of plum dusk, not checked
  by any test; see [`README.md`](README.md#the-project-site).
