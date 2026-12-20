# Icons

Every icon is a [Lucide](https://lucide.dev) path in `ui/icons.tsx`, drawn by one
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
feature's row in settings › features (20), a pipeline's shape card (28), a
missing thumbnail (26–28).

## Rules

- **An icon, never a glyph.** Folds, menus, closes and drag handles draw an icon,
  not ▾ ▴ ▸ ⋯ ⋮ ✕. `×`, `…`, `→` and `›` stay text: sizes and counts, waiting, a
  place you go to, a path through menus ("settings › appearance").
- **Colour comes from the text.** Rest is `--text-secondary` (in the rail
  `--text-tertiary`), hover `--text-primary`, on `--accent-brand` (a place, the
  moon) or `--accent-info` (a pin), danger `--accent-danger`, hold `--accent-warn`.
- **Filled means on.** A starred star, a pinned pin, a small stop. Outline is off.
- **An icon alone has a name.** An icon-only button is `IconButton` (`ui/icon_button.tsx`): its
  one `label` is what a screen reader says and its tooltip (a `hint` only where the tooltip says
  more); the icon itself is `aria-hidden`. Its box follows the icon's `size`. No `.icon-btn` is
  written by hand (`test_no_hand_rolled.py`).
- **A menu's rows all have an icon or none do.** An item menu (⋯), a selection bar's
  *more*, the make list and the assets' right-click menu give every row an `md` icon (`item.icon`, drawn in
  `.dd-icon`): edit… two pages (copy), a frame set's edit with a pipeline a wand, change view a compass, add to the catalog the
  catalog's checklist, compare columns, open a file elsewhere external, rename a pencil,
  open an arrow, close an ✕, remove… a trash can. Tick menus (*show…*) and the keyboard
  menus of tabs and the board (their key at the right) stay without.
- **New icons are Lucide.** Add the path to `ui/icons.tsx` and the name to the
  catalogue; never inline an `<svg>` (`test_no_hand_rolled.py`).
