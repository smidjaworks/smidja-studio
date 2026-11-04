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
import { DescribePipelineSelect, pipelineName, useDescribePipelines } from "../shared/describe_pick.js";
import { isPicture } from "../shared/pipeline_kind.js";
import * as api from "../lib/api.js";
import { plural } from "../lib/format.js";
import { InlineName } from "../ui/fields.js";
import { indexById } from "../lib/collections.js";

type Looks = Schema<"Looks">;
type LooksAnswer = Schema<"LooksAnswer">;
type Render = Schema<"Render">;
// What a look's tiles are: anything the gallery shows, by its id.
type Shown = { id: string; media?: string | null; kind?: string | null };

const MIN = 3;
const MAX = 32;
const letter = (at: number): string => String.fromCharCode(65 + (at % 26)) + (at >= 26 ? String(Math.floor(at / 26)) : "");
// api.ts names a look's group a string; the routes take its place in the list (MergeBody, RenameBody)
const groupAt = (at: number): string => at as unknown as string;

// A change to the groups answers with the groups, the renders whose tags moved, and any render
// that already had the most tags allowed and so could not take its look's.
function untaggedLine(count: number): string {
  return `${plural(count, "render")} not tagged with ${count === 1 ? "its" : "their"} look: ${
    count === 1 ? "it has" : "they have"} the most tags allowed already`;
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
  useEffect(() => { api.gallery.looks().then((answer) => setLooks(answer.looks)).catch(() => {}); }, []);
  const took = (answer: LooksAnswer) => {
    setLooks(answer.looks);
    if (answer.images && answer.images.length && onMarks) onMarks(answer.images);
    const count = answer.untagged ? answer.untagged.length : 0;
    if (count) showBanner.error(untaggedLine(count));
  };
  // `add` files the renders under the looks already made instead of grouping afresh.
  const group = (ids: string[], add = false) => {
    setRunning(true);
    return track(add ? "adding to the looks" : "grouping by look",
      (id) => api.gallery.group({ ids, workflow: pick.workflow || null, add }, id), { stage: "looks" })
      .then((answer) => { if (!("cancelled" in answer)) took(answer); })
      .catch((error) => { if (!error.cancelled) showBanner.error(error); })
      .finally(() => setRunning(false));
  };
  const merge = (from: number, into: number) => api.gallery.merge(groupAt(from), groupAt(into)).then(took).catch((error) => showBanner.error(error));
  const rename = (at: number, tag: string) => api.gallery.rename(groupAt(at), tag).then(took).catch((error) => showBanner.error(error));
  const progress: string = job && job.running ? jobLine(job) : "";
  return { looks, pick, isRunning, progress, group, merge, rename, stop: () => cancel() };
}

export type LooksState = ReturnType<typeof useLooks>;

export type LookGroup<T> = { at: number; name: string; summary: string; tag: string | null; items: T[] };
export type LaidLooks<T> = { groups: LookGroup<T>[]; ungrouped: T[] };

// The saved groups laid over what the gallery shows now: each group keeps only its renders
// that pass the filters, and the shown renders in no group come last.
export function lookGroups<T extends Shown>(looks: Looks | null, shown: T[]): LaidLooks<T> {
  if (!looks) return { groups: [], ungrouped: shown };
  const byId = indexById(shown);
  const groups = looks.groups.map((group, at) => ({
    at, name: `look ${letter(at)}`, summary: group.summary, tag: group.tag,
    items: group.ids.map((id) => byId.get(id)).filter((item): item is T => !!item),
  }));
  const placed = new Set(looks.groups.flatMap((group) => group.ids));
  return { groups, ungrouped: shown.filter((item) => !placed.has(item.id)) };
}

// A group's tag, shown as a chip; clicking it lets it be renamed (Enter saves; Esc, or leaving
// the field, leaves it as it was).
function LookTag({ tag, onRename }: { tag: string | null; onRename: (tag: string) => void }): JSX.Element {
  return <InlineName name={tag || ""} onRename={onRename} label="the look's tag" maxLength={24} blurKeeps={false}
    className="tag-chip look-tag" inputClassName="tagedit-input look-tag-input" title="the tag its renders carry; click to rename"
    ariaLabel={tag ? `tag ${tag}, rename it` : "give this look a tag"}>{tag ? `# ${tag}` : "+ tag"}</InlineName>;
}

export type LookTarget = { ids: string[]; label: string; why: string; note: string; ticked: number };

function targetLabel(ticked: number, shown: number, left: number): string {
  if (ticked > 0) return left > 0 ? `group the first ${MAX} selected` : `group the ${ticked} selected by look`;
  return left > 0 ? `group the first ${MAX} by look` : `group ${shown} by look`;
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
      ? `a look needs at least ${minimum} pictures to compare; tick ${minimum - ticked.length} more, or clear the selection to group the first ${MAX}`
      : `there must be at least ${minimum} pictures shown to group`;
  } else if (left > 0) {
    note = ticked.length > 0
      ? `${ticked.length} ticked, ${left} over the limit of ${MAX}; untick ${left}, or group the first ${MAX}`
      : `${pictures.length} shown; ${MAX} is the most one run reads, so ${left} are left for the next run`;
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
      ? <><span class="hint">{state.progress || "describing the pictures…"}</span>
        <button type="button" class="btn text small" onClick={state.stop}>stop</button></>
      : hint && <span class={"hint" + (why ? " warn" : "")}>{hint}</span>}
    {target.ticked > 0 && onClear && <button type="button" class="btn text small" onClick={onClear}>clear selection</button>}
  </>;
}

