// The gallery's "by look" layout: renders sorted into groups that each show one character,
// from what the describe pipeline says about each (POST /gallery/looks). The groups are
// kept in the project, so the layout is there after a reload; a render that arrived since
// waits under "not grouped yet" until the renders are grouped again. Each group's tiles
// are the gallery's own, so selecting, starring, the viewer and keep work as anywhere.
// Each group also tags its renders (look-a unless renamed in its head), so a look can be
// filtered on in any layout and goes to the library with a kept render.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { jobLine, useJob, useProgress } from "../state/progress.js";
import { DescribePipelineSelect, useDescribePipelines } from "../shared/describe_pick.js";
import { isPicture } from "../shared/pipeline_kind.js";
import { noDescribePipeline } from "../shared/pipeline_needs.js";
import { MAX_TAG_LENGTH } from "../shared/tag_editor.js";
import * as api from "../lib/api.js";
import { InlineName } from "../ui/fields.js";
import { CouldNotLoad } from "../ui/empty.js";
import { LookTags } from "./gallery_look_tags.js";
import { indexById } from "../lib/collections.js";
import { t, tn } from "../lib/i18n.js";
import { pipelineFileName } from "../lib/format.js";

type Looks = Schema<"Looks">;
type LooksAnswer = Schema<"LooksAnswer">;
type Render = Schema<"Render">;
type LookChange = Omit<BodyOf<"editLook">, "group">;
// What a look's tiles are: anything the gallery shows, by its id.
type Shown = { id: string; media?: string | null; kind?: string | null };

const MIN = 3;
// The most one run groups (the server's MAX_GROUPED): the writer's model reads every picture's
// description in one message. Any number up to it goes in one run, described in batches.
const MAX = 300;
const letter = (at: number): string => String.fromCharCode(65 + (at % 26)) + (at >= 26 ? String(Math.floor(at / 26)) : "");

// A change to the groups answers with the groups, the renders whose tags moved, and any render
// that already had the most tags allowed and so could not take its look's.
function untaggedLine(count: number): string {
  return tn(count, "{n} render not tagged with its look: it has the most tags allowed already",
    "{n} renders not tagged with their look: they have the most tags allowed already");
}

// The saved groups, grouping afresh, merging and renaming; `looks` is null until something
// is grouped. `onMarks(images)` hears the renders whose tags a change moved.
export function useLooks(onMarks?: ((images: Render[]) => void) | null) {
  const track = useProgress();
  const showBanner = useBanner();
  const pick = useDescribePipelines();
  const { job, cancel } = useJob("looks");
  const [looks, setLooks] = useState<Looks | null>(null);
  const [isRunning, setRunning] = useState(false);
  // A failed read is said in the looks' bar with a retry (`unread`), never offered as nothing grouped.
  const [unread, setUnread] = useState<unknown>(null);
  const [asked, setAsked] = useState(0);
  useEffect(() => {
    setUnread(null);
    api.gallery.looks().then((answer) => setLooks(answer.looks)).catch(setUnread);
  }, [asked]);
  const took = (answer: LooksAnswer) => {
    setLooks(answer.looks);
    if (answer.images && answer.images.length && onMarks) onMarks(answer.images);
    const count = answer.untagged ? answer.untagged.length : 0;
    if (count) showBanner.error(untaggedLine(count));
  };
  // `add` files the renders under the looks already made instead of grouping afresh.
  const group = (ids: string[], add = false) => {
    setRunning(true);
    return track(add ? t("adding to the looks") : t("grouping by look"),
      (id) => api.gallery.group({ ids, workflow: pick.workflow || null, add }, id), { stage: "looks" })
      .then((answer) => { if (!("cancelled" in answer)) took(answer); })
      .catch((error) => { if (!error.cancelled) showBanner.error(error); })
      .finally(() => setRunning(false));
  };
  const merge = (from: number, into: number) => api.gallery.merge(from, into).then(took).catch((error) => showBanner.error(error));
  const rename = (at: number, tag: string) => api.gallery.rename(at, tag).then(took).catch((error) => showBanner.error(error));
  // A look's name, or its kept and struck tags (which re-tag its renders).
  const edit = (at: number, change: LookChange) => api.gallery.edit({ group: at, ...change }).then(took).catch((error) => showBanner.error(error));
  const progress: string = job && job.running ? jobLine(job) : "";
  return { looks, unread, reread: () => setAsked((n: number) => n + 1), pick, isRunning, progress, group, merge, rename, edit, stop: () => cancel() };
}

