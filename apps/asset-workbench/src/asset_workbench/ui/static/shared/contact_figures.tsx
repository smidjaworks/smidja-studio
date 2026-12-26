// The figures of a line-up as a table, one row each: the picture and its name, the rows its head
// and its soles are at, and how tall it is beside the first (contact_sheet.tsx). What is shown was
// found on the picture until it is typed over; a field left empty is as found.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { DataTable, oneGroup } from "../ui/data_table.js";
import type { Column } from "../ui/data_table.js";
import { NumberField } from "../ui/fields.js";
import { figureOf } from "./contact_model.js";
import type { Figure, LineUp, SheetPicture, Shown, Told } from "./contact_model.js";
import { Thumb, libraryRef } from "./thumb.js";

type FigureRow = { picture: SheetPicture; figure: Figure; rows: number; isFirst: boolean; onTell: (patch: Told) => void };
type FieldProps = { label: string; shown: Shown; unit: string; min?: string; max: string; disabled?: boolean; onType: (value: string) => void };

// One number of a figure; emptied, what was found stands in it faintly.
const FigureField = ({ label, shown, unit, min = "0", max, disabled = false, onType }: FieldProps): JSX.Element => (
  <span class="set-knob"><NumberField hideLabel size="sm" label={label} value={shown.value} placeholder={shown.found} unit={unit} min={min} max={max}
    disabled={disabled} onInput={(event) => onType(event.currentTarget.value)} /></span>
);

const PictureCell = ({ picture }: FigureRow): JSX.Element => (
  <span class="row gap-8"><span class="dt-pic"><Thumb item={libraryRef(picture.id)} w={64} /></span>
    <span class="dt-text" title={picture.name}>{picture.name}</span></span>
);

// The rows a figure may stand between: its picture's, once it was measured.
const rowsIn = (row: FigureRow): string => String(row.rows || 65536);

const FIELD = "158px"; // a stepped number, and the cell's own room

const figureColumns = (): Column<FigureRow>[] => [
  { id: "picture", label: t("picture"), cell: (row) => <PictureCell {...row} /> },
  { id: "head", label: t("top of the head"), width: FIELD, cell: (row) => (
    <FigureField label={t("{name}: top of the head", { name: row.picture.name })} shown={row.figure.head} unit="px" max={rowsIn(row)}
      onType={(head) => row.onTell({ head })} />) },
  { id: "soles", label: t("soles"), width: FIELD, cell: (row) => (
    <FigureField label={t("{name}: soles", { name: row.picture.name })} shown={row.figure.soles} unit="px" min="1" max={rowsIn(row)}
      onType={(soles) => row.onTell({ soles })} />) },
  { id: "tall", label: t("how tall"), width: FIELD, cell: (row) => (
    <FigureField label={t("{name}: how tall", { name: row.picture.name })} shown={row.figure.tall} unit="%" min="5" max="2000" disabled={row.isFirst}
      onType={(tall) => row.onTell({ tall })} />) },
];

type FigureTableProps = { pictures: SheetPicture[]; lineUp: LineUp; onTell: (id: string, patch: Told) => void };

export function FigureTable({ pictures, lineUp, onTell }: FigureTableProps): JSX.Element {
  const rows = pictures.map((picture): FigureRow => ({
    picture, figure: figureOf(picture.id, lineUp), rows: lineUp.found.get(picture.id)?.rows || 0,
    isFirst: picture.id === lineUp.against, onTell: (patch) => onTell(picture.id, patch),
  }));
  return (
    <div class="form-rows-list">
      <DataTable<FigureRow> label={t("the pictures")} columns={figureColumns()} groups={oneGroup(rows)}
        keyOf={(row) => row.picture.id} atOf={(row) => rows.indexOf(row)} />
    </div>
  );
}
