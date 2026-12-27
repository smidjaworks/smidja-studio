// The backgrounds tab in the catalog's frame (TODO canvas 2026-12-19, ok-k4, ok-a1): the areas in the
// list, the chosen area's head, its layers in the one table (DataTable) and its form as FormRows. A new
// area is a row of its own at the top of the list and its form in the detail, *add* while it is new;
// once added, its head says *not saved*, *revert* and *save* when the form holds a change (kept while
// another area or place is looked at, as a character's is), and *remove…* is in its ⋯. The
// matrix of every area against every layer is coverage's, behind its *backgrounds* switch.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { SelectBox } from "../../ui/select.js";
import { Segmented } from "../../ui/toggles.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { FormRow, FormRows } from "../../ui/form_rows.js";
import { DataTable, oneGroup } from "../../ui/data_table.js";
import { EmptyState } from "../../ui/empty.js";
import { IconLayers, IconPlus } from "../../ui/icons.js";
import { Avatar, StatusTag, areaKindLabel, areaKindOptions } from "../../shared/catalog_status.js";
import * as api from "../../lib/api.js";
import { createDrafts, onOwnerGone, tellOwnerGone, useDraft } from "../../lib/unsaved.js";
import { sizeText } from "../../lib/format.js";
import { t, tn, tw } from "../../lib/i18n.js";
import { CatalogRemoveDialog } from "../../shared/catalog_removal.js";
import { RemoveInMore, Unsaved, UnsavedDot } from "./fields.js";
import { NewItem } from "./character_list.js";
import type { Act, CatalogData, CatalogDrawer } from "./state.js";

type Area = Schema<"Area">;
type Background = Schema<"Background">;
type AreaDraft = { name: string; kind: Area["kind"]; notes: string; preset: string };

// What was typed into an area's form and not saved, by area; "new" for one not added yet.
const areaDrafts = createDrafts<AreaDraft>();
onOwnerGone((owner) => { if (owner.kind === "area") areaDrafts.forget(owner.id); });

export const mineOf = (data: CatalogData, areaId: string): Background[] =>
  data.backgrounds.filter((b) => b.area_id === areaId).sort((a, b) => a.depth - b.depth);
export const approvedOf = (mine: ReadonlyArray<Background>): number => mine.filter((b) => b.status === "approved").length;

type AreaListProps = { data: CatalogData; shown: Area[]; chosen: string; onChoose: (id: string) => void };

// The areas, each with its kind and how many of its backgrounds are approved.
export function AreaList({ data, shown, chosen, onChoose }: AreaListProps): JSX.Element {
  areaDrafts.useChanges();
  return (
    <div class="cat-list">
      {chosen === "new" && <div class="panel"><NewItem name={t("new area")} /></div>}
      {shown.length > 0 && <div class="panel">{shown.map((area) => {
        const mine = mineOf(data, area.id);
        return (
          <button type="button" key={area.id} class={"cat-item" + (area.id === chosen ? " on" : "")} aria-pressed={area.id === chosen} onClick={() => onChoose(area.id)}>
            <Avatar name={area.name} />
            <span class="grow"><b>{area.name}{areaDrafts.has(area.id) && <UnsavedDot />}</b><span class="hint">{areaKindLabel(area.kind)}</span></span>
            <span class="hint mono">{approvedOf(mine)}/{mine.length}</span>
          </button>
        );
      })}</div>}
    </div>
  );
}

type AreaDetailProps = { data: CatalogData; area: Area | null; act: Act; open: (drawer: CatalogDrawer) => void; onDone: (id: string | null) => void; onCancel: (() => void) | null };

// One area: its head, its layers and its form; a new one (`area` null): its head and its form.
export function AreaDetail({ data, area, act, open, onDone, onCancel }: AreaDetailProps): JSX.Element {
  const mine = area ? mineOf(data, area.id) : [];
  const form = useAreaForm(area, act, onDone);
  return (
    <div class="cat-detail cat-form" aria-busy={form.isSaving ? "true" : undefined}>
      <div class="cat-head"><div class="cat-row head">
        {area ? <Avatar name={area.name} size="l" /> : <span class="av l" aria-hidden="true">+</span>}
        <div class="grow"><h2>{area ? area.name : t("new area")}</h2>
          <div class="hint">{area ? `${areaKindLabel(area.kind)} · ${t("{n} of {count} approved", { n: approvedOf(mine), count: mine.length })}` : t("not added yet")}</div></div>
        {area && <button type="button" class="btn tonal small" onClick={() => open({ kind: "background", id: null, areaId: area.id })}><IconPlus size="sm" /> {t("background")}</button>}
        {area && <RemoveInMore name={area.name}
          dialog={(onClose) => <CatalogRemoveDialog kind="area" id={area.id} name={area.name} onConfirm={form.remove} onClose={onClose} />} />}
        {area && form.isChanged && <Unsaved onRevert={form.revert} />}
        {!area && onCancel && <button type="button" class="btn text" onClick={onCancel}>{t("cancel")}</button>}
        {(!area || form.isChanged) && <button type="button" class="btn filled" disabled={!form.draft.name.trim() || form.isSaving} onClick={form.save}>{area ? t("save") : t("add")}</button>}
      </div></div>
      {area && <AreaLayers mine={mine} open={open} />}
      <AreaRows data={data} draft={form.draft} set={form.set} isNew={!area} />
    </div>
  );
}

