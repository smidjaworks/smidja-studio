// The backgrounds each area needs: areas down the side, layers across the top, each cell the status of
// that layer in that area, in the same grid as the coverage matrix. A layer preset applied to an area
// makes one background to draw per layer; layers can also be added one by one. Variants (night, rain)
// are rows of their own, and a cell shows the lowest of them.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { IconPlus } from "../../ui/icons.js";
import { Avatar, Ring, STATUSES, StatusTag, statusMeta } from "../../shared/catalog_status.js";
import * as api from "../../lib/api.js";
import { sizeText } from "../../lib/format.js";
import { ConfirmButton, Field, FormActions, counted, usedBy } from "./fields.js";
import { EmptyState } from "../../ui/empty.js";
import { PageHead } from "../../ui/page_head.js";
import type { Act, CatalogContext, CatalogData, CatalogDrawer } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

type Area = Schema<"Area">;
type Background = Schema<"Background">;
type AreaDraft = { name: string; kind: Area["kind"]; notes: string };

const AREA_KINDS = ["level", "biome", "screen"];
const rank = (status: string): number => STATUSES.findIndex((s) => s.id === status);
const lowest = (list: ReadonlyArray<Background>): string =>
  list.reduce((low, b) => (rank(b.status) < rank(low) ? b.status : low), "approved");

type AreaFormProps = {
  item: Partial<Area>;
  backgrounds: Background[];
  presets: Choice[];
  act: Act;
  onDone: (saved?: { id?: string } | null) => void;
  onApply: (area: Partial<Area>, presetId: string) => void;
};

function AreaForm({ item, backgrounds, presets, act, onDone, onApply }: AreaFormProps): JSX.Element {
  const [draft, setDraft] = useState<AreaDraft>({ name: item.name || "", kind: item.kind || "level", notes: item.notes || "" });
  // A new area stays open for editing, so its layer preset is one step away.
  const save = () =>
    act(api.catalog.areas.save({ ...(item.id ? { id: item.id } : {}), ...draft }), t("saved {name}", { name: draft.name })).then((saved) => saved && onDone(item.id ? null : saved));
  const remove = () => act(api.catalog.areas.remove(item.id as string), t("removed {name} and its backgrounds", { name: item.name })).then((removed) => removed && onDone()); // only a saved area offers remove
  return (
    <div class="cat-inline panel">
      <div class="cat-grid3">
        <TextField label={t("area")} value={draft.name} placeholder={t("Whispering Woods")} onInput={(e) => setDraft({ ...draft, name: e.currentTarget.value })} />
        <Field label={t("kind")}>
          <SelectBox label={t("kind")} value={draft.kind} options={AREA_KINDS} onChange={(e) => setDraft({ ...draft, kind: e.currentTarget.value as Area["kind"] })} /></Field>
        <TextField label={t("notes")} value={draft.notes} onInput={(e) => setDraft({ ...draft, notes: e.currentTarget.value })} />
      </div>
      {item.id && presets.length > 0 && <Field label={t("make its backgrounds from a layer preset")} hint={t("one to draw per layer; layers it already has are left alone")}>
        <SelectBox label={t("apply a preset to {name}", { name: item.name })} placeholder={t("choose a preset…")} value="" options={presets}
          onChange={(e) => onApply(item, e.currentTarget.value)} /></Field>}
      <FormActions canSave={!!draft.name.trim()} saveLabel={item.id ? t("save") : t("add area")} onSave={save} onCancel={() => onDone()}>
        {item.id && <ConfirmButton what={t("this area")} kind={t("area")} also={t("Its backgrounds go with it")} onConfirm={remove}
          used={usedBy([counted(backgrounds.filter((b) => b.area_id === item.id).length, (n) => tn(n, "{n} background", "{n} backgrounds"))])} />}
      </FormActions>
    </div>
  );
}

// The layer names across the top, front to back.
function layerNames(backgrounds: ReadonlyArray<Background>): string[] {
  const names: string[] = [];
  for (const b of [...backgrounds].sort((x, y) => x.depth - y.depth)) if (!names.includes(b.name)) names.push(b.name);
  return names;
}

type BackgroundsTabProps = Pick<CatalogContext, "data" | "act" | "open">;

export function BackgroundsTab({ data, act, open }: BackgroundsTabProps): JSX.Element {
  const [editing, setEditing] = useState<string | null>(null);
  const presets = data.layer_presets.map((p) => ({ value: p.id, label: p.name, detail: tn(p.layers.length, "{n} layer", "{n} layers") }));
  const apply = (area: Partial<Area>, presetId: string) =>
    act(api.catalog.layerPresets.apply({ area_id: area.id as string, preset_id: presetId }), t("layers added to {name}", { name: area.name })); // presets are offered on a saved area
  const formFor = (item: Partial<Area>, onDone: AreaFormProps["onDone"]) =>
    <AreaForm key={item.id} item={item} backgrounds={data.backgrounds} presets={presets} act={act} onApply={apply} onDone={onDone} />;
  return (
    <div class="cat-page">
      <PageHead title={t("backgrounds")} hint={t("what each level or area needs, layer by layer")}>
        <button type="button" class="btn tonal" onClick={() => setEditing("new")}><IconPlus size="md" /> {t("area")}</button>
        <button type="button" class="btn filled" disabled={data.areas.length === 0} onClick={() => open({ kind: "background", id: null })}><IconPlus size="md" /> {t("background")}</button></PageHead>
      {editing === "new" && formFor({}, (saved) => setEditing(saved && saved.id ? saved.id : null))}
      {data.areas.length === 0 && editing !== "new"
        ? <EmptyState icon={IconPlus} title={t("no areas yet")}
            action={<button type="button" class="btn filled" onClick={() => setEditing("new")}>{t("add an area")}</button>}>{t("An area is a level, a biome or a screen. Add one, then apply a layer preset to make the backgrounds it needs.")}</EmptyState>
        : (
          <>
            <AreaMatrix data={data} open={open} onEdit={setEditing} />
            {editing && editing !== "new" && formFor(data.areas.find((a) => a.id === editing) as Area, () => setEditing(null))}
            {data.backgrounds.length > 0 && <AllBackgrounds data={data} open={open} />}
          </>
        )}
    </div>
  );
}

