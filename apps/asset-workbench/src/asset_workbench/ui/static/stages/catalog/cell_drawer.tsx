// The editor for one cell of the matrix: one animation of one character (or of an asset), every
// direction it has. The directions are a compass around the character: pick the ones this change is
// for, and what is typed applies to those, so a whole cell is set at once and one direction by itself.
// Nothing is written until save.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Avatar, stagesOf, statusMeta } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import * as api from "../../lib/api.js";
import { Drawer } from "../../ui/drawer.js";
import { useAnswer } from "../../lib/hooks.js";
import { Field, NotesField } from "./fields.js";
import { text, whole, wholeField } from "./state.js";
import { CellSounds, useCellSounds } from "./cell_sounds.js";
import type { AnimType, CatalogAnimation, CatalogContext, CatalogData, CatalogDrawer } from "./state.js";
import { ConfirmDialog } from "../../shared/confirm.js";
import { openDirections } from "./directions.js";
import type { DirectionsOpen } from "./directions.js";
import type { DirectionsOwner } from "./directions.js";
import { Compass, FileLinks, FormFields, MakeOffer, QuickPicks, StagesNote } from "./cell_drawer_parts.js";
import type { CellForm, FileChanges, SlotRows } from "./cell_drawer_parts.js";
import { t, tn } from "../../lib/i18n.js";

type Status = Schema<"Status">;
type Priority = Schema<"Priority">;
type CellDrawerProps = Pick<CatalogContext, "data" | "act" | "reload" | "onOpenSet" | "onUseProject" | "onSoundTab"> & {
  drawer: Extract<CatalogDrawer, { kind: "cell" | "assetAnim" | "lookAnim" }>;
  still?: boolean;
  onClose: () => void;
};

// Compass order, clockwise from up (the server's order); the layout puts each one where it points.
const COMPASS: Record<number, Array<Array<string | null>>> = {
  1: [[""]],
  2: [["left", null, "right"]],
  4: [[null, "up", null], ["left", null, "right"], [null, "down", null]],
  8: [["up_left", "up", "up_right"], ["left", null, "right"], ["down_left", "down", "down_right"]],
};
const ORDER = ["", "up", "up_right", "right", "down_right", "down", "down_left", "left", "up_left"];

type CellOwner = DirectionsOwner & { role?: string; directions?: number };

// A look's drawn animation is a cell of its own, in her directions: named "Fox · with the staff".
function lookOwner(data: CatalogData, lookId: string): CellOwner | undefined {
  const look = data.looks.find((one) => one.id === lookId);
  const her = look && data.characters.find((c) => c.id === look.character_id);
  return look && her ? { id: look.id, name: `${her.name} · ${look.name}`, role: her.role, directions: her.directions } : undefined;
}

// Which owner field a cell's animations are found by.
const OWNED_BY = { cell: "character_id", assetAnim: "asset_id", lookAnim: "look_id" } as const;

// The cell's owner, type, compass and saved slots.
export function cellOf(data: CatalogData, drawer: CellDrawerProps["drawer"]) {
  const isAsset = drawer.kind === "assetAnim";
  const owner: CellOwner | undefined = isAsset ? data.assets.find((a) => a.id === drawer.ownerId)
    : drawer.kind === "lookAnim" ? lookOwner(data, drawer.ownerId) : data.characters.find((c) => c.id === drawer.ownerId);
  const type = data.anim_types.find((a) => a.id === drawer.typeId);
  const layout = COMPASS[isAsset ? 1 : owner?.directions ?? 0] || COMPASS[1];
  const directions = layout.flat().filter((d): d is string => d !== null).sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b));
  const rows: SlotRows = Object.fromEntries(
    data.animations.filter((a) => a.anim_type_id === drawer.typeId && a[OWNED_BY[drawer.kind]] === drawer.ownerId)
      .map((a) => [a.direction, a]),
  );
  return { isAsset, owner, type, layout, directions, rows };
}

