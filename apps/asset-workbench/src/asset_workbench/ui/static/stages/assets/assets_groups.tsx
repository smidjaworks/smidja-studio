// The assets' tiles as laid out: a grid, by run, by prompt (an edited prompt's earlier take folded),
// by look or by sweep, with a head per group that keeps what in it is not kept yet.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { IconChevronDown, IconChevronRight } from "../../ui/icons.js";
import { AssetTile } from "../../shared/asset_tile.js";
import { countText, runTitle } from "../../shared/assets_search.js";
import type { PromptGroup } from "../../shared/gallery_scope_model.js";
import { pipelineTitle } from "../generate_tabs.js";
import { LookGroups } from "../gallery_looks.js";
import { SweepGroups } from "../gallery_sweeps.js";
import { asRenders } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";
import type { Handoffs } from "./use_handoffs.js";
import type { States } from "./use_states.js";
import type { AssetsGrid } from "./use_grid.js";

type Workflow = Parameters<typeof pipelineTitle>[0][number];
type Tile = (item: Entry, at: number) => JSX.Element;

export type TileContext = {
  list: AssetsList;
  states: States;
  handoffs: Handoffs;
  grid: AssetsGrid;
  tabNames: Record<string, string>;
  workflows: ReadonlyArray<Workflow>;
  onOpen: (index: number) => void;
};

// Each tile wears the pipeline that made it while what is shown came from more than one.
const pipelineOf = (item: Entry): string | null => (item.params && item.params.workflow) || null;

type TileMarksProps = { item: Entry; list: AssetsList; isBadged: boolean; workflows: ReadonlyArray<Workflow> };

// What lies over a tile: the review dot, the pipeline badge, a busy background's warning.
function TileMarks({ item, list, isBadged, workflows }: TileMarksProps): JSX.Element {
  const pipeline = pipelineOf(item);
  const busy = list.busyOf(item);
  return (
    <>
      {item.state === "to_review" && <span class="review-dot" title={t("to review")}></span>}
      {list.parts.has("pipeline") && isBadged && pipeline && <span class="pipeline-badge" title={pipeline}>{pipelineTitle(workflows, pipeline)}</span>}
      {busy && busy.busy && <span class="busy-badge"
        title={t("busy background: {n}% of the border is off its main colour, so edit's sampled key will leave some of it",
          { n: Math.round(busy.off * 100) })}>{t("busy bg")}</span>}
    </>
  );
}

// The tile drawer every layout uses: an asset's tile at its place in the order.
export function tileOf(context: TileContext): Tile {
  const { list, states, handoffs, grid, tabNames, workflows, onOpen } = context;
  const { marked, parts } = list;
  const { ordered } = list.laid;
  const isBadged = new Set(marked.shown.map(pipelineOf).filter(Boolean)).size > 1;
  return (item, i) => <AssetTile key={item.id} item={item} at={i} cursor={i === grid.cursor}
    src={api.library.thumbUrl(item.id, 320)} playSrc={api.library.imageUrl(item.id)}
    parts={parts} tabName={(tab) => tabNames[tab] || tab}
    className={"asset-" + (item.state || "kept")}
    kept={item.state === "kept"} selected={marked.selected.has(item.id)}
    onClick={(e) => grid.clickTile(e, item, i)}
    overlay={<TileMarks item={item} list={list} isBadged={isBadged} workflows={workflows} />}
    onStar={() => marked.apply([item.id], { starred: !item.starred })}
    onKeep={() => { states.toggleKeep(item); }}
    onOpen={() => onOpen(ordered.indexOf(item))}
    target={{ kind: "library", id: item.id }} menu={handoffs.alsoFor([item])} onRemove={() => states.setRemoving([item])} />;
}

type GridProps = { items: Entry[]; ordered: Entry[]; tile: Tile };

function Grid({ items, ordered, tile }: GridProps): JSX.Element {
  return <div class="gallery-grid">{items.map((item) => tile(item, ordered.indexOf(item)))}</div>;
}

type GroupHeadProps = { title: string; items: Entry[]; lead?: Children; extra?: Children; onKeepAll: (items: Entry[]) => void };

