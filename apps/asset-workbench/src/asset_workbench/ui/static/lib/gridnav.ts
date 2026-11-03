// Moving a keyboard cursor up and down a grid of tiles by where the tiles are drawn, not
// by a column count: a layout that starts a new row for each group (the gallery by prompt
// or by look) has short last rows, so stepping a fixed number of places lands on the wrong
// tile. The row above or below is read off the page instead.

type PlacedTile = { element: HTMLElement; rect: DOMRect };

const middle = (rect: DOMRect): number => rect.left + rect.width / 2;

// The drawn tiles past `here` going `direction` (-1 up, 1 down): more than half a tile's height away.
function tilesPast(placed: PlacedTile[], here: DOMRect, direction: number): PlacedTile[] {
  const half = here.height / 2;
  return placed.filter(({ rect }) => (direction > 0 ? rect.top > here.top + half : rect.top < here.top - half));
}

// The tile straight above (direction -1) or below (direction 1) `from`, among `tiles`
// (elements): the nearest row past it that way, and in that row the tile whose middle is
// closest to its own. A tile not drawn (display: none) is skipped. null when there is no row
// that way.
export function tileInRow(tiles: Iterable<Element>, from: Element, direction: number): HTMLElement | null {
  const here = from.getBoundingClientRect();
  const drawn = [...tiles]
    .filter((element) => element !== from && element.getClientRects().length > 0)
    .map((element) => ({ element: element as HTMLElement, rect: element.getBoundingClientRect() }));
  const past = tilesPast(drawn, here, direction);
  if (past.length === 0) return null;
  const tops = past.map((tile) => tile.rect.top);
  const rowTop = direction > 0 ? Math.min(...tops) : Math.max(...tops);
  const row = past.filter(({ rect }) => Math.abs(rect.top - rowTop) < here.height / 2);
  const centre = middle(here);
  const distance = (tile: PlacedTile): number => Math.abs(middle(tile.rect) - centre);
  return row.reduce((best, tile) => (distance(tile) < distance(best) ? tile : best)).element;
}