// Directions with no frame set, when another has one to make them from (4A·3).
function makeOf(directions: string[], rows: SlotRows, isAsset: boolean) {
  const isSet = (d: string) => rows[d]?.source?.kind === "frameset";
  const toMake = !isAsset && directions.length > 1 && directions.some(isSet)
    ? directions.filter((d) => !isSet(d) && !(rows[d] && rows[d]?.status === "approved")) : [];
  return { toMake, from: directions.filter(isSet) };
}

// A character's moves with sides still to make from one they have: each as its dialog is opened
// (directions.ts), with how many sides it lacks.
export function missingCells(data: CatalogData, character: { id: string; name: string }): Array<{ open: DirectionsOpen; type: string; count: number }> {
  return data.anim_types.flatMap((type) => {
    const drawer = { kind: "cell" as const, ownerId: character.id, typeId: type.id };
    const { directions, rows, isAsset } = cellOf(data, drawer);
    const { toMake } = makeOf(directions, rows, isAsset);
    return toMake.length ? [{ open: { ...drawer, name: `${character.name} ${type.name}` }, type: type.name, count: toMake.length }] : [];
  });
}

const formOf = (first: Partial<CatalogAnimation>, type: AnimType | undefined): CellForm => ({
  status: first.status || "planned", priority: first.priority || "must", frames: text(first.frames ?? type?.frames),
  fps: text(first.fps ?? type?.fps), frame_w: text(first.frame_w), frame_h: text(first.frame_h),
  source: first.source || null, notes: first.notes || "",
});

// The directions picked, the form, the files changed, and the dialogs open over the drawer.
function useCellDrawer(directions: string[], rows: SlotRows, type: AnimType | undefined) {
  const [picked, setPicked] = useState(directions);
  const [form, setForm] = useState(() => formOf(rows[picked[0]] || {}, type));
  const [files, setFiles] = useState<FileChanges>({});
  const [isResetting, setResetting] = useState(false);
  const set = (change: Partial<CellForm>) => setForm((now) => ({ ...now, ...change }));
  const lead = rows[picked[0]];
  const [history] = useAnswer(() => (lead ? api.catalog.history("animation", lead.id).then((answer) => answer.history) : null),
    [lead && lead.id, lead && lead.status], { initial: [], empty: [] });
  const toggle = (name: string) => setPicked((now) => (now.includes(name) ? now.filter((d) => d !== name) : [...now, name]));
  return { picked, setPicked, toggle, form, set, files, setFiles, isResetting, setResetting, history: history || [] };
}

