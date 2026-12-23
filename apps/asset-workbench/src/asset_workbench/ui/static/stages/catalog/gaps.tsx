// What is still to do, the ones that block you first: every slot, background and asset that is not
// approved, grouped by who it is for, in the one table (`DataTable`): a group's head across it says
// how much is left, carries a ring and folds its lines; the lines keep the same columns in every
// group, with directions in compass order. With none, the one empty state, centred. Slots of one animation
// that share a status fold into one line ("left, right", or "all 8"). The same list is what the hand-off
// for an artist is made from.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useAnswer } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { IconCheck, IconChecklist, IconChevronDown } from "../../ui/icons.js";
import { Avatar, PRIORITIES, Ring, STATUSES, StatusTag, directionText, nextStage, stagesOf } from "../../shared/catalog_status.js";
import type { StageInfo } from "../../shared/catalog_status.js";
import * as api from "../../lib/api.js";
import { Chip } from "../../ui/chip.js";
import { DataTable } from "../../ui/data_table.js";
import type { Column, TableGroup } from "../../ui/data_table.js";
import { ExportCatalog, scopeOptions } from "./gaps_export.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { toggled, toggledIn } from "../../lib/collections.js";
import type { CatalogAnimation, CatalogContext, CatalogData, CatalogDrawer, CoverageMatrix } from "./state.js";
import { rowOf } from "./variation_model.js";
import { t, tw } from "../../lib/i18n.js";

type WorkItem = Schema<"WorkItem">;
type Gaps = Answer<"getGaps">;
// Items of one owner and animation that share a status, as one line.
export type GapLine = WorkItem & { directions: string[]; animationIds: string[]; directionText: string };
type GapGroup = { key: string; owner_id: string; name: string; detail: string; kind: WorkItem["kind"]; lines: GapLine[] };

// Items of one owner and animation that share a status, priority and note become one line. The server
// sends them in compass order, and this keeps it.
export function fold(items: ReadonlyArray<WorkItem>, directionsOf: Map<string, number>): GapLine[] {
  const lines = new Map<string, GapLine>();
  for (const item of items) {
    const key = [item.kind, item.owner_id, item.what, item.status, item.priority, item.notes].join("|");
    const line = lines.get(key) || { ...item, directions: [], animationIds: [], directionText: "" };
    if (item.direction) line.directions.push(item.direction);
    if (item.animation_id) line.animationIds.push(item.animation_id);
    lines.set(key, line);
  }
  return [...lines.values()].map((line) => {
    const every = directionsOf.get(line.owner_id) ?? 0;
    line.directionText = line.directions.length === 0 ? "-"
      : every > 1 && line.directions.length === every ? t("all {n}", { n: every })
      : line.directions.map(directionText).join(", ");
    return line;
  });
}

const isAssetKind = (kind: WorkItem["kind"]): boolean => kind.startsWith("asset");

// Lines of one owner together, in the order the server listed the owners.
function grouped(lines: ReadonlyArray<GapLine>): GapGroup[] {
  const groups = new Map<string, GapGroup>();
  for (const line of lines) {
    const key = line.kind === "background" ? "area:" + line.owner_id : isAssetKind(line.kind) ? "assets" : "character:" + line.owner_id;
    const group = groups.get(key) || { key, owner_id: line.owner_id, name: isAssetKind(line.kind) ? t("assets") : line.owner,
      detail: isAssetKind(line.kind) ? "" : line.detail, kind: line.kind, lines: [] };
    group.lines.push(line);
    groups.set(key, group);
  }
  return [...groups.values()];
}

// How much of an owner is approved, for the ring on its header.
function percentOf(group: GapGroup, data: CatalogData, matrix: CoverageMatrix): number {
  if (group.key.startsWith("character:")) {
    return rowOf(matrix, group.owner_id)?.percent ?? 0;
  }
  const mine: ReadonlyArray<{ status: string }> = group.key === "assets" ? data.assets : data.backgrounds.filter((b) => b.area_id === group.owner_id);
  return mine.length ? Math.round(100 * mine.filter((b) => b.status === "approved").length / mine.length) : 0;
}

