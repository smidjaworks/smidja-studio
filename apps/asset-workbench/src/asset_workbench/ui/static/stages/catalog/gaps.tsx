// What is still to do, the ones that block you first: every slot, background and asset that is not
// approved, grouped by who it is for. A group's header says how much is left and carries a ring; its
// lines keep the same columns in every group, with directions in compass order. Slots of one animation
// that share a status fold into one line ("left, right", or "all 8"). The same list is what the hand-off
// for an artist is made from.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { IconCheck, IconChecklist, IconChevronDown } from "../../ui/icons.js";
import { Avatar, PRIORITIES, Ring, STATUSES, StatusTag, directionText, nextStage, stagesOf } from "../../shared/catalog_status.js";
import type { StageInfo } from "../../shared/catalog_status.js";
import * as api from "../../lib/api.js";
import { Chip } from "../../ui/chip.js";
import { ExportCatalog, scopeOptions } from "./gaps_export.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { PageHead } from "../../ui/page_head.js";
import { toggled } from "../../lib/collections.js";
import type { CatalogAnimation, CatalogContext, CatalogData, CatalogDrawer, CoverageMatrix } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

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
      : every > 1 && line.directions.length === every ? `all ${every}`
      : line.directions.map(directionText).join(", ");
    return line;
  });
}

const isAssetKind = (kind: WorkItem["kind"]): boolean => kind.startsWith("asset");

// Lines of one owner together, in the order the server listed the owners.
function grouped(lines: ReadonlyArray<GapLine>): GapGroup[] {
  const groups = new Map<string, GapGroup>();
  for (const line of lines) {
    const key = line.kind === "background" ? "area:" + line.owner_id : isAssetKind(line.kind) ? "assets"
      : line.kind === "look_slot" ? "look:" + line.owner_id : "character:" + line.owner_id;
    const group = groups.get(key) || { key, owner_id: line.owner_id, name: isAssetKind(line.kind) ? "Assets" : line.owner,
      detail: isAssetKind(line.kind) ? "" : line.detail, kind: line.kind, lines: [] };
    group.lines.push(line);
    groups.set(key, group);
  }
  return [...groups.values()];
}

// How much of an owner is approved, for the ring on its header.
function percentOf(group: GapGroup, data: CatalogData, matrix: CoverageMatrix): number {
  if (group.key.startsWith("character:")) return matrix.rows.find((r) => r.character_id === group.owner_id)?.percent ?? 0;
  if (group.key.startsWith("look:")) return matrix.rows.flatMap((r) => r.looks).find((look) => look.look_id === group.owner_id)?.percent ?? 0;
  const mine: ReadonlyArray<{ status: string }> = group.key === "assets" ? data.assets : data.backgrounds.filter((b) => b.area_id === group.owner_id);
  return mine.length ? Math.round(100 * mine.filter((b) => b.status === "approved").length / mine.length) : 0;
}

// The drawer a line opens: its cell, its background or its asset.
const drawerOf = (line: GapLine): CatalogDrawer =>
  (line.kind === "slot" ? { kind: "cell", ownerId: line.owner_id, typeId: line.anim_type_id ?? "" }
    : line.kind === "asset_animation" ? { kind: "assetAnim", ownerId: line.owner_id, typeId: line.anim_type_id ?? "" }
    : line.kind === "look_slot" ? { kind: "lookAnim", ownerId: line.owner_id, typeId: line.anim_type_id ?? "" }
    : line.kind === "background" ? { kind: "background", id: line.background_id ?? null }
    : { kind: "asset", id: line.asset_id ?? null });