type LookGroupsProps<T extends Shown> = {
  state: LooksState;
  shown: T[];
  laid: LaidLooks<T>;
  tile: (item: T, at: number) => JSX.Element;
  ordered: T[];
  selected?: ReadonlySet<string> | null;
  onClear?: (() => void) | null;
  onKeep: (items: T[]) => void;
  onBuild?: ((items: T[]) => void) | null;
  onCatalog?: ((items: T[]) => void) | null;
};

// Before anything is grouped the renders are shown as in the grid, so the ones ticked to group
// can be seen and changed here.
function BeforeGrouping<T extends Shown>({ props, target, why }: { props: LookGroupsProps<T>; target: LookTarget; why: string }): JSX.Element {
  const { state, shown, laid, tile, ordered, onClear } = props;
  const pictures = shown.filter(isPicture);
  return <div class="looks" role="region" aria-label="by look">
    <div class="looks-bar">
      <div class="looks-bar-text">
        <span>Group by look: one group per character, from what the describe pipeline reads in each picture.</span>
        <span class="hint">{pictures.length} shown{target.ticked > 0 ? `, ${target.ticked} ticked` : ""}.
          Tick {MIN} to {MAX}, or tick none to group the first {MAX}. Each group tags its renders (look-a, look-b, …).</span>
      </div>
      <div class="looks-tools">
        <Tools state={state} target={target} why={why} onClear={onClear} />
        <button type="button" class="btn filled" disabled={state.isRunning || !!why} title={why}
          onClick={() => state.group(target.ids)}>{target.label}</button>
      </div>
    </div>
    <div class="gallery-grid">{laid.ungrouped.map((item) => tile(item, ordered.indexOf(item)))}</div>
  </div>;
}

function LookSection<T extends Shown>({ props, group }: { props: LookGroupsProps<T>; group: LookGroup<T> }): JSX.Element {
  const { state, tile, ordered, onKeep, onBuild, onCatalog } = props;
  return <section class="look-group" aria-label={group.name}>
    <div class="look-head">
      <span class="look-name">{group.name}</span>
      <LookTag tag={group.tag} onRename={(tag) => state.rename(group.at, tag)} />
      <span class="hint look-summary">{plural(group.items.length, "image")}{group.summary ? ` · ${group.summary}` : ""}</span>
      <span class="grow"></span>
      <button type="button" class="btn tonal small" onClick={() => onKeep(group.items)}>keep all {group.items.length}</button>
      {onCatalog && <button type="button" class="btn tonal small" onClick={() => onCatalog(group.items)}>add to the catalog…</button>}
      {onBuild && <button type="button" class="btn tonal small" onClick={() => onBuild(group.items)}>build sprites from these</button>}
      {group.at > 0 && <button type="button" class="btn text small" title="put these with look A"
        onClick={() => state.merge(group.at, 0)}>merge into A</button>}
    </div>
    <div class="gallery-grid">{group.items.map((item) => tile(item, ordered.indexOf(item)))}</div>
  </section>;
}

// The renders in no look: added to the looks there are, a new one made only for a character none shows.
function NotGrouped<T extends Shown>({ props }: { props: LookGroupsProps<T> }): JSX.Element | null {
  const { state, laid: { ungrouped }, tile, ordered, selected } = props;
  if (ungrouped.length === 0) return null;
  // What "add" takes: the ticked ones among the ungrouped, else the first MAX of them. Unlike a
  // grouping, one picture is enough, since it is compared with the looks that exist.
  const pictures = ungrouped.filter(isPicture);
  const target = lookTarget(pictures, selected || new Set(), 1);
  const label = target.ticked > 0
    ? `add the ${Math.min(target.ticked, MAX)} selected to the looks` : `add these ${Math.min(pictures.length, MAX)} to the looks`;
  return <section class="look-group later" aria-label="not grouped yet">
    <div class="look-head">
      <span class="look-name">not grouped yet</span>
      <span class="hint">{plural(ungrouped.length, "image")} rendered or shown since the grouping</span>
      <span class="grow"></span>
      {target.note && <span class="hint">{target.note}</span>}
      <button type="button" class="btn tonal small" disabled={state.isRunning || state.pick.none || !target.ids.length}
        title="file these under the looks above; a new look is made only for a character none of them shows"
        onClick={() => state.group(target.ids, true)}>{label}</button>
    </div>
    <div class="gallery-grid">{ungrouped.map((item) => tile(item, ordered.indexOf(item)))}</div>
  </section>;
}

export function LookGroups<T extends Shown>(props: LookGroupsProps<T>): JSX.Element {
  const { state, shown, selected, onClear } = props;
  const target = lookTarget(shown.filter(isPicture), selected || new Set());
  const why = state.pick.none ? "no describe pipeline is set up; add one in settings" : target.why;
  if (!state.looks) return <BeforeGrouping props={props} target={target} why={why} />;
  return <div class="looks" role="region" aria-label="by look">
    <div class="looks-tools">
      <span class="hint">grouped with {pipelineName(state.looks.workflow)}</span>
      <span class="grow"></span>
      <Tools state={state} target={target} why={why} onClear={onClear} />
      <button type="button" class="btn tonal small" disabled={state.isRunning || !!why} title={why}
        onClick={() => state.group(target.ids)}>{target.ticked > 0 ? `group the ${Math.min(target.ticked, MAX)} selected again` : "group again"}</button>
    </div>
    {props.laid.groups.filter((group) => group.items.length > 0).map((group) => <LookSection key={group.at} props={props} group={group} />)}
    <NotGrouped props={props} />
  </div>;
}