type AreaMatrixProps = { data: CatalogData; open: (drawer: CatalogDrawer) => void; onEdit: (areaId: string) => void };

function AreaMatrix({ data, open, onEdit }: AreaMatrixProps): JSX.Element {
  const names = layerNames(data.backgrounds);
  const grid = `grid-template-columns: 220px repeat(${Math.max(names.length, 1)}, minmax(0, 1fr)) 150px; min-width: ${220 + names.length * 112 + 190}px`;
  return (
    <div class="cat-mx-wrap"><div class="cat-mx" role="table" aria-label={t("backgrounds")}>
      <div class="cat-r head" role="row" style={grid}>
        <span role="columnheader">{t("area")}</span>
        {names.map((name) => <span key={name} role="columnheader">{name}</span>)}
        {names.length === 0 && <span role="columnheader" class="hint">{t("no layers yet")}</span>}
        <span role="columnheader">{t("done")}</span>
      </div>
      {data.areas.map((area) => <AreaRow key={area.id} area={area} mine={data.backgrounds.filter((b) => b.area_id === area.id)}
        names={names} grid={grid} open={open} onEdit={onEdit} />)}
    </div></div>
  );
}

type AreaRowProps = { area: Area; mine: Background[]; names: string[]; grid: string; open: (drawer: CatalogDrawer) => void; onEdit: (areaId: string) => void };

function AreaRow({ area, mine, names, grid, open, onEdit }: AreaRowProps): JSX.Element {
  const approved = mine.filter((b) => b.status === "approved").length;
  const percent = mine.length ? Math.round(100 * approved / mine.length) : 0;
  return (
    <div class="cat-r" role="row" style={grid}>
      <div class="cat-who" role="rowheader">
        <Avatar name={area.name} />
        <div><b>{area.name}</b>
          <small>{area.kind} · <button type="button" class="cat-link-btn" aria-label={t("edit {name}", { name: area.name })} onClick={() => onEdit(area.id)}>{t("edit")}</button></small></div>
      </div>
      {names.map((name) => <AreaCell key={name} area={area} name={name} cell={mine.filter((b) => b.name === name)} open={open} />)}
      {names.length === 0 && <div></div>}
      <div class="cat-pct" role="cell"><Ring percent={percent} /><span class="mono">{approved} / {mine.length}</span></div>
    </div>
  );
}

type AreaCellProps = { area: Area; name: string; cell: Background[]; open: (drawer: CatalogDrawer) => void };

// One layer of one area: + add when it has none, else the lowest status of its variants.
function AreaCell({ area, name, cell, open }: AreaCellProps): JSX.Element {
  if (cell.length === 0) {
    return (
      <div role="cell"><button type="button" class="cat-cell add" title={t("add {name} to {area}", { name, area: area.name })}
        aria-label={t("add {name} to {area}", { name, area: area.name })} onClick={() => open({ kind: "background", id: null, areaId: area.id, name })}>{t("+ add")}</button></div>
    );
  }
  const first = cell.find((b) => b.status !== "approved") || cell[0];
  const low = lowest(cell);
  return (
    <div role="cell"><button type="button" class={"cat-cell " + statusMeta(low).cls + (low === "missing" && cell.some((b) => b.priority === "must") ? " must" : "")}
      aria-label={`${area.name} ${name}: ${statusMeta(low).label}`} onClick={() => open({ kind: "background", id: first.id })}>
      <StatusTag status={low} />
      <span class="hint">{cell.length > 1 ? tn(cell.length, "{n} variant", "{n} variants") : sizeText(first.w, first.h) || first.type}</span></button></div>
  );
}

type AllBackgroundsProps = { data: CatalogData; open: (drawer: CatalogDrawer) => void };

function AllBackgrounds({ data, open }: AllBackgroundsProps): JSX.Element {
  const sorted = [...data.backgrounds].sort((a, b) => a.area_id.localeCompare(b.area_id) || a.depth - b.depth);
  return (
    <>
      <h3 class="cat-sub">{t("all backgrounds")}</h3>
      <div class="cat-list-box">
        <div class="cat-bg head"><span>{t("area")}</span><span>{t("background")}</span><span>{t("type")}</span><span>{t("depth")}</span><span>{t("size")}</span><span>{t("status")}</span><span>{t("priority")}</span></div>
        {sorted.map((b) => (
          <button type="button" key={b.id} class="cat-bg" onClick={() => open({ kind: "background", id: b.id })}>
            <span class="hint">{data.areas.find((a) => a.id === b.area_id)?.name}</span>
            <span><b>{b.name}</b>{b.variant ? <> <span class="hint">{b.variant}</span></> : ""}</span>
            <span class="hint">{b.type}{b.tileable ? " · tiles" : ""}</span><span class="mono hint">{b.depth}</span>
            <span class="mono hint">{sizeText(b.w, b.h) || "-"}</span>
            <StatusTag status={b.status} /><span><span class={"pri " + b.priority}>{b.priority}</span></span>
          </button>
        ))}
      </div>
    </>
  );
}
