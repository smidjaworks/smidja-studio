// The editor for one cell of the matrix: one animation of one character (or of an asset), every
// direction it has. The directions are a compass around the character: pick the ones this change is
// for, and what is typed applies to those, so a whole cell is set at once and one direction by itself.
// Nothing is written until save; closed before it, the drawer keeps what was typed, for the
// directions it was typed for, and opens on it again.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { toggledIn } from "../../lib/collections.js";
import { Avatar, stagesOf, statusMeta } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import { useAction } from "../../ui/action.js";
import * as api from "../../lib/api.js";
import { createDrafts, useDraft } from "../../lib/unsaved.js";
import { joined } from "../../lib/format.js";
import { Drawer } from "../../ui/drawer.js";
import { useAnswer } from "../../lib/hooks.js";
import { Field, NotesField, Unsaved } from "./fields.js";
import { cellKeyOf, text, whole, wholeField } from "./state.js";
import { CellSounds, cellSoundDrafts, useCellSounds } from "./cell_sounds.js";
import type { AnimType, CatalogAnimation, CatalogContext, CatalogData, CatalogDrawer, SlotRows } from "./state.js";
import { ConfirmDialog } from "../../shared/confirm.js";
import { openDirections } from "./directions.js";
import type { DirectionsOpen } from "./directions.js";
import type { DirectionsOwner } from "./directions.js";
import { Compass, FileLinks, FormFields, MakeOffer, QuickPicks, StagesNote, differText } from "./cell_drawer_parts.js";
import type { CellForm, FileChanges } from "./cell_drawer_parts.js";
import { t, tn, tw } from "../../lib/i18n.js";

