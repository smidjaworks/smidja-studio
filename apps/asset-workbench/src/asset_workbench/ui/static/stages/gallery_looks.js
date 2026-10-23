"use strict";

// The gallery's "by look" layout: renders sorted into groups that each show one character,
// from what the describe pipeline says about each (POST /gallery/looks). The groups are
// kept in the project, so the layout is there after a reload; a render that arrived since
// waits under "not grouped yet" until the renders are grouped again. Each group's tiles
// are the gallery's own, so selecting, starring, the viewer and keep work as anywhere.
// Each group also tags its renders (look-a unless renamed in its head), so a look can be
// filtered on in any layout and goes to the library with a kept render.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { clock, useJob, useProgress } from "../state/progress.js";
import { DescribePipelineSelect, pipelineName, useDescribePipelines } from "../shared/describe_pick.js";
import { isPicture } from "../shared/pipeline_kind.js";
import * as api from "../lib/api.js";
import { plural } from "../lib/format.js";
import { TextField } from "../ui/components.js";

const MIN = 3;
const MAX = 32;
const letter = (at) => String.fromCharCode(65 + (at % 26)) + (at >= 26 ? String(Math.floor(at / 26)) : "");

// The saved groups, grouping afresh, merging and renaming; `looks` is null until something
// is grouped. `onMarks(images)` hears the renders whose tags a change moved.
export function useLooks(onMarks) {
  const track = useProgress();
  const showBanner = useBanner();
  const pick = useDescribePipelines();
  const { job, cancel } = useJob("looks");
  const [looks, setLooks] = useState(null);
  const [running, setRunning] = useState(false);
  useEffect(() => { api.gallery.looks().then((d) => setLooks(d.looks)).catch(() => {}); }, []);

  // A change to the groups answers with the groups, the renders whose tags moved, and any
  // render that already had the most tags allowed and so could not take its look's.
  const took = (data) => {
    setLooks(data.looks);
    if (data.images && data.images.length && onMarks) onMarks(data.images);
    const n = data.untagged ? data.untagged.length : 0;
    if (n) showBanner(`${plural(n, "render")} not tagged with ${n === 1 ? "its" : "their"} look: ${
      n === 1 ? "it has" : "they have"} the most tags allowed already`, true);
  };
  // `add` files the renders under the looks already made instead of grouping afresh.
  const group = (ids, add = false) => {
    setRunning(true);
    return track(add ? "adding to the looks" : "grouping by look",
      (id) => api.gallery.group({ ids, workflow: pick.workflow || null, add }, id), { stage: "looks" })
      .then((data) => { if (!data.cancelled) took(data); })
      .catch((e) => { if (!e.cancelled) showBanner(e, true); })
      .finally(() => setRunning(false));
  };
  const merge = (from, into) => api.gallery.merge(from, into).then(took).catch((e) => showBanner(e, true));
  const rename = (at, tag) => api.gallery.rename(at, tag).then(took).catch((e) => showBanner(e, true));
  const progress = job && job.running
    ? [job.phase, job.elapsed_ms ? clock(job.elapsed_ms) : ""].filter(Boolean).join(" · ") : "";
  return { looks, pick, running, progress, group, merge, rename, stop: () => cancel() };
}

// The saved groups laid over what the gallery shows now: each group keeps only its renders
// that pass the filters, and the shown renders in no group come last.
export function lookGroups(looks, shown) {
  if (!looks) return { groups: [], ungrouped: shown };
  const byId = new Map(shown.map((img) => [img.id, img]));
  const groups = looks.groups.map((g, at) => ({
    at, name: `look ${letter(at)}`, summary: g.summary, tag: g.tag,
    items: g.ids.map((id) => byId.get(id)).filter(Boolean),
  }));
  const placed = new Set(looks.groups.flatMap((g) => g.ids));
  return { groups, ungrouped: shown.filter((img) => !placed.has(img.id)) };
}

// A group's tag, shown as a chip; clicking it lets it be renamed (Enter saves, Esc leaves it).
function LookTag({ tag, onRename }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(tag || "");
  const input = useRef(null);
  useEffect(() => { if (editing && input.current) input.current.select(); }, [editing]);
  if (editing)
    return html`<${TextField} bare inputRef=${input} className="tagedit-input look-tag-input" label="the look's tag" maxLength="24"
      value=${draft} onInput=${(e) => setDraft(e.currentTarget.value)}
      onBlur=${() => setEditing(false)}
      onEnter=${() => { setEditing(false); if (draft.trim() && draft.trim() !== tag) onRename(draft); }}
      onKeyDown=${(e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); setEditing(false); } }} />`;
  return html`<button type="button" class="tag-chip look-tag" title="the tag its renders carry; click to rename"
    aria-label=${tag ? `tag ${tag}, rename it` : "give this look a tag"}
    onClick=${() => { setDraft(tag || ""); setEditing(true); }}>${tag ? `# ${tag}` : "+ tag"}</button>`;
}