// The draft, its save (a new area's preset applied once it is added), its revert and its removal
// (told, so what was typed into the area and the backgrounds that went with it is forgotten).
function useAreaForm(area: Area | null, act: Act, onDone: (id: string | null) => void) {
  const first: AreaDraft = { name: area?.name ?? "", kind: area?.kind ?? "level", notes: area?.notes ?? "", preset: "" };
  const { draft, set, isUnsaved, forget } = useDraft(areaDrafts, area?.id ?? "new", first);
  const [isSaving, setSaving] = useState(false);
  const save = async () => {
    setSaving(true);
    const body = { ...(area ? { id: area.id } : {}), name: draft.name, kind: draft.kind, notes: draft.notes };
    const saved = await act(api.catalog.areas.save(body), area ? t("saved {name}", { name: draft.name }) : t("added {name}", { name: draft.name }));
    if (saved && draft.preset) await act(api.catalog.layerPresets.apply({ area_id: saved.id, preset_id: draft.preset }), t("layers added to {name}", { name: draft.name }));
    setSaving(false);
    if (saved) { forget(); onDone(saved.id); }
  };
  const remove = () => area && act(api.catalog.areas.remove(area.id), t("removed {name}, its backgrounds and its level", { name: area.name }))
    .then((ok) => { if (ok) { tellOwnerGone({ kind: "area", id: area.id }); onDone(null); } });
  return { draft, set, save, remove, revert: forget, isSaving, isChanged: isUnsaved };
}

type AreaRowsProps = { data: CatalogData; draft: AreaDraft; set: (change: Partial<AreaDraft>) => void; isNew: boolean };

// The area's form: its name, kind, a layer preset and its notes.
function AreaRows({ data, draft, set, isNew }: AreaRowsProps): JSX.Element {
  const presets = data.layer_presets.map((p) => ({ value: p.id, label: `${p.name} · ${tn(p.layers.length, "{n} layer", "{n} layers")}` }));
  return (
    <div class="cat-detail-cols one"><FormRows label={t("area")}>
      <FormRow label={t("name")}><TextField bare label={t("name")} placeholder={t("Whispering Woods")} value={draft.name} onInput={(e) => set({ name: e.currentTarget.value })} /></FormRow>
      <FormRow label={t("kind")}><Segmented label={t("kind")} value={draft.kind} onChange={(kind) => set({ kind })} options={areaKindOptions()} /></FormRow>
      {presets.length > 0 && <FormRow label={t("layers")} hint={isNew ? t("a preset makes one background for each of its layers") : t("one to draw per layer; layers it already has are left alone")}>
        <SelectBox label={t("layer preset")} placeholder={t("choose a preset…")} value={draft.preset} options={presets} onChange={(e) => set({ preset: e.currentTarget.value })} /></FormRow>}
      <FormRow label={t("notes")} wide><TextArea bare className="notes-box" rows={2} label={t("notes")} value={draft.notes} onInput={(e) => set({ notes: e.currentTarget.value })} /></FormRow>
    </FormRows></div>
  );
}

const LAYER_COLUMNS = [
  { id: "name", label: t("background"), cell: (b: Background) => <><b>{b.name}</b>{b.variant && <span class="hint"> {b.variant}</span>}</> },
  { id: "type", label: t("type"), width: "110px", cell: (b: Background) => <span class="hint">{tw(b.type)}{b.tileable ? " · " + t("tiles") : ""}</span> },
  { id: "depth", label: t("depth"), width: "70px", cell: (b: Background) => <span class="mono hint">{b.depth}</span> },
  { id: "size", label: t("size"), width: "90px", cell: (b: Background) => <span class="mono hint">{sizeText(b.w, b.h) || "–"}</span> },
  { id: "status", label: t("status"), width: "130px", cell: (b: Background) => <StatusTag status={b.status} /> },
  { id: "priority", label: t("priority"), width: "90px", cell: (b: Background) => <span class={"pri " + b.priority}>{tw(b.priority)}</span> },
];

// The area's layers, front to back, in the one table; a click opens one's drawer.
function AreaLayers({ mine, open }: { mine: Background[]; open: (drawer: CatalogDrawer) => void }): JSX.Element {
  return <DataTable label={t("layers")} columns={LAYER_COLUMNS} groups={oneGroup(mine)} keyOf={(b) => b.id} atOf={(b) => mine.indexOf(b)}
    onRowClick={(_event, b) => open({ kind: "background", id: b.id })}
    empty={<EmptyState inline icon={IconLayers} title={t("no layers yet")}>{t("Pick a layer preset below, or add a background.")}</EmptyState>} />;
}