type Status = Schema<"Status">;
type Priority = Schema<"Priority">;
type CellDrawerProps = Pick<CatalogContext, "data" | "act" | "onOpenSet" | "onUseProject" | "onSoundTab"> & {
  drawer: Extract<CatalogDrawer, { kind: "cell" | "assetAnim" }>;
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

// Which owner field a cell's animations are found by.
const OWNED_BY = { cell: "character_id", assetAnim: "asset_id" } as const;

// The cell's owner, type, compass and saved slots.
export function cellOf(data: CatalogData, drawer: CellDrawerProps["drawer"]) {
  const isAsset = drawer.kind === "assetAnim";
  const owner: CellOwner | undefined = isAsset ? data.assets.find((a) => a.id === drawer.ownerId)
    : data.characters.find((c) => c.id === drawer.ownerId);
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

// One direction's form as saved; one with nothing saved yet starts on the type's suggestion.
const formOf = (row: CatalogAnimation | undefined, type: AnimType | undefined): CellForm => ({
  status: row?.status || "planned", priority: row?.priority || "must", frames: text(row ? row.frames : type?.frames),
  fps: text(row ? row.fps : type?.fps), frame_w: text(row?.frame_w), frame_h: text(row?.frame_h),
  source: row?.source || null, notes: row?.notes || "",
});

const FORM_KEYS = Object.keys(formOf(undefined, undefined)) as Array<keyof CellForm>;
const linkKey = (link: CellForm["source"]): string => (link ? [link.kind, link.ref, link.project].join("|") : "");
// What a field says, to tell whether two forms say the same.
const said = (form: CellForm, key: keyof CellForm): string => (key === "source" ? linkKey(form.source) : form[key]);

// The picked directions' form: what was typed, else the value they share; a field they differ in is
// empty and named in `mixed`.
function sharedForm(forms: CellForm[], typed: Partial<CellForm>): { form: CellForm; mixed: ReadonlySet<keyof CellForm> } {
  const mixed = new Set(FORM_KEYS.filter((key) => !(key in typed) && forms.some((form) => said(form, key) !== said(forms[0], key))));
  const blank = Object.fromEntries([...mixed].map((key) => [key, key === "source" ? null : ""]));
  return { form: { ...forms[0], ...blank, ...typed }, mixed };
}

// What is still a change of the fields typed: one typed back to what every picked direction has is not.
function changesOf(typed: Partial<CellForm>, forms: CellForm[]): Partial<CellForm> {
  const { form, mixed } = sharedForm(forms, {});
  const now = { ...form, ...typed };
  const changed = (Object.keys(typed) as Array<keyof CellForm>).filter((key) => mixed.has(key) || said(now, key) !== said(form, key));
  const values: Partial<CellForm> = Object.fromEntries(changed.map((key) => [key, now[key]]));
  return values;
}

type SavedFields = Omit<BodyOf<"saveCatalogAnimation">, "directions" | "anim_type_id">;

// What of the form is sent; its choices are the schema's.
function fieldsOf({ status, priority, frames, fps, frame_w, frame_h, ...rest }: Partial<CellForm>): SavedFields {
  const numbers = Object.entries({ frames, fps, frame_w, frame_h }).filter(([, value]) => value !== undefined);
  return {
    ...rest, ...(status ? { status: status as Status } : {}), ...(priority ? { priority: priority as Priority } : {}),
    ...Object.fromEntries(numbers.map(([key, value]) => [key, wholeField(value)])),
  };
}

// What was typed into a cell and not saved: the fields and files changed, and the directions they are
// for (null: nothing was typed for any).
type CellDraft = { picked: string[] | null; typed: Partial<CellForm>; files: FileChanges };
const cellDrafts = createDrafts<CellDraft>();
const holdsAny = (changes: object): boolean => Object.keys(changes).length > 0;

// An owner removed takes its cells with it, and what was typed into them; so does an animation type,
// of every owner.
export function forgetCells(owner: { ownerId: string } | { typeId: string }): void {
  const isGone = (key: string): boolean => ("ownerId" in owner ? key.startsWith(cellKeyOf(owner.ownerId, "")) : key.endsWith(cellKeyOf("", owner.typeId)));
  cellDrafts.forgetWhere(isGone);
  cellSoundDrafts.forgetWhere(isGone);
}

// The cell's draft. The directions picked are held only with something typed for them: with
// nothing typed, a drawer opens on all of them.
function useCellDraft(cellKey: string, directions: string[]) {
  const { draft, set, forget } = useDraft<CellDraft>(cellDrafts, cellKey, { picked: null, typed: {}, files: {} });
  const { typed, files } = draft;
  const [picked, showPicked] = useState(() => (draft.picked ?? directions).filter((d) => directions.includes(d)));
  const keep = (change: Partial<CellDraft>): void => {
    const next = { picked, typed, files, ...change };
    if (holdsAny(next.typed) || holdsAny(next.files)) set(next); else forget();
  };
  const setPicked = (next: string[]): void => { showPicked(next); keep({ picked: next }); };
  return { picked, typed, files, keep, setPicked, forget, isUnsaved: holdsAny(typed) || holdsAny(files) };
}

// The directions picked, the form as they share it, what was typed over it, the files changed, and
// the dialogs open over the drawer.
function useCellDrawer(cellKey: string, directions: string[], rows: SlotRows, type: AnimType | undefined) {
  const { picked, typed, files, keep, setPicked, forget, isUnsaved } = useCellDraft(cellKey, directions);
  const forms = (picked.length ? picked : directions).map((d) => formOf(rows[d], type));
  const { form, mixed } = sharedForm(forms, typed);
  const [isResetting, setResetting] = useState(false);
  const set = (change: Partial<CellForm>) => keep({ typed: changesOf({ ...typed, ...change }, forms) });
  const setFiles = (change: (now: FileChanges) => FileChanges) => keep({ files: change(files) });
  const lead = rows[picked[0]];
  const [history] = useAnswer(() => (lead ? api.catalog.history("animation", lead.id).then((answer) => answer.history) : null),
    [lead && lead.id, lead && lead.status], { initial: [], empty: [] });
  const toggle = (name: string) => setPicked(toggledIn(picked, name));
  return { picked, setPicked, toggle, form, mixed, typed, set, files, setFiles, forget, isUnsaved, isResetting, setResetting, history: history || [] };
}

// The cell (its owner and type), its saved slots, and what is saved for the directions picked.
type CellSave = {
  slot: SavedFields & { anim_type_id: string }; type: AnimType; rows: SlotRows; picked: string[]; typed: Partial<CellForm>; files: FileChanges;
};

// Save what was typed for the picked directions, and nothing else, so each keeps its own of the
// rest; the ones with nothing saved yet are made, with the type's suggestion under what was typed.
async function saveCell({ slot, type, rows, picked, typed, files }: CellSave): Promise<true> {
  const saved = picked.filter((d) => rows[d]);
  const made = picked.filter((d) => !rows[d]);
  const changed = { ...fieldsOf(typed), ...files };
  if (saved.length && Object.keys(changed).length) await api.catalog.animations.save({ ...slot, directions: saved, ...changed });
  if (made.length) await api.catalog.animations.save({ ...slot, directions: made, ...fieldsOf({ ...formOf(undefined, type), ...typed }), ...files });
  return true;
}

export function CellDrawer({ data, drawer, act, still, onClose, onOpenSet, onUseProject, onSoundTab }: CellDrawerProps): JSX.Element | null {
  const { isAsset, owner, type, layout, directions, rows } = cellOf(data, drawer);
  const cell = useCellDrawer(cellKeyOf(drawer.ownerId, drawer.typeId), directions, rows, type);
  const character = drawer.kind === "cell" ? data.characters.find((c) => c.id === drawer.ownerId) : undefined;
  const sounds = useCellSounds(character, drawer.typeId, act);
  const { picked, form, mixed, set } = cell;
  const saving = useAction();
  if (!owner || !type) return null;
  // The stages of the frame set the picked directions are linked to, as saved (not as being edited).
  const savedRows = picked.map((d) => rows[d]).filter((row): row is CatalogAnimation => !!row);
  const stages = stagesOf(savedRows);
  const slot = { [OWNED_BY[drawer.kind]]: owner.id, anim_type_id: type.id };
  const done = () => { cell.forget(); onClose(); };
  const save = (approved: Partial<CellForm> = {}) => saving.run(() => sounds.save().then((isKept) => isKept === undefined ? undefined
    : act(saveCell({ slot, type, rows, picked, typed: { ...cell.typed, ...approved }, files: cell.files }),
      t("{owner} · {type} saved", { owner: owner.name, type: type.name }))).then((saved) => { if (saved) done(); }));
  const reset = () =>
    act(Promise.all(picked.flatMap((d) => { const row = rows[d]; return row ? [api.catalog.animations.remove(row.id)] : []; })),
      t("set back to missing")).then((ok) => { if (ok) done(); });
  const { toMake, from } = makeOf(directions, rows, isAsset);
  const hint = joined(isAsset ? t("asset") : tw(owner.role), type.loops ? t("loops") : t("plays once"),
    type.frames && type.fps ? t("suggested {n} frames at {fps} fps", { n: type.frames, fps: type.fps })
      : type.frames ? t("suggested {n} frames", { n: type.frames }) : type.fps ? t("{fps} fps", { fps: type.fps }) : "");
  return (
    <Drawer still={still} label={`${owner.name} ${type.name}`} title={`${owner.name} · ${type.name}`} hint={hint}
      lead={<Avatar name={owner.name} />} onClose={onClose}
      actions={(cell.isUnsaved || sounds.isUnsaved) && <Unsaved onRevert={() => { cell.forget(); sounds.forget(); }} />}
      foot={<>
        <button type="button" class="btn tonal" disabled={!picked.some((d) => rows[d])} onClick={() => cell.setResetting(true)}>{t("reset to missing…")}</button>
        <button type="button" class="btn filled" disabled={picked.length === 0 || saving.busy} aria-busy={saving.busy} onClick={() => save()}>{picked.length > 1 ? t("save {n} directions", { n: picked.length }) : t("save")}</button></>}>
      {toMake.length > 0 && onUseProject && <MakeOffer toMake={toMake} from={from}
        onMake={() => openDirections({ ...drawer, name: `${owner.name} ${type.name}` })} />}
      {directions.length > 1 && <DirectionsPick name={owner.name} layout={layout} directions={directions} rows={rows} cell={cell} />}
      <FormFields form={form} mixed={mixed} set={set} />
      <LinkField label={t("source")} value={form.source} hint={mixed.has("source") ? differText() : ""} onChange={(source) => set({ source })} />
      <FileLinks rows={picked.map((d) => rows[d])} files={cell.files} onChange={cell.setFiles} />
      {character && <CellSounds character={character} type={type} frames={whole(form.frames) ?? type.frames} sounds={sounds} act={act} onSoundTab={onSoundTab} />}
      {stages && <StagesNote stages={stages} savedRows={savedRows} canApprove={picked.length > 0} isApproved={form.status === "approved"}
        onApprove={() => { set({ status: "approved" }); save({ status: "approved" }); }} onOpenSet={onOpenSet} />}
      <NotesField value={form.notes} placeholder={mixed.has("notes") ? t("mixed") : ""} onChange={(notes) => set({ notes })} />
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
