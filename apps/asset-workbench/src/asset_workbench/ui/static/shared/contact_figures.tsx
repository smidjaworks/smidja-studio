// The figures of a line-up as a table, one row each: the picture and its name, the rows its head
// and its soles are at, and how tall it is beside the first (contact_sheet.tsx). What is shown was
// found on the picture until it is typed over; a field emptied is found again.

import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { DataTable, oneGroup } from "../ui/data_table.js";
import type { Column } from "../ui/data_table.js";
import { NumberField } from "../ui/fields.js";
import { figureOf } from "./contact_model.js";
import type { Figure, Found, SheetPicture, Told } from "./contact_model.js";

type FigureRow = { picture: SheetPicture; figure: Figure; rows: number; isFirst: boolean; onTell: (patch: Told) => void };
type FieldProps = { label: string; value: string; unit: string; min?: string; max: string; disabled?: boolean; onType: (value: string | undefined) => void };

// One number of a figure; emptied, it is as it was found.
const FigureField = ({ label, value, unit, min = "0", max, disabled = false, onType }: FieldProps): JSX.Element => (
  <span class="set-knob"><NumberField hideLabel size="sm" label={label} value={value} unit={unit} min={min} max={max} disabled={disabled}
    onInput={(event) => onType(event.currentTarget.value || undefined)} /></span>
);

const PictureCell = ({ picture }: FigureRow): JSX.Element => (
  <span class="row gap-8"><span class="dt-pic"><img src={api.library.thumbUrl(picture.id, 64)} alt="" loading="lazy" /></span>
    <span class="dt-text" title={picture.name}>{picture.name}</span></span>
);

// The rows a figure may stand between: its picture's, once it was measured.
const rowsIn = (row: FigureRow): string => String(row.rows || 65536);

const FIELD = "158px"; // a stepped number, and the cell's own room

const figureColumns = (): Column<FigureRow>[] => [
  { id: "picture", label: t("picture"), cell: (row) => <PictureCell {...row} /> },
  { id: "head", label: t("top of the head"), width: FIELD, cell: (row) => (
    <FigureField label={t("{name}: top of the head", { name: row.picture.name })} value={row.figure.head} unit="px" max={rowsIn(row)}
      onType={(head) => row.onTell({ head })} />) },
  { id: "soles", label: t("soles"), width: FIELD, cell: (row) => (
    <FigureField label={t("{name}: soles", { name: row.picture.name })} value={row.figure.soles} unit="px" min="1" max={rowsIn(row)}
      onType={(soles) => row.onTell({ soles })} />) },
  { id: "tall", label: t("how tall"), width: FIELD, cell: (row) => (
    <FigureField label={t("{name}: how tall", { name: row.picture.name })} value={row.figure.tall} unit="%" min="5" max="2000" disabled={row.isFirst}
      onType={(tall) => row.onTell({ tall })} />) },
];

type FigureTableProps = {
  pictures: SheetPicture[]; first: string; found: Map<string, Found>; told: Record<string, Told>; onTell: (id: string, patch: Told) => void;
};

export function FigureTable({ pictures, first, found, told, onTell }: FigureTableProps): JSX.Element {
  const rows = pictures.map((picture): FigureRow => ({
    picture, figure: figureOf(picture.id, first, found, told), rows: found.get(picture.id)?.canvas_height || 0,
    isFirst: picture.id === first, onTell: (patch) => onTell(picture.id, patch),
  }));
  return (
    <div class="form-rows-list">
      <DataTable<FigureRow> label={t("the pictures")} columns={figureColumns()} groups={oneGroup(rows)}
        keyOf={(row) => row.picture.id} atOf={(row) => rows.indexOf(row)} />
    </div>
  );
}