// The drawer a line opens: its cell, its background or its asset.
const drawerOf = (line: GapLine): CatalogDrawer =>
  (line.kind === "slot" ? { kind: "cell", ownerId: line.owner_id, typeId: line.anim_type_id ?? "" }
    : line.kind === "asset_animation" ? { kind: "assetAnim", ownerId: line.owner_id, typeId: line.anim_type_id ?? "" }
    : line.kind === "background" ? { kind: "background", id: line.background_id ?? null }
    : { kind: "asset", id: line.asset_id ?? null });

// The list for the scope, priority and statuses picked, read again whenever the catalog is.
function useGaps(data: CatalogData) {
  const showBanner = useBanner();
  const [scope, setScope] = useState("project");
  const [priority, setPriority] = useState("");
  const [status, setStatus] = useState<string[]>([]);
  const [listing] = useAnswer<Gaps>(() => api.catalog.gaps({ scope, priority: priority || undefined, status }),
    [scope, priority, status.join(), data], { onError: (e) => showBanner.error(e) });
  const toggleStatus = (id: string) => setStatus((now) => toggledIn(now, id));
  return { scope, setScope, priority, setPriority, status, toggleStatus, listing };
}

type GapsTabProps = Pick<CatalogContext, "data" | "matrix" | "open">;

export function GapsTab({ data, matrix, open }: GapsTabProps): JSX.Element {
  const gaps = useGaps(data);
  const { listing } = gaps;
  const [isExporting, setExporting] = useState(false);
  const [folded, setFolded] = useState<Set<string>>(() => new Set());
  const groups = listing ? grouped(fold(listing.items, new Map(data.characters.map((c) => [c.id, c.directions])))) : [];
  const rowOf = new Map(data.animations.map((a) => [a.id, a]));
  // What the linked frame set still needs, for a line whose slots are linked to one.
  const nextOf = (line: GapLine) => nextStage(stagesOf((line.animationIds || []).map((id) => rowOf.get(id)).filter((row): row is CatalogAnimation => !!row)));
  const isAllFolded = groups.length > 0 && groups.every((g) => folded.has(g.key));
  const isEmpty = data.characters.length + data.backgrounds.length + data.assets.length === 0;
  const headOf = (group: GapGroup) => <GapHead group={group} percent={percentOf(group, data, matrix)} isOpen={!folded.has(group.key)}
    onToggle={() => setFolded((now) => toggled(now, group.key))} />;
  return (
    <div class="cat-page cat-frame">
      <GapsHead data={data} gaps={gaps} isFoldable={groups.length > 0} isAllFolded={isAllFolded}
        onFoldAll={() => setFolded(isAllFolded ? new Set() : new Set(groups.map((g) => g.key)))} onExport={() => setExporting(true)} />
      {listing === null ? <Loading>{t("reading the gaps…")}</Loading>
        : <DataTable label={t("gaps")} className="cat-gaps" columns={gapColumns(nextOf)} groups={tableGroups(groups, folded, headOf)}
            keyOf={(row) => row.key} atOf={(row) => row.at} onRowClick={(_event, row) => open(drawerOf(row.line))}
            empty={<EmptyState className="cat-empty" icon={isEmpty ? IconChecklist : IconCheck} title={isEmpty ? t("nothing to track yet") : t("nothing is missing")}>{isEmpty
              ? t("Add characters, backgrounds or assets and what they need shows up here.")
              : t("Everything in this scope is approved.")}</EmptyState>} />}
      {isExporting && <ExportCatalog data={data} scope={gaps.scope} onClose={() => setExporting(false)} />}
    </div>
  );
}

type GapsHeadProps = {
  data: CatalogData;
  gaps: ReturnType<typeof useGaps>;
  isFoldable: boolean;
  isAllFolded: boolean;
  onFoldAll: () => void;
  onExport: () => void;
};

