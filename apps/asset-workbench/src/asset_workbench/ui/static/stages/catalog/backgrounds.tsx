// The backgrounds each area needs. The tab is the catalog's frame (background_areas.tsx: the areas in
// the list, the chosen one's layers and form); the matrix here, areas down the side, layers across the
// top, each cell the status of that layer in that area, is coverage's *backgrounds* switch. A layer preset applied to an area
// makes one background to draw per layer; layers can also be added one by one. Variants (night, rain)
// are rows of their own, and a cell shows the lowest of them.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { AreaDetail, AreaList, approvedOf, mineOf } from "./background_areas.js";
import { CatAdd, CatFrame, CatSearch, matches, matrixGrid } from "./frame.js";
import { Avatar, Ring, STATUSES, StatusTag, areaKindLabel, statusMeta } from "../../shared/catalog_status.js";
import { sizeText } from "../../lib/format.js";
import type { CatalogContext, CatalogData, CatalogDrawer } from "./state.js";
import { t, tn, tw } from "../../lib/i18n.js";

type Area = Schema<"Area">;
type Background = Schema<"Background">;

const rank = (status: string): number => STATUSES.findIndex((s) => s.id === status);
const lowest = (list: ReadonlyArray<Background>): string =>
  list.reduce((low, b) => (rank(b.status) < rank(low) ? b.status : low), "approved");

// The layer names across the top, front to back.
function layerNames(backgrounds: ReadonlyArray<Background>): string[] {
  const names: string[] = [];
  for (const b of [...backgrounds].sort((x, y) => x.depth - y.depth)) if (!names.includes(b.name)) names.push(b.name);
  return names;
}

// The list's row of an area not added yet.
export const NEW_AREA = "new";

// The area the tab opens on (its name in coverage's matrix, *make…* of a thing the story owes), once.
let wanted: string | null = null;
export const showArea = (areaId: string): void => { wanted = areaId; };

type BackgroundsTabProps = Pick<CatalogContext, "data" | "act" | "open">;

const AREA_STATUSES: [string, string][] = [["all", t("all")], ["missing", t("missing")], ["in_progress", t("in progress")], ["approved", t("approved")]];

// Where an area stands: missing while any of its backgrounds is, approved when all are, else in progress.
function areaStatus(data: CatalogData, areaId: string): string {
  const mine = mineOf(data, areaId);
  if (mine.some((b) => b.status === "missing")) return "missing";
  return mine.length && approvedOf(mine) === mine.length ? "approved" : "in_progress";
}

export function BackgroundsTab({ data, act, open }: BackgroundsTabProps): JSX.Element {
  const [chosen, setChosen] = useState<string>(() => { const first = wanted ?? data.areas[0]?.id ?? NEW_AREA; wanted = null; return first; });
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("all");
  const shown = data.areas.filter((a) => matches(a.name, query) && (status === "all" || areaStatus(data, a.id) === status));
  const area = data.areas.find((a) => a.id === chosen) ?? null;
  const tools = <><CatSearch label={t("find an area")} value={query} onQuery={setQuery} />
    <Segmented label={t("status")} value={status} onChange={setStatus} options={AREA_STATUSES} />
    <CatAdd noun={t("area")} onAdd={() => setChosen(NEW_AREA)} /></>;
  return (
    <CatFrame tools={tools}><div class="cat-split">
      <AreaList data={data} shown={shown} chosen={area ? chosen : NEW_AREA} onChoose={setChosen} />
      <AreaDetail key={area ? [area.id, area.name, area.kind, area.notes].join("|") : "new"} data={data} area={area} act={act} open={open}
        onDone={(id) => setChosen(id ?? data.areas.find((a) => a.id !== chosen)?.id ?? NEW_AREA)}
        onCancel={data.areas.length ? () => setChosen(data.areas[0].id) : null} />
    </div></CatFrame>
  );
}

type AreaMatrixProps = { data: CatalogData; open: (drawer: CatalogDrawer) => void; onEdit: (areaId: string) => void };

export function AreaMatrix({ data, open, onEdit }: AreaMatrixProps): JSX.Element {
  const names = layerNames(data.backgrounds);
  const grid = matrixGrid(220, names.length);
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
        <div><b><button type="button" class="cat-link-btn" title={t("open {name}", { name: area.name })} onClick={() => onEdit(area.id)}>{area.name}</button></b>
          <small>{areaKindLabel(area.kind)}</small></div>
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
      <span class="hint">{cell.length > 1 ? tn(cell.length, "{n} variant", "{n} variants") : sizeText(first.w, first.h) || tw(first.type)}</span></button></div>
  );
}
