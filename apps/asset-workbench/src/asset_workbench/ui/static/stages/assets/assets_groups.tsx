// The assets' tiles as laid out: a grid, by run, by prompt (an edited prompt's earlier take folded),
// by look or by sweep, with a head per group that keeps what in it is not kept yet.

import type { JSX } from "preact";
import { Fragment } from "../../vendor/preact.module.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { IconChevronDown, IconChevronRight, IconRing } from "../../ui/icons.js";
import { AssetTile, assetWhat } from "../../shared/asset_tile.js";
import { ImageTile } from "../../shared/imagetile.js";
import { Thumb } from "../../shared/thumb.js";
import { isEditRunning, openAgain } from "../../shared/edit_pictures.js";
import type { EditPicture } from "../../shared/edit_pictures.js";
import { useDialogSessions } from "../../state/dialog_sessions.js";
import { countText, runTitle } from "../../shared/assets_search.js";
import type { PromptGroup } from "../../shared/gallery_scope_model.js";
import { pipelineTitle } from "../generate_tabs.js";
import { LookGroups } from "../gallery_looks.js";
import { SweepGroups } from "../gallery_sweeps.js";
import { asRenders } from "./assets_model.js";
import type { Entry, RunGroup } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";
import type { Handoffs } from "./use_handoffs.js";
import type { States } from "./use_states.js";
import type { Coming } from "./beside.js";
import { takeBack } from "./use_again.js";
import type { AssetsGrid } from "./use_grid.js";

type Workflow = Parameters<typeof pipelineTitle>[0][number];
type Tile = (item: Entry, at: number) => JSX.Element;

export type TileContext = {
  list: AssetsList;
  states: States;
  grid: AssetsGrid;
  tabNames: Record<string, string>;
  workflows: ReadonlyArray<Workflow>;
  // The ids of a frame set being built, in its order: each tile among them wears its number.
  numbered?: ReadonlyArray<string> | null;
  onOpen: (index: number) => void;
};

// Each tile wears the pipeline that made it while what is shown came from more than one.
const pipelineOf = (item: Entry): string | null => (item.params && item.params.workflow) || null;

// `at`: its place in a frame set being built, from 0; -1 when it is none of it.
type TileMarksProps = { item: Entry; list: AssetsList; isBadged: boolean; workflows: ReadonlyArray<Workflow>; at: number };