export type LooksState = ReturnType<typeof useLooks>;

// `name` is what the head shows (the look's own, else "look A"); `count` all its renders, shown or not.
export type LookGroup<T> = {
  at: number; name: string; summary: string; tag: string | null; tags: string[]; struck: string[]; count: number; items: T[];
};
export type LaidLooks<T> = { groups: LookGroup<T>[]; ungrouped: T[] };

// The saved groups laid over what the gallery shows now: each group keeps only its renders
// that pass the filters, and the shown renders in no group come last.
export function lookGroups<T extends Shown>(looks: Looks | null, shown: T[]): LaidLooks<T> {
  if (!looks) return { groups: [], ungrouped: shown };
  const byId = indexById(shown);
  const groups = looks.groups.map((group, at) => ({
    at, name: group.name || t("look {letter}", { letter: letter(at) }), summary: group.summary, tag: group.tag,
    tags: group.tags, struck: group.struck, count: group.ids.length,
    items: group.ids.map((id) => byId.get(id)).filter((item): item is T => !!item),
  }));
  const placed = new Set(looks.groups.flatMap((group) => group.ids));
  return { groups, ungrouped: shown.filter((item) => !placed.has(item.id)) };
}

// A group's tag, shown as a chip; clicking it lets it be renamed (Enter saves; Esc, or leaving
// the field, leaves it as it was).
function LookTag({ tag, onRename }: { tag: string | null; onRename: (tag: string) => void }): JSX.Element {
  return <InlineName name={tag || ""} onRename={onRename} label={t("the look's tag")} maxLength={MAX_TAG_LENGTH} blurKeeps={false}
    className="tag-chip look-tag" inputClassName="tagedit-input look-tag-input" title={t("the tag its renders carry; click to rename")}
    ariaLabel={tag ? t("tag {tag}, rename it", { tag }) : t("give this look a tag")}>{tag ? `# ${tag}` : t("+ tag")}</InlineName>;
}

export type LookTarget = { ids: string[]; label: string; why: string; note: string; ticked: number };

function targetLabel(ticked: number, shown: number, left: number): string {
  if (ticked > 0) return left > 0 ? t("group the first {n} selected", { n: MAX }) : t("group the {n} selected by look", { n: ticked });
  return left > 0 ? t("group the first {n} by look", { n: MAX }) : t("group {n} by look", { n: shown });
}

// What one grouping run takes. Pictures ticked in the gallery win over the ones merely shown, so
// the pictures to group can be picked in this layout; with none ticked, the first MAX shown go.
// `ids` is empty when the run cannot start, and `why` then says what to do. `note` is a hint
// that does not block (some are left for the next run).
export function lookTarget(pictures: ReadonlyArray<Shown>, selected: ReadonlySet<string>, minimum = MIN): LookTarget {
  const ticked = pictures.filter((item) => selected.has(item.id));
  const pool = ticked.length > 0 ? ticked : pictures;
  const take = pool.slice(0, MAX).map((item) => item.id);
  const left = pool.length - take.length;
  let why = "", note = "";
  if (pool.length < minimum) {
    why = ticked.length > 0
      ? t("a look needs at least {n} pictures to compare; tick {more} more, or deselect them to group all shown",
        { n: minimum, more: minimum - ticked.length })
      : t("there must be at least {n} pictures shown to group", { n: minimum });
  } else if (left > 0) {
    note = ticked.length > 0
      ? t("{ticked} ticked, {left} over the limit of {max}; untick {left}, or group the first {max}", { ticked: ticked.length, left, max: MAX })
      : t("{n} shown; {max} is the most one run reads, so {left} are left for the next run", { n: pictures.length, max: MAX, left });
  }
  return { ids: why ? [] : take, label: targetLabel(ticked.length, pictures.length, left), why, note, ticked: ticked.length };
}

type ToolsProps = { state: LooksState; target: LookTarget; why: string; onClear?: (() => void) | null };

