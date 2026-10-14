"use strict";

// Moving a keyboard cursor up and down a grid of tiles by where the tiles are drawn, not
// by a column count: a layout that starts a new row for each group (the gallery by prompt
// or by look) has short last rows, so stepping a fixed number of places lands on the wrong
// tile. The row above or below is read off the page instead.

const middle = (rect) => rect.left + rect.width / 2;

// The tile straight above (dir -1) or below (dir 1) `from`, among `tiles` (elements): the
// nearest row past it that way, and in that row the tile whose middle is closest to its
// own. A tile not drawn (display: none) is skipped. null when there is no row that way.
export function tileInRow(tiles, from, dir) {
  const here = from.getBoundingClientRect();
  const drawn = [...tiles]
    .filter((el) => el !== from && el.getClientRects().length > 0)
    .map((el) => ({ el, rect: el.getBoundingClientRect() }));
  const half = here.height / 2;
  const past = drawn.filter(({ rect }) => (dir > 0 ? rect.top > here.top + half : rect.top < here.top - half));
  if (past.length === 0) return null;
  const rowTop = dir > 0 ? Math.min(...past.map((t) => t.rect.top)) : Math.max(...past.map((t) => t.rect.top));
  const row = past.filter(({ rect }) => Math.abs(rect.top - rowTop) < half);
  const centre = middle(here);
  return row.reduce((best, t) =>
    (Math.abs(middle(t.rect) - centre) < Math.abs(middle(best.rect) - centre) ? t : best)).el;
}