// The tab's toolbar (ok-k8): the scope, priority and status filters left, its actions right, none filled.
function GapsHead({ data, gaps, isFoldable, isAllFolded, onFoldAll, onExport }: GapsHeadProps): JSX.Element {
  const { listing } = gaps;
  const counts = (name: string) => (listing ? listing.items.filter((i) => i.status === name).length : 0);
  return (
    <div class="cat-tools">
      <div class="cat-scope"><SelectBox label={t("scope")} value={gaps.scope} options={scopeOptions(data)}
        onChange={(e) => gaps.setScope(e.currentTarget.value)} /></div>
      <Segmented label={t("priority")} value={gaps.priority} onChange={gaps.setPriority}
        options={[["", t("all")], ...PRIORITIES.map((p): Segment => [p.id, p.label])]} />
      {STATUSES.filter((s) => s.id !== "approved").map((s) => <Chip key={s.id} on={gaps.status.includes(s.id)}
        count={counts(s.id)} onClick={() => gaps.toggleStatus(s.id)}>{s.label}</Chip>)}
      <span class="grow"></span>
      <button type="button" class="btn text small" disabled={!isFoldable} onClick={onFoldAll}>{isAllFolded ? t("expand all") : t("collapse all")}</button>
      <button type="button" class="btn tonal small" onClick={onExport}>{t("hand-off…")}</button>
    </div>
  );
}

// A line of the table: the folded line, its key and its place in the order the cursor walks.
type GapRow = { line: GapLine; key: string; at: number };

// The table's groups: each owner under its head, its lines hidden while it is folded.
function tableGroups(groups: ReadonlyArray<GapGroup>, folded: Set<string>, headOf: (group: GapGroup) => ComponentChildren): TableGroup<GapRow>[] {
  let at = 0;
  return groups.map((group) => ({ key: group.key, head: headOf(group),
    rows: folded.has(group.key) ? [] : group.lines.map((line, i) => ({ line, key: group.key + "|" + i, at: at++ })) }));
}

// The table's columns, the same in every group: what (and the next step of its linked set),
// directions, status, priority, notes.
function gapColumns(nextOf: (line: GapLine) => StageInfo | null): Column<GapRow>[] {
  return [
    { id: "what", label: t("what"), cell: ({ line }) => {
      const next = nextOf(line);
      return <><b>{line.what}</b>{next && <> <span class="hint">{t("next: {step}", { step: next.label })}</span></>}</>;
    } },
    { id: "directions", label: t("directions"), width: "220px", cell: ({ line }) => <span class="hint">{line.directionText}</span> },
    { id: "status", label: t("status"), width: "130px", cell: ({ line }) => <StatusTag status={line.status} /> },
    { id: "priority", label: t("priority"), width: "90px", cell: ({ line }) => <span class={"pri " + line.priority}>{tw(line.priority)}</span> },
    { id: "notes", label: t("notes"), cell: ({ line }) => <span class="hint dt-text">{line.notes}</span> },
  ];
}

type GapHeadProps = { group: GapGroup; percent: number; isOpen: boolean; onToggle: () => void };

// An owner's head across the table: who, how much is left, its ring, and the fold.
function GapHead({ group, percent, isOpen, onToggle }: GapHeadProps): JSX.Element {
  const must = group.lines.filter((l) => l.priority === "must").length;
  return (
    <button type="button" class="cat-group-head" aria-expanded={isOpen} onClick={onToggle}>
      <Avatar name={group.name} size="s" />
      <span class="who grow"><b>{group.name}</b> <span class="hint">{group.detail}</span></span>
      <span class="sum"><span>{t("{n} to do", { n: group.lines.length })}</span>{must > 0 && <span class="pri must">{t("{n} must", { n: must })}</span>}</span>
      <Ring percent={percent} />
      <span class={"chev" + (isOpen ? " open" : "")}><IconChevronDown size="md" /></span>
    </button>
  );
}