// The list for the scope, priority and statuses picked, read again whenever the catalog is.
function useGaps(data: CatalogData) {
  const showBanner = useBanner();
  const [scope, setScope] = useState("project");
  const [priority, setPriority] = useState("");
  const [status, setStatus] = useState<string[]>([]);
  const [listing, setListing] = useState<Gaps | null>(null);
  useEffect(() => {
    api.catalog.gaps({ scope, priority: priority || undefined, status }).then(setListing).catch((e) => showBanner.error(e));
  }, [scope, priority, status.join(), data]);
  const toggleStatus = (id: string) => setStatus((now) => (now.includes(id) ? now.filter((s) => s !== id) : [...now, id]));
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
  return (
    <div class="cat-page">
      <GapsHead data={data} gaps={gaps} isFoldable={groups.length > 0} isAllFolded={isAllFolded}
        onFoldAll={() => setFolded(isAllFolded ? new Set() : new Set(groups.map((g) => g.key)))} onExport={() => setExporting(true)} />
      {listing === null ? <Loading>{t("reading the gaps…")}</Loading>
        : groups.length === 0
        ? <EmptyState icon={isEmpty ? IconChecklist : IconCheck} title={isEmpty ? t("nothing to track yet") : t("nothing is missing")}>{isEmpty
            ? t("Add characters, backgrounds or assets and what they need shows up here.")
            : t("Everything in this scope is approved.")}</EmptyState>
        : (
          <div class="cat-list-box">
            <div class="cat-gi head"><span>{t("what")}</span><span>{t("directions")}</span><span>{t("status")}</span><span>{t("priority")}</span><span>{t("notes")}</span></div>
            {groups.map((group) => <GapSection key={group.key} group={group} percent={percentOf(group, data, matrix)} isOpen={!folded.has(group.key)}
              nextOf={nextOf} onToggle={() => setFolded((now) => toggled(now, group.key))} onEdit={(line) => open(drawerOf(line))} />)}
          </div>
        )}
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

// The page's head: how much is left, and the scope, priority and status filters.
function GapsHead({ data, gaps, isFoldable, isAllFolded, onFoldAll, onExport }: GapsHeadProps): JSX.Element {
  const { listing } = gaps;
  const counts = (name: string) => (listing ? listing.items.filter((i) => i.status === name).length : 0);
  return (
    <PageHead title={t("gaps")} hint={t("everything not approved, what blocks you first")}
      count={listing && `${tn(listing.total, "{n} item", "{n} items")} · ${t("{n} must", { n: listing.must })}`}>
      <div class="cat-scope"><SelectBox label={t("scope")} value={gaps.scope} options={scopeOptions(data)}
        onChange={(e) => gaps.setScope(e.currentTarget.value)} /></div>
      <Segmented label={t("priority")} value={gaps.priority} onChange={gaps.setPriority}
        options={[["", "all"], ...PRIORITIES.map((p): Segment => [p.id, p.label])]} />
      {STATUSES.filter((s) => s.id !== "approved").map((s) => <Chip key={s.id} on={gaps.status.includes(s.id)}
        count={counts(s.id)} onClick={() => gaps.toggleStatus(s.id)}>{s.label}</Chip>)}
      <span class="grow"></span>
      <button type="button" class="btn tonal" disabled={!isFoldable} onClick={onFoldAll}>{isAllFolded ? t("expand all") : t("collapse all")}</button>
      <button type="button" class="btn filled" onClick={onExport}>{t("export hand-off…")}</button>
    </PageHead>
  );
}

type GapSectionProps = {
  group: GapGroup;
  percent: number;
  isOpen: boolean;
  nextOf: (line: GapLine) => StageInfo | null;
  onToggle: () => void;
  onEdit: (line: GapLine) => void;
};

// One owner's lines under a header that folds them.
function GapSection({ group, percent, isOpen, nextOf, onToggle, onEdit }: GapSectionProps): JSX.Element {
  const must = group.lines.filter((l) => l.priority === "must").length;
  return (
    <section>
      <button type="button" class="cat-gh" aria-expanded={isOpen} onClick={onToggle}>
        <Avatar name={group.name} size="s" />
        <span class="who"><b>{group.name}</b> <span class="hint">{group.detail}</span></span>
        <span class="sum"><span>{t("{n} to do", { n: group.lines.length })}</span>{must > 0 && <span class="pri must">{t("{n} must", { n: must })}</span>}</span>
        <Ring percent={percent} />
        <span class={"chev" + (isOpen ? " open" : "")}><IconChevronDown size="md" /></span>
      </button>
      {isOpen && group.lines.map((line, i) => {
        const next = nextOf(line);
        return (
          <button type="button" key={i} class="cat-gi" onClick={() => onEdit(line)}>
            <span><b>{line.what}</b>{next && <> <span class="hint">{t("next: {step}", { step: next.label })}</span></>}</span>
            <span class="hint">{line.directionText}</span>
            <StatusTag status={line.status} />
            <span><span class={"pri " + line.priority}>{line.priority}</span></span>
            <span class="hint">{line.notes}</span>
          </button>
        );
      })}
    </section>
  );
}
