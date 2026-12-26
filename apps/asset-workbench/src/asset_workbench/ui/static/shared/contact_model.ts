// A line-up's figures, as numbers: what was typed over what the server found on each picture, how
// tall a figure comes out beside the first, why it cannot stand so, and what the sheet is asked for
// (contact_sheet.tsx).

import { t } from "../lib/i18n.js";
import { number } from "../ui/fields.js";

// A picture the sheet can show: its id among the assets, and what it is called.
export type SheetPicture = { id: string; name: string };
export type ContactSheet = Omit<BodyOf<"exportLibraryContact">, "ids">;

// What was typed for a figure; a field left as found is not here, one emptied is "" and is as found.
export type Told = { head?: string; soles?: string; tall?: string };
export type Found = Schema<"FigureFound">;
export type LineUp = { against: string; found: Map<string, Found>; told: Record<string, Told> };

// A field as it reads: what stands in it, and what is found, shown while it is empty.
export type Shown = { value: string; found: string };
export type Figure = { head: Shown; soles: Shown; tall: Shown };

const [LEAST_TALL, MOST_TALL] = [5, 2000]; // percent of the first, as the server takes it

const isTyped = (value: string | undefined): value is string => value !== undefined && value.trim() !== "";
// What was typed as a number, null when it is none; what was found when nothing was typed.
const typedOr = (value: string | undefined, found: number | null): number | null => (isTyped(value) ? number(value) : found);

type Rows = { head: number | null; soles: number | null };

// The rows a figure stands between: typed, else found.
function rowsOf(id: string, { found, told }: LineUp): Rows {
  const own = found.get(id);
  const isFound = !!own && !own.why;
  return { head: typedOr(told[id]?.head, isFound ? own.head : null), soles: typedOr(told[id]?.soles, isFound ? own.soles : null) };
}

const heightOf = ({ head, soles }: Rows): number | null => (head === null || soles === null || soles <= head ? null : soles - head);

// How tall a figure is beside the first when nothing is said: as large as it was drawn.
function drawnTall(id: string, lineUp: LineUp): number | null {
  const [own, first] = [heightOf(rowsOf(id, lineUp)), heightOf(rowsOf(lineUp.against, lineUp))];
  return own === null || first === null ? null : (own / first) * 100;
}

const shown = (typed: string | undefined, found: number | null | undefined): Shown => {
  const word = found === null || found === undefined ? "" : String(Math.round(found));
  return { value: typed ?? word, found: word };
};

export function figureOf(id: string, lineUp: LineUp): Figure {
  const { found, told, against } = lineUp;
  const own = found.get(id);
  const isFound = !!own && !own.why;
  return {
    head: shown(told[id]?.head, isFound ? own.head : null),
    soles: shown(told[id]?.soles, isFound ? own.soles : null),
    tall: id === against ? shown(undefined, 100) : shown(told[id]?.tall, drawnTall(id, lineUp)),
  };
}

// ---- why not ----

function whyMissing(name: string, found: Found | undefined): string | null {
  if (!found) return null; // not measured yet
  if (found.why === "uncut") return t("{name} has its background still; cut it out before it is lined up", { name });
  if (found.why === "empty") return t("nothing shows in {name}", { name });
  return found.why ? t("{name} is gone from disk, or is no picture", { name }) : null;
}

function whyNotSo({ id, name }: SheetPicture, lineUp: LineUp): string | null {
  const rows = lineUp.found.get(id)?.rows ?? 0;
  const { head, soles } = rowsOf(id, lineUp);
  const isWhole = Number.isInteger(head) && Number.isInteger(soles);
  if (!isWhole || head! < 0 || soles! > rows || soles! <= head!) {
    return t("{name}: the top of the head goes above the soles, both inside its {rows} px", { name, rows });
  }
  const tall = id === lineUp.against ? 100 : typedOr(lineUp.told[id]?.tall, drawnTall(id, lineUp));
  return tall !== null && tall >= LEAST_TALL && tall <= MOST_TALL ? null
    : t("{name}: how tall goes from {lo} to {hi} %", { name, lo: LEAST_TALL, hi: MOST_TALL });
}

// Why the sheet cannot be drawn so, of the first picture it is true of; null when it can.
export function whyNot(pictures: SheetPicture[], lineUp: LineUp): string | null {
  for (const picture of pictures) {
    const why = whyMissing(picture.name, lineUp.found.get(picture.id)) ?? whyNotSo(picture, lineUp);
    if (why) return why;
  }
  return null;
}

// ---- what is asked ----

type Knobs = { columns: number | string; tile: number | string; caption: string };

// What the sheet is asked for: the knobs as numbers and, at one scale, each picture's name with
// only what was typed for it.
export function askedOf(knobs: Knobs, layout: "grid" | "one-scale", pictures: SheetPicture[], { against, told }: LineUp): ContactSheet {
  const [columns, tile] = [Number(knobs.columns), Number(knobs.tile)];
  const caption = knobs.caption as ContactSheet["caption"]; // the dialog's are the server's; a line-up has names
  if (layout === "grid") return { layout, columns, tile, caption };
  const figures = Object.fromEntries(pictures.map(({ id, name }) => [id, {
    name, head: typedOr(told[id]?.head, null), soles: typedOr(told[id]?.soles, null),
    tall: id === against ? null : typedOr(told[id]?.tall, null),
  }]));
  return { layout, columns, tile, caption, against, figures };
}
