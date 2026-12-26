// The one export that asks: a contact sheet of the chosen pictures, one PNG downloaded. "a grid"
// fits each picture into its tile, with its prompt and seed under it; "one scale" (approved
// 2026-12-26, picture tools canvas, l4) stands cut-out figures on a line, as tall beside one of
// them as they are said to be. Where each figure's head and soles are is measured by the server
// (`POST /assets/picture/measure`) and shown to be corrected; only what was changed is sent, the
// rest is found again as the sheet is drawn. It closes itself once the sheet is saved; on a
// refusal it stays open and says why.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { t, tn } from "../lib/i18n.js";
import { usePref } from "../lib/prefs.js";
import { useAction } from "../ui/action.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { NumberField } from "../ui/fields.js";
import { FormRow, FormRows } from "../ui/form_rows.js";
import { SelectBox } from "../ui/select.js";
import { Segmented } from "../ui/toggles.js";
import { FigureTable } from "./contact_figures.js";
import { askedOf } from "./contact_model.js";
import type { ContactSheet, SheetPicture, Told } from "./contact_model.js";

// The knobs as typed (the fields hand back text); they are remembered, the figures' heights are not.
type ContactKnobs = { columns: number | string; tile: number | string; caption: string; layout?: Layout };
type Layout = "grid" | "one-scale";

const isContactKnobs = (value: unknown): boolean =>
  !!value && typeof value === "object" && "columns" in value && "tile" in value && "caption" in value;

const captions = (): Segment[] => [["prompt", t("prompt + seed")], ["seed", t("seed only")], ["none", t("nothing")]];
const layouts = (): Segment[] => [["grid", t("a grid")], ["one-scale", t("one scale")]];

const columnsFit = (columns: number | string): boolean => Number(columns) >= 1 && Number(columns) <= 12;
const tileFits = (tile: number | string): boolean => Number(tile) >= 64 && Number(tile) <= 1024;

type RowsProps = { knobs: ContactKnobs; onChange: (knobs: ContactKnobs) => void };

// How many across and how many pixels: both layouts ask it, each in its own words. The row names a
// number; its field keeps the name for the reader only (.set-knob, as the settings' knobs). A number
// out of its range says so under its row.
function ColumnsRow({ knobs, onChange, label, hint }: RowsProps & { label: string; hint: string }): JSX.Element {
  return (
    <FormRow label={label} hint={hint} error={columnsFit(knobs.columns) ? null : t("from 1 to 12")}>
      <span class="set-knob"><NumberField hideLabel label={label} min="1" max="12" value={knobs.columns}
        onInput={(event) => onChange({ ...knobs, columns: event.currentTarget.value })} /></span></FormRow>
  );
}

function TileRow({ knobs, onChange, label, hint }: RowsProps & { label: string; hint: string }): JSX.Element {
  return (
    <FormRow label={label} hint={hint} error={tileFits(knobs.tile) ? null : t("from 64 to 1024 px")}>
      <span class="set-knob"><NumberField hideLabel label={label} unit="px" min="64" max="1024" step="32" value={knobs.tile}
        onInput={(event) => onChange({ ...knobs, tile: event.currentTarget.value })} /></span></FormRow>
  );
}

// A grid's rows: how many across, how big a tile, what goes underneath.
function GridRows(props: RowsProps): JSX.Element {
  const { knobs, onChange } = props;
  return (
    <>
      <ColumnsRow {...props} label={t("columns")} hint={t("how many across, 1 to 12")} />
      <TileRow {...props} label={t("tile")} hint={t("the size of each picture")} />
      <FormRow label={t("under each")}>
        <Segmented label={t("under each")} value={knobs.caption} options={captions()}
          onChange={(caption: string) => onChange({ ...knobs, caption })} /></FormRow>
    </>
  );
}

type LineUpRowsProps = RowsProps & { pictures: SheetPicture[]; lineUp: ReturnType<typeof useLineUp> };