export function CellDrawer({ data, drawer, act, reload, still, onClose, onOpenSet, onUseProject, onSoundTab }: CellDrawerProps): JSX.Element | null {
  const { isAsset, owner, type, layout, directions, rows } = cellOf(data, drawer);
  const cell = useCellDrawer(directions, rows, type);
  const character = drawer.kind === "cell" ? data.characters.find((c) => c.id === drawer.ownerId) : undefined;
  const sounds = useCellSounds(character, act);
  const { picked, form, set } = cell;
  if (!owner || !type) return null;
  // The stages of the frame set the picked directions are linked to, as saved (not as being edited).
  const savedRows = picked.map((d) => rows[d]).filter((row): row is CatalogAnimation => !!row);
  const stages = stagesOf(savedRows);
  const save = (status = form.status) => sounds.save().then((isKept) => isKept === undefined ? undefined : act(api.catalog.animations.save({
      [OWNED_BY[drawer.kind]]: owner.id,
      anim_type_id: type.id, directions: picked,
      status: status as Status, priority: form.priority as Priority, // the form's choices are the schema's
      frames: wholeField(form.frames), fps: wholeField(form.fps),
      frame_w: wholeField(form.frame_w), frame_h: wholeField(form.frame_h), source: form.source || null, notes: form.notes,
      ...cell.files,
    }), t("{owner} · {type} saved", { owner: owner.name, type: type.name }))).then((saved) => { if (saved) onClose(); });
  const reset = () =>
    act(Promise.all(picked.flatMap((d) => { const row = rows[d]; return row ? [api.catalog.animations.remove(row.id)] : []; })),
      t("set back to missing")).then((done) => { if (done) onClose(); });
  const { toMake, from } = makeOf(directions, rows, isAsset);
  const hint = [isAsset ? t("asset") : owner.role, type.loops ? t("loops") : t("plays once"),
    type.frames && type.fps ? t("suggested {n} frames at {fps} fps", { n: type.frames, fps: type.fps })
      : type.frames ? t("suggested {n} frames", { n: type.frames }) : type.fps ? t("{fps} fps", { fps: type.fps }) : ""].filter(Boolean).join(" · ");
  return (
    <Drawer still={still} label={`${owner.name} ${type.name}`} title={`${owner.name} · ${type.name}`} hint={hint}
      lead={<Avatar name={owner.name} />} onClose={onClose}
      foot={<>
        <button type="button" class="btn tonal" disabled={!picked.some((d) => rows[d])} onClick={() => cell.setResetting(true)}>{t("reset to missing…")}</button>
        <button type="button" class="btn filled" disabled={picked.length === 0} onClick={() => save()}>{picked.length > 1 ? t("save {n} directions", { n: picked.length }) : t("save")}</button></>}>
      {toMake.length > 0 && onUseProject && <MakeOffer toMake={toMake} from={from}
        onMake={() => openDirections({ ...drawer, name: `${owner.name} ${type.name}` })} />}
      {directions.length > 1 && <DirectionsPick name={owner.name} layout={layout} directions={directions} rows={rows} cell={cell} />}
      <FormFields form={form} set={set} />
      <LinkField label={t("source")} value={form.source} onChange={(source) => set({ source })} />
      <FileLinks rows={picked.map((d) => rows[d])} files={cell.files} onChange={cell.setFiles} />
      {character && <CellSounds character={character} type={type} frames={whole(form.frames)} sounds={sounds} act={act} onSoundTab={onSoundTab} />}
      {stages && <StagesNote stages={stages} savedRows={savedRows} canApprove={picked.length > 0} isApproved={form.status === "approved"}
        onApprove={() => { set({ status: "approved" }); save("approved"); }} onOpenSet={onOpenSet} />}
      <NotesField value={form.notes} onChange={(notes) => set({ notes })} />
      {cell.history.length > 0 && <div class="hint">{t("history · {line}", { line: historyLine(cell.history) })}</div>}
      {cell.isResetting && <ConfirmDialog title={t("reset {owner} · {type} to missing?", { owner: owner.name, type: type.name })}
        body={tn(picked.filter((d) => rows[d]).length, "The saved animation for {n} direction is removed: its status, notes and linked files. It cannot be undone.",
          "The saved animation for {n} directions is removed: its status, notes and linked files. It cannot be undone.")}
        action={t("reset")} danger onConfirm={reset} onClose={() => cell.setResetting(false)} />}
    </Drawer>
  );
}

// The last four status changes, newest first.
const historyLine = (history: Answer<"getCatalogHistory">["history"]): string =>
  history.slice(0, 4).map((h) => `${h.at.slice(5, 10)} ` + t("{from} to {to}", { from: statusMeta(h.from_status).label, to: statusMeta(h.to_status).label })).join(" · ");

type DirectionsPickProps = { name: string; layout: Array<Array<string | null>>; directions: string[]; rows: SlotRows; cell: ReturnType<typeof useCellDrawer> };

// The directions this change is for: the compass, and all, not approved or none.
function DirectionsPick({ name, layout, directions, rows, cell }: DirectionsPickProps): JSX.Element {
  const notApproved = directions.filter((d) => !rows[d] || rows[d]?.status !== "approved");
  return (
    <Field label={t("directions")} hint={t("pick the ones this change is for")}>
      <div class="cat-compass-row">
        <Compass name={name} layout={layout} rows={rows} picked={cell.picked} onToggle={cell.toggle} />
        <QuickPicks directions={directions} notApproved={notApproved} picked={cell.picked} onPick={cell.setPicked} />
      </div>
    </Field>
  );
}