// What one grouping run takes. Pictures ticked in the gallery win over the ones merely shown, so
// the pictures to group can be picked in this layout; with none ticked, the first MAX shown go.
// `ids` is empty when the run cannot start, and `why` then says what to do. `note` is a hint
// that does not block (some are left for the next run).
export function lookTarget(pictures, selected, minimum = MIN) {
  const ticked = pictures.filter((img) => selected.has(img.id));
  const pool = ticked.length > 0 ? ticked : pictures;
  const take = pool.slice(0, MAX).map((img) => img.id);
  const left = pool.length - take.length;
  let label;
  if (ticked.length > 0)
    label = left > 0 ? `group the first ${MAX} selected` : `group the ${ticked.length} selected by look`;
  else label = left > 0 ? `group the first ${MAX} by look` : `group ${pictures.length} by look`;

  let why = "", note = "";
  if (pool.length < minimum)
    why = ticked.length > 0
      ? `a look needs at least ${minimum} pictures to compare; tick ${minimum - ticked.length} more, or clear the selection to group the first ${MAX}`
      : `there must be at least ${minimum} pictures shown to group`;
  else if (left > 0)
    note = ticked.length > 0
      ? `${ticked.length} ticked, ${left} over the limit of ${MAX}; untick ${left}, or group the first ${MAX}`
      : `${pictures.length} shown; ${MAX} is the most one run reads, so ${left} are left for the next run`;
  return { ids: why ? [] : take, label, why, note, ticked: ticked.length };
}

export function LookGroups({ state, shown, laid, tile, ordered, selected, onClear, onKeep, onBuild, onCharacter }) {
  const pictures = shown.filter(isPicture);
  const target = lookTarget(pictures, selected || new Set());
  const why = state.pick.none ? "no describe pipeline is set up; add one in settings" : target.why;
  const groupTarget = () => state.group(target.ids);
  const hint = why || target.note;
  const tools = html`<${DescribePipelineSelect} pick=${state.pick} disabled=${state.running} />
    ${state.running
      ? html`<span class="hint">${state.progress || "describing the pictures…"}</span>
        <button type="button" class="btn text small" onClick=${state.stop}>stop</button>`
      : hint && html`<span class=${"hint" + (why ? " warn" : "")}>${hint}</span>`}
    ${target.ticked > 0 && onClear && html`<button type="button" class="btn text small" onClick=${onClear}>clear selection</button>`}`;

  // Before anything is grouped the renders are shown as in the grid, so the ones ticked to group
  // can be seen and changed here.
  if (!state.looks)
    return html`<div class="looks" role="region" aria-label="by look">
      <div class="looks-bar">
        <div class="looks-bar-text">
          <span>Group by look: one group per character, from what the describe pipeline reads in each picture.</span>
          <span class="hint">${pictures.length} shown${target.ticked > 0 ? `, ${target.ticked} ticked` : ""}.
            Tick ${MIN} to ${MAX}, or tick none to group the first ${MAX}. Each group tags its renders (look-a, look-b, …).</span>
        </div>
        <div class="looks-tools">
          ${tools}
          <button type="button" class="btn filled" disabled=${state.running || !!why} title=${why}
            onClick=${groupTarget}>${target.label}</button>
        </div>
      </div>
      <div class="gallery-grid">${laid.ungrouped.map((img) => tile(img, ordered.indexOf(img)))}</div>
    </div>`;

  const { groups, ungrouped } = laid;
  // What "add" takes: the ticked ones among the ungrouped, else the first MAX of them. Unlike a
  // grouping, one picture is enough, since it is compared with the looks that exist.
  const addTarget = lookTarget(ungrouped.filter(isPicture), selected || new Set(), 1);
  const addLabel = addTarget.ticked > 0
    ? `add the ${Math.min(addTarget.ticked, MAX)} selected to the looks` : `add these ${Math.min(ungrouped.filter(isPicture).length, MAX)} to the looks`;
  return html`<div class="looks" role="region" aria-label="by look">
    <div class="looks-tools">
      <span class="hint">grouped with ${pipelineName(state.looks.workflow)}</span>
      <span class="grow"></span>
      ${tools}
      <button type="button" class="btn tonal small" disabled=${state.running || !!why} title=${why}
        onClick=${groupTarget}>${target.ticked > 0 ? `group the ${Math.min(target.ticked, MAX)} selected again` : "group again"}</button>
    </div>
    ${groups.filter((g) => g.items.length > 0).map((g) => html`<section class="look-group" key=${g.at}
        aria-label=${g.name}>
      <div class="look-head">
        <span class="look-name">${g.name}</span>
        <${LookTag} tag=${g.tag} onRename=${(tag) => state.rename(g.at, tag)} />
        <span class="hint look-summary">${plural(g.items.length, "image")}${g.summary ? ` · ${g.summary}` : ""}</span>
        <span class="grow"></span>
        <button type="button" class="btn tonal small" onClick=${() => onKeep(g.items)}>keep all ${g.items.length}</button>
        ${onCharacter && html`<button type="button" class="btn tonal small" onClick=${() => onCharacter(g.items)}>make character</button>`}
        ${onBuild && html`<button type="button" class="btn tonal small" onClick=${() => onBuild(g.items)}>build sprites from these</button>`}
        ${g.at > 0 && html`<button type="button" class="btn text small" title="put these with look A"
          onClick=${() => state.merge(g.at, 0)}>merge into A</button>`}
      </div>
      <div class="gallery-grid">${g.items.map((img) => tile(img, ordered.indexOf(img)))}</div>
    </section>`)}
    ${ungrouped.length > 0 && html`<section class="look-group later" aria-label="not grouped yet">
      <div class="look-head">
        <span class="look-name">not grouped yet</span>
        <span class="hint">${plural(ungrouped.length, "image")} rendered or shown since the grouping</span>
        <span class="grow"></span>
        ${addTarget.note && html`<span class="hint">${addTarget.note}</span>`}
        <button type="button" class="btn tonal small" disabled=${state.running || state.pick.none || !addTarget.ids.length}
          title="file these under the looks above; a new look is made only for a character none of them shows"
          onClick=${() => state.group(addTarget.ids, true)}>${addLabel}</button>
      </div>
      <div class="gallery-grid">${ungrouped.map((img) => tile(img, ordered.indexOf(img)))}</div>
    </section>`}
  </div>`;
}