// The describe pipeline, then what the run is doing (with its stop) or why it cannot start, and clearing the selection.
function Tools({ state, target, why, onClear }: ToolsProps): JSX.Element {
  const hint = why || target.note;
  return <>
    <DescribePipelineSelect pick={state.pick} disabled={state.isRunning} />
    {state.isRunning
      ? <><span class="hint">{state.progress || t("describing the pictures…")}</span>
        <button type="button" class="btn text small" onClick={state.stop}>{t("stop")}</button></>
      : hint && <span class={"hint" + (why ? " warn" : "")}>{hint}</span>}
    {target.ticked > 0 && onClear && <button type="button" class="btn text small" onClick={onClear}>{t("deselect")}</button>}
  </>;
}

// What the bar over the looks reads: the renders shown, those ticked, and clearing them.
export type LooksBarProps<T extends Shown> = {
  state: LooksState;
  shown: T[];
  selected?: ReadonlySet<string> | null;
  onClear?: (() => void) | null;
};

// What a look's head acts with: keep them, the catalog, build.
export type LookHeadProps<T extends Shown> = {
  state: LooksState;
  onKeep: (items: T[]) => void;
  onBuild?: ((items: T[]) => void) | null;
  onCatalog?: ((items: T[]) => void) | null;
};

type LookGroupsProps<T extends Shown> = LooksBarProps<T> & LookHeadProps<T> & {
  laid: LaidLooks<T>;
  tile: (item: T, at: number) => JSX.Element;
  ordered: T[];
};

// Before anything is grouped: what grouping does, how many are shown and ticked, and the run.
function BeforeGroupingBar<T extends Shown>({ props, target, why }: { props: LooksBarProps<T>; target: LookTarget; why: string }): JSX.Element {
  const { state, shown, onClear } = props;
  const pictures = shown.filter(isPicture);
  const counted = target.ticked > 0
    ? t("{n} shown, {ticked} ticked.", { n: pictures.length, ticked: target.ticked }) : t("{n} shown.", { n: pictures.length });
  return <div class="looks-bar">
    <div class="looks-bar-text">
      <span>{t("Group by look: one group per character, from what the describe pipeline reads in each picture.")}</span>
      <span class="hint">{counted} {t("Tick the ones to group (at least {min}), or tick none to group all shown. Each group tags its renders (look-a, look-b, …).",
        { min: MIN })}</span>
    </div>
    <div class="looks-tools row gap-10">
      <Tools state={state} target={target} why={why} onClear={onClear} />
      <button type="button" class="btn filled" disabled={state.isRunning || !!why} aria-busy={state.isRunning} title={why}
        onClick={() => state.group(target.ids)}>{target.label}</button>
    </div>
  </div>;
}

// The bar over the looks: before any grouping, what it does and the run; after, which pipeline
// grouped them and grouping again. The tiles and the details view's table both stand under it.
export function LooksBar<T extends Shown>(props: LooksBarProps<T>): JSX.Element {
  const { state, shown, selected, onClear } = props;
  const target = lookTarget(shown.filter(isPicture), selected || new Set());
  const why = state.pick.none ? noDescribePipeline() : target.why;
  if (state.unread) return <CouldNotLoad inline title={t("the looks could not be read")} error={state.unread} onRetry={state.reread} />;
  if (!state.looks) return <BeforeGroupingBar props={props} target={target} why={why} />;
  return <div class="looks-tools row gap-10">
    <span class="hint">{t("grouped with {pipeline}", { pipeline: pipelineFileName(state.looks.workflow) })}</span>
    <span class="grow"></span>
    <Tools state={state} target={target} why={why} onClear={onClear} />
    <button type="button" class="btn tonal small" disabled={state.isRunning || !!why} title={why}
      onClick={() => state.group(target.ids)}>{target.ticked > 0 ? t("group the {n} selected again", { n: Math.min(target.ticked, MAX) }) : t("group again")}</button>
  </div>;
}

