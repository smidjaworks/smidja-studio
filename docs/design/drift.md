# Drift

Where the stylesheets break the system today, counted on 2026-10-25. Nothing here
was changed when it was written down: the system was codified as it runs, and
each item is a small change of look to be made on purpose, one at a time, with a
look at the page. Strike an item when it is fixed; `test_design_system.py` keeps
new sizes from joining the list unannounced.

Counts are rules in `apps/asset-workbench/.../style.css` (aw) and
`libs/sprite-workbench/.../style.css` (sw).

## Colour

| what                                                                                                       | where                                        | do                                                                                                  |
| ---------------------------------------------------------------------------------------------------------- | -------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| light text on a dark wash over a picture: `#e6e6e8` on `rgba(20, 22, 26, .66–.78)` or `rgba(0, 0, 0, .45)` | aw 828, 1846, 2760, 2762, 3056; sw 729       | a token pair `--on-media-text` / `--on-media-bg`, the same in every theme (a picture is not themed) |
| `#c7cad1` (dark's `--text-body`) written out                                                               | sw 640, 678, 717, 1054, 1503 (edit's HUD)    | the HUD is always dark: the same `--on-media-*` pair                                                |
| `#9aa0aa`, `#17181c`, `#00aaff`, `#8fd3ff` on edit's HUD                                                   | sw 695, 723, 1241, 1504                      | `--on-media-*`, and `--accent-info` for the selected chip                                           |
| level markers `#f6e27a` / `#1d1a14`, boxes `#4ad0e5`                                                       | aw 3298, 3299, 3339                          | marker colours are data-like; name them `--mark-*` in every theme                                   |
| `#e5675a` as the fallback of `--accent-danger`                                                             | aw 2308                                      | the token is always defined in aw: drop the fallback                                                |
| `#101012` behind an animation's "dark" backdrop                                                            | aw 3169 (and `#f1f1ee` 3170)                 | a chosen backdrop is data, keep; say so in a comment                                                |
| `#fff` on a solid accent (danger button, switch thumb)                                                     | aw 9, sw 13                                  | allowed (see colour.md); a `--on-accent` token would make it themable                               |
| `var(--accent-warn, #e0a93b)` and other fallbacks                                                          | sw, 22 + 9                                   | allowed: the fallbacks keep the standalone sprite-workbench page whole                              |
| light theme: white on brand orange is 3.0:1                                                                | `.btn.filled` and other brand fills in light | dark text on it, or a darker light-theme brand (`#b8541f`, light's `--rail-on-fg`, reaches 4.9:1)   |
| dark theme: `--accent-info` text on a panel is 3.7:1                                                       | links, the pin, info text in dark            | fine for rings and borders; for text, a lighter info in dark only                                   |

## Type

| size   | rules       | do                                                              |
| ------ | ----------- | --------------------------------------------------------------- |
| 11.5px | aw 23, sw 7 | per rule: a secondary line is 12, a caption 11                  |
| 10px   | aw 4, sw 15 | 10.5 (edit's HUD, badges, `.dd-group`)                          |
| 9px    | sw 6        | 10.5 bold for a badge                                           |
| 9.5px  | aw 1        | `.place-badge`: 10.5 bold                                       |
| 8px    | aw 1, sw 2  | the flow arrow becomes an icon; edit's tool keys 10.5           |
| 13.5px | aw 2, sw 1  | 13                                                              |
| 15px   | aw 4        | 14 for a section head (catalog h2, `.shape-title`, empty state) |
| 17px   | aw 2        | 16                                                              |
| 18px   | aw 1        | the empty glyph's box; the icon sets it, drop the font size     |
| 26px   | aw 1        | 24                                                              |

## Shape

| radius                          | rules      | do                                                                                                                                                                      |
| ------------------------------- | ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 10px, 12px                      | aw 16      | a chip or tag drawn round with a fixed radius (`.fchip`, `.tag-chip`, `.cmp-tag`) is a pill: 999px; a panel (`.cat-list-box`, `.anim-stage`, `.pt`, `.clip-panel`) is 8 |
| 13px, 14px                      | aw 7       | 14 is the empty glyph's square, keep; the rest take their role's radius                                                                                                 |
| 9px, 7px                        | aw 8, sw 1 | an inner radius is the outer minus the border (8 − 1 = 7, right); 9 → 8                                                                                                 |
| `4px`, `8px`, `6px` written out | aw 87      | `--radius-sm` / `--radius-md` where it is the token's role; 4 is an inner radius and stays                                                                              |

## Spacing

The stylesheets use 6 and 10 as often as 8 and 12, so the scale in
[`foundations/layout.md`](foundations/layout.md#spacing) is the 2px grid they use.
Odd gaps left: `3px` (aw 14, sw 5), `5px` (aw 5), `7px` (aw 4) and `22px`
(aw 4). Take the even step beside each.

## Elsewhere

- **sprite-workbench copies the shared tokens.** Its stylesheet repeats the
  shared `:root` blocks so its pages run alone, and its copy has no
  `--accent-warn` (hence the fallbacks above). The host's tokens win inside
  asset-workbench (`web/scopecss.py`), so the copy only matters standalone.
- **Glyphs.** The rail's flow arrow (`.place.flow::after`, "▾") is a text glyph,
  which [`foundations/icons.md`](foundations/icons.md) rules out.