// A group's title, how many, and keep these.
function GroupHead({ title, items, lead = null, extra = null, onKeepAll }: GroupHeadProps): JSX.Element {
  const notKept = items.filter((i) => i.state !== "kept").length;
  return (
    <div class="group-head">
      {lead}<span class="group-text">{title}</span>
      <span class="hint">{countText(items.length)}</span>
      {extra}
      <span class="grow"></span>
      {items.some((i) => i.state !== "kept") && <button type="button" class="btn text small"
        onClick={() => onKeepAll(items)}>{t("keep these {n}", { n: notKept })}</button>}
    </div>
  );
}

type PromptSectionProps = { group: PromptGroup<Entry>; list: AssetsList; tile: Tile; onKeepAll: (items: Entry[]) => void; onMoreLike: (item: Entry) => void };

// The renders of one prompt row, and its earlier take, folded until asked for.
function PromptSection({ group: g, list, tile, onKeepAll, onMoreLike }: PromptSectionProps): JSX.Element {
  const { ordered, unfolded, toggleEarlier } = list.laid;
  const isUnfolded = unfolded.has(g.index);
  return (
    <section class="prompt-group">
      <GroupHead title={g.prompt || t("no prompt")} items={g.items} onKeepAll={onKeepAll}
        lead={<span class="group-num">{g.index === null ? t("no prompt") : t("prompt {n}", { n: g.index + 1 })}</span>}
        extra={g.index !== null && <button type="button" class="btn text small"
          onClick={() => onMoreLike(g.items[g.items.length - 1])}>{t("more like this")}</button>} /><Grid items={g.items} ordered={ordered} tile={tile} />
      {g.earlier.length > 0 && <button type="button" class="group-earlier"
        aria-expanded={isUnfolded} onClick={() => toggleEarlier(g.index)}>
        {isUnfolded ? <IconChevronDown size="sm" /> : <IconChevronRight size="sm" />}
        {t("earlier take, before the prompt was edited")} · {tn(g.earlier.length, "{n} image", "{n} images")}</button>}
      {isUnfolded && g.earlier.length > 0 && <Grid items={g.earlier} ordered={ordered} tile={tile} />}
    </section>
  );
}

type LaidTilesProps = { list: AssetsList; states: States; handoffs: Handoffs; tile: Tile; tabNames: Record<string, string>; canBuild: boolean; canCatalog: boolean };

// The tiles in the layout chosen.
export function LaidTiles({ list, states, handoffs, tile, tabNames, canBuild, canCatalog }: LaidTilesProps): JSX.Element {
  const { runs, prompts, sweeps, lookLayout, ordered } = list.laid;
  if (runs) {
    return <>{runs.map((g) => <section class="prompt-group run-group" key={g.id || "none"} aria-label={runTitle(g.id, g.tab, tabNames)}>
      <GroupHead title={runTitle(g.id, g.tab, tabNames)} items={g.items} onKeepAll={states.keepAll} /><Grid items={g.items} ordered={ordered} tile={tile} /></section>)}</>;
  }
  if (prompts) {
    return <>{prompts.map((g) => <PromptSection key={g.index ?? "none"} group={g} list={list} tile={tile}
      onKeepAll={states.keepAll} onMoreLike={handoffs.moreLike} />)}</>;
  }
  // The sweeps hand back the rows they were given.
  if (sweeps) return <SweepGroups laid={sweeps} isDrawn={() => true} tile={tile as unknown as Parameters<typeof SweepGroups>[0]["tile"]} ordered={asRenders(ordered)} />;
  if (lookLayout) {
    return <LookGroups state={list.laid.looks} shown={list.marked.shown} laid={lookLayout} tile={tile} ordered={ordered}
      selected={list.marked.selected} onClear={list.marked.bulk.onClear} onKeep={states.keepAll}
      onBuild={canBuild ? handoffs.toBuild : undefined} onCatalog={canCatalog ? handoffs.toCatalog : undefined} />;
  }
  return <Grid items={list.marked.shown} ordered={ordered} tile={tile} />;
}