// A line-up's rows: which figure the others are measured against, how tall it is drawn, how many
// stand in a row, and where each one ends.
function LineUpRows({ pictures, lineUp, ...props }: LineUpRowsProps): JSX.Element {
  const { against, setAgainst } = lineUp;
  const options = pictures.map((one) => ({ value: one.id, label: one.name, thumb: api.library.thumbUrl(one.id, 64) }));
  return (
    <>
      <FormRow label={t("measured against")} hint={t("first in the sheet; its height is the dashed line")}>
        <SelectBox label={t("measured against")} value={against} options={options}
          onChange={(event) => setAgainst(event.currentTarget.value)} /></FormRow>
      <TileRow {...props} label={t("its height")} hint={t("on the sheet; the others follow")} />
      <ColumnsRow {...props} label={t("in a row")} hint={t("how many, 1 to 12")} />
      <FormRow label={t("the pictures")} wide
        hint={t("found on each: its highest and its lowest row. Correct one where a hat, a jump or a blade misleads it")}>
        <FigureTable pictures={pictures} first={against} found={lineUp.found} told={lineUp.told} onTell={lineUp.tell} /></FormRow>
    </>
  );
}

// The figures of a line-up: the one measured against, what the server found on each once the
// layout is asked for, and what was typed over it.
function useLineUp(pictures: SheetPicture[], isOn: boolean) {
  const [against, setAgainst] = useState(pictures.length ? pictures[0].id : "");
  const [told, setTold] = useState<Record<string, Told>>({});
  const { answer } = useAnswer(() => (isOn && pictures.length ? api.assets.measure(pictures.map((one) => one.id)) : null),
    [isOn, pictures.map((one) => one.id).join(",")], { empty: null });
  const found = new Map((answer ? answer.pictures : []).map((one) => [one.id, one]));
  const tell = (id: string, patch: Told) => setTold((now: Record<string, Told>) => ({ ...now, [id]: { ...now[id], ...patch } }));
  return { against, setAgainst, told, tell, found };
}

type ContactSheetDialogProps = { pictures: SheetPicture[]; onClose: () => void; onContact: (sheet: ContactSheet) => unknown };

export function ContactSheetDialog({ pictures, onClose, onContact }: ContactSheetDialogProps): JSX.Element {
  const { busy, problem, run } = useAction({ inline: true });
  const [knobs, setKnobs] = usePref<ContactKnobs>("export.contact", { columns: 4, tile: 256, caption: "prompt", layout: "grid" }, { valid: isContactKnobs });
  const layout = knobs.layout || "grid";
  const lineUp = useLineUp(pictures, layout === "one-scale");
  const title = tn(pictures.length, "contact sheet of {n} image", "contact sheet of {n} images");
  const handleSave = () => run(() => onContact(askedOf(knobs, layout, pictures, lineUp)), { onDone: (answer) => answer !== false && onClose() });
  const rows: ComponentChildren = layout === "grid"
    ? <GridRows knobs={knobs} onChange={setKnobs} />
    : <LineUpRows knobs={knobs} onChange={setKnobs} pictures={pictures} lineUp={lineUp} />;
  return (
    <Dialog size="rows" label={title} locked={busy} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <FormRows>
        <FormRow label={t("layout")} hint={t("a grid fits each picture into its tile; one scale stands them on a line")}>
          <Segmented label={t("layout")} value={layout} options={layouts()} onChange={(next: Layout) => setKnobs({ ...knobs, layout: next })} /></FormRow>
        {rows}
        <DialogError error={problem} />
      </FormRows>
      <DialogFoot outcome={t("one PNG, downloaded")} onCancel={onClose} commit={t("download the sheet")} onCommit={handleSave}
        disabled={!pictures.length || !columnsFit(knobs.columns) || !tileFits(knobs.tile)} busy={busy} />
    </Dialog>
  );
}
