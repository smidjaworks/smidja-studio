# Icons

Every icon is a [Lucide](https://lucide.dev) path in `ui/icons.js`, drawn by one
`Icon` on a 24-unit box: `stroke="currentColor"`, `stroke-width` 2, round caps and
joins, no fill unless `filled`; `stroke` thickens one that must read at a small
size on a busy ground (the job spinner and ticks, 3). An icon takes its button's or label's text colour,
so it follows the theme and the state (hover, on, danger) with no CSS of its own.

The list of icons and their names is kept in
[`../../spec/component-catalog.md`](../../spec/component-catalog.md#2-general-controls-ui)
(`test_spec_icons.py` keeps it whole). This page is how they are sized and used.

## Scale

| size | px  | for                                                                     |
| ---- | --- | ----------------------------------------------------------------------- |
| `xs` | 10  | a chip's ✕, a tree's fold chevron, an arrow inside a line of text       |
| `sm` | 12  | a dropdown's or a fold's chevron, the icons in small buttons and rows   |
| `md` | 14  | toolbar, title-bar and icon buttons, a dialog's, drawer's or viewer's ✕ |
| `lg` | 16  | a toast's kind, a player's play, a pipeline's kind                      |
| `xl` | 18  | the default: a job's state, a rail-sized glyph                          |

Display art alone takes a number: a rail place (20), an empty state (20), a
pipeline's shape card (28), a missing thumbnail (26–28).

## Rules

- **An icon, never a glyph.** Folds, menus, closes and drag handles draw an icon,
  not ▾ ▴ ▸ ⋯ ⋮ ✕. `×`, `…`, `→` and `›` stay text: sizes and counts, waiting, a
  place you go to, a path through menus ("settings › appearance").
- **Colour comes from the text.** Rest is `--text-secondary` (in the rail
  `--text-tertiary`), hover `--text-primary`, on `--accent-brand` (a place, the
  moon) or `--accent-info` (a pin), danger `--accent-danger`, hold `--accent-warn`.
- **Filled means on.** A starred star, a pinned pin, a small stop. Outline is off.
- **An icon alone has a name.** An icon button carries `aria-label` and a `title`;
  the icon itself is `aria-hidden`.
- **New icons are Lucide.** Add the path to `ui/icons.js`, and to
  sprite-workbench's copy (`ui/static/icons.js`), and the name to the catalogue; never inline an `<svg>` (`test_no_hand_rolled.py`).