// What lies over a tile: its number in a set being built, the review dot, the pipeline badge, a busy
// background's warning.
function TileMarks({ item, list, isBadged, workflows, at }: TileMarksProps): JSX.Element {
  const pipeline = pipelineOf(item);
  const busy = list.busyOf(item);
  return (
    <>
      {at >= 0 && <span class="tile-order" title={t("frame {n} of the set", { n: at + 1 })}>{at + 1}</span>}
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
  const { list, states, grid, tabNames, workflows, numbered = null, onOpen } = context;
  const { marked, parts } = list;
  const { ordered } = list.laid;
  const isBadged = new Set(marked.shown.map(pipelineOf).filter(Boolean)).size > 1;
  const asset = (item: Entry, i: number) => <AssetTile key={item.id} item={item} at={i} cursor={i === grid.cursor}
    src={api.library.thumbUrl(item.id, 320)} playSrc={api.library.imageUrl(item.id)}
    parts={parts} tabName={(tab) => tabNames[tab] || tab}
    className={"asset-" + (item.state || "kept")}
    kept={item.state === "kept"} selected={marked.selected.has(item.id)}
    onClick={(e) => grid.clickTile(e, item, i)} onMenu={(e) => grid.openMenu(e, item, i)}
    overlay={<TileMarks item={item} list={list} isBadged={isBadged} workflows={workflows} at={numbered ? numbered.indexOf(item.id) : -1} />}
    onStar={() => marked.apply([item.id], { starred: !item.starred })}
    onKeep={() => { states.toggleKeep(item); }}
    onOpen={() => onOpen(ordered.indexOf(item))} />;
  return (item, i) => {
    const coming = list.coming.filter((one) => one.source === item.id);
    return coming.length ? <Fragment key={item.id}>{asset(item, i)}{coming.map((one) => <ComingTile key={one.key} coming={one} of={item}
      onStop={() => { takeBack(one.ask, list).catch(list.fail); }} />)}</Fragment> : asset(item, i);
  };
}

// How far a coming card is: a ring and the word, then the sampler's bar and step while it renders.
function ComingState({ coming }: { coming: Coming }): JSX.Element {
  const isRunning = coming.status === "running";
  const { step = 0, steps } = coming.item;
  const percent = steps ? Math.round((100 * step) / steps) : 0;
  return <span class="coming-state">
    <span class="coming-word"><IconRing className="load-ring" spin={isRunning} size="sm" />
      {isRunning ? t("rendering") : coming.status === "held" ? t("held") : t("waiting")}</span>
    {isRunning && <span class="jstrip-bar" role="progressbar" aria-label={t("rendering")}
      aria-valuemin={0} aria-valuemax={100} aria-valuenow={steps ? percent : undefined}>
      <span class={"jstrip-fill" + (steps ? "" : " indeterminate")} style={steps ? `width: ${percent}%` : undefined}></span></span>}
    {isRunning && !!steps && <span class="hint mono">{t("step {n} of {count}", { n: step, count: steps })}</span>}
  </span>;
}

type ComingTileProps = { coming: Coming; of: Entry; onStop: () => void };

// A picture on its way, beside what it is made of (TODO canvas 2026-12-19, item 2): a card of the
// others' size, its source dimmed under how far it is, and stop. Nothing to select yet.
const ComingTile = ({ coming, of, onStop }: ComingTileProps): JSX.Element => (
  <ImageTile item={{}} src={api.library.thumbUrl(of.id, 320)} className="coming" badge={null}
    overlay={<ComingState coming={coming} />}
    caption={<span class="name tile-seed mono">{coming.label || t("from {what}", { what: assetWhat(of) })}</span>}
    tools={<button type="button" class="btn text small" onClick={onStop}>{t("stop")}</button>} />);

type GridProps = { items: Entry[]; ordered: Entry[]; tile: Tile };

function Grid({ items, ordered, tile }: GridProps): JSX.Element {
  return <div class="gallery-grid">{items.map((item) => tile(item, ordered.indexOf(item)))}</div>;
}

type GroupHeadProps = { title: string; items: Entry[]; lead?: Children; extra?: Children; onKeepAll: (items: Entry[]) => void };

// A group's title, how many, and keep these.
export function GroupHead({ title, items, lead = null, extra = null, onKeepAll }: GroupHeadProps): JSX.Element {
  const notKept = items.filter((i) => i.state !== "kept").length;
  return (
    <div class="group-head">
      {lead}<span class="group-text" title={title}>{title}</span>
      <span class="hint">{countText(items.length)}</span>
      {extra}
      <span class="grow"></span>
      {items.some((i) => i.state !== "kept") && <button type="button" class="btn text small"
        onClick={() => onKeepAll(items)}>{t("keep these {n}", { n: notKept })}</button>}
    </div>
  );
}

// What the results are named after: `<the picture> · variant` (`· edited`); a picture with no
// name left only the word.
function sourceName(group: RunGroup): string {
  const { images } = group.source!;
  if (images.length > 1) return tn(images.length, "{n} picture", "{n} pictures");
  const label = group.items[0].label || "";
  const at = label.lastIndexOf(" · ");
  return at > 0 ? label.slice(0, at) : t("a picture");
}

// The pictures as the edit dialog takes them. A picture copied in from the library (`ref:`) has
// no thumbnail of its own here.
const sourcePictures = (group: RunGroup, name: string): EditPicture[] => group.source!.images.map((image) => (
  { key: image, render: image, thumb: image.startsWith("ref:") ? "" : api.generate.thumbUrl(image, 320), label: group.source!.images.length === 1 ? name : "" }));

// The band over an edit's or a variant's results (gaps canvas 6B): the picture they were made
// from, the same asked again with its words to change, and the rest dropped once some are kept.
export function SourceHead({ group, states }: { group: RunGroup; states: States }): JSX.Element {
  useDialogSessions(); // "again" waits while the renders are on the line
  const { source, items } = group as RunGroup & { source: NonNullable<RunGroup["source"]> };
  const name = sourceName(group);
  const pictures = sourcePictures(group, name);
  const waiting = items.filter((item) => item.state === "to_review");
  const isBusy = isEditRunning(pictures);
  const title = source.isVariant ? t("variants of {what}", { what: name })
    : t("edits of {what}: “{asked}”", { what: name, asked: source.instruction });
  return <GroupHead title={title} items={items} onKeepAll={states.keepAll}
    lead={pictures.length === 1 && <Thumb className="group-source" src={pictures[0].thumb} alt="" fallback="" />}
    extra={<>
      <button type="button" class="btn text small" disabled={isBusy}
        title={isBusy ? t("its renders are still on the render line") : t("the same again, with its words to change")}
        onClick={() => openAgain(pictures, source.isVariant, source.instruction)}>{t("again, with changes…")}</button>
      {waiting.length > 0 && (waiting.length < items.length || states.keptGroups.has(group.key)) && <button type="button" class="btn text small"
        title={t("drop what is not kept of these")} onClick={() => { states.setStateOf(waiting, "dropped"); }}>{t("drop the rest")}</button>}
    </>} />;
}

type PromptHeadProps = { group: PromptGroup<Entry>; onKeepAll: (items: Entry[]) => void; onMoreLike: (item: Entry) => void };

// A prompt row's head: its number, its words, how many, more like this, keep these.
export function PromptHead({ group: g, onKeepAll, onMoreLike }: PromptHeadProps): JSX.Element {
  return <GroupHead title={g.prompt || t("no prompt")} items={g.items} onKeepAll={onKeepAll}
    lead={<span class="group-num">{g.index === null ? t("no prompt") : t("prompt {n}", { n: g.index + 1 })}</span>}
    extra={g.index !== null && <button type="button" class="btn text small"
      onClick={() => onMoreLike(g.items[g.items.length - 1])}>{t("more like this")}</button>} />;
}

// Unfolds a prompt row's earlier take, from before its prompt was edited.
export function EarlierToggle({ group: g, list }: { group: PromptGroup<Entry>; list: AssetsList }): JSX.Element | null {
  const { unfolded, toggleEarlier } = list.laid;
  const isUnfolded = unfolded.has(g.index);
  if (g.earlier.length === 0) return null;
  return <button type="button" class="group-earlier" aria-expanded={isUnfolded} onClick={() => toggleEarlier(g.index)}>
    {isUnfolded ? <IconChevronDown size="sm" /> : <IconChevronRight size="sm" />}
    {t("earlier take, before the prompt was edited")} · {tn(g.earlier.length, "{n} image", "{n} images")}</button>;
}

type PromptSectionProps = PromptHeadProps & { list: AssetsList; tile: Tile };

// The renders of one prompt row, and its earlier take, folded until asked for.
function PromptSection({ group: g, list, tile, onKeepAll, onMoreLike }: PromptSectionProps): JSX.Element {
  const { ordered, unfolded } = list.laid;
  return (
    <section class="prompt-group">
      <PromptHead group={g} onKeepAll={onKeepAll} onMoreLike={onMoreLike} /><Grid items={g.items} ordered={ordered} tile={tile} />
      <EarlierToggle group={g} list={list} />
      {unfolded.has(g.index) && g.earlier.length > 0 && <Grid items={g.earlier} ordered={ordered} tile={tile} />}
    </section>
  );
}

type LaidTilesProps = { list: AssetsList; states: States; handoffs: Handoffs; tile: Tile; tabNames: Record<string, string>; canBuild: boolean; canCatalog: boolean };

// The tiles in the layout chosen.
export function LaidTiles({ list, states, handoffs, tile, tabNames, canBuild, canCatalog }: LaidTilesProps): JSX.Element {
  const { runs, prompts, sweeps, lookLayout, ordered } = list.laid;
  if (runs) {
    return <>{runs.map((g) => <section class={"prompt-group run-group" + (g.source ? " source-group" : "")} key={g.key || "none"} aria-label={runTitle(g.id, g.tab, tabNames)}>
      {g.source ? <SourceHead group={g} states={states} />
        : <GroupHead title={runTitle(g.id, g.tab, tabNames)} items={g.items} onKeepAll={states.keepAll} />}
      <Grid items={g.items} ordered={ordered} tile={tile} /></section>)}</>;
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
  return <Grid items={ordered} ordered={ordered} tile={tile} />;
}