// A look's head: its name and tag (each renamed where it stands), how many, keep them, the
// catalog, build, merge; and the tags its renders carry, under it.
export function LookHead<T extends Shown>({ props, group }: { props: LookHeadProps<T>; group: LookGroup<T> }): JSX.Element {
  const { state, onKeep, onBuild, onCatalog } = props;
  return <>
    <div class="look-head row gap-10">
      <InlineName name={group.name} onRename={(name) => state.edit(group.at, { name })} label={t("the look's name")} maxLength={40}
        className="look-name" inputClassName="tagedit-input look-name-input" title={t("click to rename this look")}
        ariaLabel={t("{name}, rename it", { name: group.name })} />
      <LookTag tag={group.tag} onRename={(tag) => state.rename(group.at, tag)} />
      <span class="hint look-summary">{tn(group.items.length, "{n} image", "{n} images")}{group.summary ? ` · ${group.summary}` : ""}</span>
      <span class="grow"></span>
      <button type="button" class="btn tonal small" onClick={() => onKeep(group.items)}>{t("keep all {n}", { n: group.items.length })}</button>
      {onCatalog && <button type="button" class="btn tonal small" onClick={() => onCatalog(group.items)}>{t("add to the catalog…")}</button>}
      {onBuild && <button type="button" class="btn tonal small" onClick={() => onBuild(group.items)}>{t("build sprites from these")}</button>}
      {group.at > 0 && <button type="button" class="btn text small" title={t("put these with look A")}
        onClick={() => state.merge(group.at, 0)}>{t("merge into A")}</button>}
    </div>
    {group.tag && <LookTags saved={{ tags: group.tags, struck: group.struck }} count={group.count}
      onApply={(draft) => state.edit(group.at, { tags: draft.kept, struck: draft.struck })} />}
  </>;
}

function LookSection<T extends Shown>({ props, group }: { props: LookGroupsProps<T>; group: LookGroup<T> }): JSX.Element {
  const { tile, ordered } = props;
  return <section class="look-group stack gap-10" aria-label={group.name}>
    <LookHead props={props} group={group} />
    <div class="gallery-grid">{group.items.map((item) => tile(item, ordered.indexOf(item)))}</div>
  </section>;
}

type NotGroupedHeadProps<T extends Shown> = { state: LooksState; ungrouped: T[]; selected?: ReadonlySet<string> | null };

// The head over the renders in no look: added to the looks there are, a new one made only for a
// character none shows.
export function NotGroupedHead<T extends Shown>({ state, ungrouped, selected }: NotGroupedHeadProps<T>): JSX.Element {
  // What "add" takes: the ticked ones among the ungrouped, else the first MAX of them. Unlike a
  // grouping, one picture is enough, since it is compared with the looks that exist.
  const pictures = ungrouped.filter(isPicture);
  const target = lookTarget(pictures, selected || new Set(), 1);
  const label = target.ticked > 0
    ? t("add the {n} selected to the looks", { n: Math.min(target.ticked, MAX) })
    : t("add these {n} to the looks", { n: Math.min(pictures.length, MAX) });
  return <div class="look-head row gap-10">
    <span class="look-name">{t("not grouped yet")}</span>
    <span class="hint">{tn(ungrouped.length, "{n} image rendered or shown since the grouping", "{n} images rendered or shown since the grouping")}</span>
    <span class="grow"></span>
    {target.note && <span class="hint">{target.note}</span>}
    <button type="button" class="btn tonal small" disabled={state.isRunning || state.pick.none || !target.ids.length}
      title={t("file these under the looks above; a new look is made only for a character none of them shows")}
      onClick={() => state.group(target.ids, true)}>{label}</button>
  </div>;
}

function NotGrouped<T extends Shown>({ props }: { props: LookGroupsProps<T> }): JSX.Element | null {
  const { state, laid: { ungrouped }, tile, ordered, selected } = props;
  if (ungrouped.length === 0) return null;
  return <section class="look-group later stack gap-10" aria-label={t("not grouped yet")}>
    <NotGroupedHead state={state} ungrouped={ungrouped} selected={selected} />
    <div class="gallery-grid">{ungrouped.map((item) => tile(item, ordered.indexOf(item)))}</div>
  </section>;
}

// Before anything is grouped the renders are shown as in the grid, so the ones ticked to group
// can be seen and changed here.
export function LookGroups<T extends Shown>(props: LookGroupsProps<T>): JSX.Element {
  const { state, laid, tile, ordered } = props;
  return <div class="looks" role="region" aria-label={t("by look")}>
    <LooksBar {...props} />
    {!state.looks
      ? <div class="gallery-grid">{laid.ungrouped.map((item) => tile(item, ordered.indexOf(item)))}</div>
      : <>{laid.groups.filter((group) => group.items.length > 0).map((group) => <LookSection key={group.at} props={props} group={group} />)}
        <NotGrouped props={props} /></>}
  </div>;
}
