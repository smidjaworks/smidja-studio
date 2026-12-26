// A line-up's figures, as numbers: what was typed over what the server found on each picture, how
// tall a figure comes out beside the first, and what the sheet is asked for (contact_sheet.tsx).

// A picture the sheet can show: its id among the assets, its render's, and what it is called.
export type SheetPicture = { id: string; render: string; name: string };
export type ContactSheet = Omit<BodyOf<"exportContactSheet">, "ids">;

// What was typed for a figure; a field left as found is not here, one emptied is "".
export type Told = { head?: string; soles?: string; tall?: string };
export type Found = Schema<"PictureHeight">;
export type Figure = { head: string; soles: string; tall: string };

const typed = (value: string | undefined): number | null => (value === undefined || value.trim() === "" ? null : Number(value));

// The rows a figure stands between: typed, else found.
function rowsOf(found: Found | undefined, told: Told | undefined): { head: number | null; soles: number | null } {
  const isFound = !!found && found.height > 0;
  return {
    head: typed(told?.head) ?? (isFound ? found.top : null),
    soles: typed(told?.soles) ?? (isFound ? found.top + found.height : null),
  };
}

const heightOf = (found: Found | undefined, told: Told | undefined): number | null => {
  const { head, soles } = rowsOf(found, told);
  return head === null || soles === null || soles <= head ? null : soles - head;
};

// A figure's fields as they read: what was typed as it was typed, else what is found; how tall it
// is beside the first as large as it was drawn.
export function figureOf(id: string, first: string, found: Map<string, Found>, told: Record<string, Told>): Figure {
  const { head, soles } = rowsOf(found.get(id), told[id]);
  const own = heightOf(found.get(id), told[id]);
  const other = heightOf(found.get(first), told[first]);
  const drawn = id === first ? "100" : own && other ? String(Math.round((own / other) * 100)) : "";
  return {
    head: told[id]?.head ?? (head === null ? "" : String(head)),
    soles: told[id]?.soles ?? (soles === null ? "" : String(soles)),
    tall: id === first ? "100" : told[id]?.tall ?? drawn,
  };
}

type Knobs = { columns: number | string; tile: number | string; caption: string };
type LineUp = { against: string; told: Record<string, Told> };

// What the sheet is asked for: the knobs as numbers and, at one scale, the figures by their
// render's id with only what was typed for them.
export function askedOf(knobs: Knobs, layout: "grid" | "one-scale", pictures: SheetPicture[], { against, told }: LineUp): ContactSheet {
  const { columns, tile } = { columns: Number(knobs.columns), tile: Number(knobs.tile) };
  const caption = knobs.caption as ContactSheet["caption"]; // the dialog's are the server's; a line-up has names
  if (layout === "grid") return { layout, columns, tile, caption };
  const figures = Object.fromEntries(pictures.map((one) => [one.render, {
    name: one.name, head: typed(told[one.id]?.head), soles: typed(told[one.id]?.soles),
    tall: one.id === against ? null : typed(told[one.id]?.tall),
  }]));
  return { layout, columns, tile, caption, against: pictures.find((one) => one.id === against)?.render ?? null, figures };
}
