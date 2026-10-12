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
    if (n) showBanner(`${n} render${n === 1 ? "" : "s"} not tagged with ${n === 1 ? "its" : "their"} look: ${
      n === 1 ? "it has" : "they have"} the most tags allowed already`, true);
  };
  const group = (ids) => {
    setRunning(true);
    return track("grouping by look", (id) => api.gallery.group({ ids, workflow: pick.workflow || null }, id),
      { stage: "looks" })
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
    return html`<input ref=${input} class="tagedit-input look-tag-input" aria-label="the look's tag" maxlength="24"
      value=${draft} onInput=${(e) => setDraft(e.currentTarget.value)}
      onBlur=${() => setEditing(false)}
      onKeyDown=${(e) => {
        if (e.key === "Enter") { e.preventDefault(); setEditing(false); if (draft.trim() && draft.trim() !== tag) onRename(draft); }
        else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); setEditing(false); }
      }} />`;
  return html`<button type="button" class="tag-chip look-tag" title="the tag its renders carry; click to rename"
    aria-label=${tag ? `tag ${tag}, rename it` : "give this look a tag"}
    onClick=${() => { setDraft(tag || ""); setEditing(true); }}>${tag ? `# ${tag}` : "+ tag"}</button>`;
}

export function LookGroups({ state, shown, laid, tile, ordered, onKeep, onBuild }) {
  const pictures = shown.filter(isPicture);
  const why = state.pick.none ? "no describe pipeline is set up; add one in settings"
    : pictures.length < MIN ? `there must be at least ${MIN} pictures shown to group`
    : pictures.length > MAX ? `group at most ${MAX} at a time; narrow the gallery with the filters first` : "";
  const groupShown = () => state.group(pictures.map((img) => img.id));
  const tools = html`<${DescribePipelineSelect} pick=${state.pick} disabled=${state.running} />
    ${state.running
      ? html`<span class="hint">${state.progress || "describing the pictures…"}</span>
        <button type="button" class="btn text small" onClick=${state.stop}>stop</button>`
      : why && html`<span class="hint">${why}</span>`}`;

  if (!state.looks)
    return html`<div class="looks-empty" role="region" aria-label="by look">
      <p>Sort the renders shown into groups that each show one character. The describe pipeline
        reads each picture, and the writer's model groups them by face, hair, outfit and palette;
        pose and expression do not split a group. Each group tags its renders (look-a, look-b, …),
        so you can filter by a look anywhere and rename its tag here.</p>
      <div class="looks-tools">
        <button type="button" class="btn filled" disabled=${state.running || !!why} title=${why}
          onClick=${groupShown}>group ${pictures.length} by look</button>
        ${tools}
      </div>
    </div>`;

  const { groups, ungrouped } = laid;
  return html`<div class="looks" role="region" aria-label="by look">
    <div class="looks-tools">
      <span class="hint">grouped with ${pipelineName(state.looks.workflow)}</span>
      <span class="grow"></span>
      ${tools}
      <button type="button" class="btn tonal small" disabled=${state.running || !!why} title=${why}
        onClick=${groupShown}>group again</button>
    </div>
    ${groups.filter((g) => g.items.length > 0).map((g) => html`<section class="look-group" key=${g.at}
        aria-label=${g.name}>
      <div class="look-head">
        <span class="look-name">${g.name}</span>
        <${LookTag} tag=${g.tag} onRename=${(tag) => state.rename(g.at, tag)} />
        <span class="hint look-summary">${g.items.length} image${g.items.length === 1 ? "" : "s"}${g.summary ? ` · ${g.summary}` : ""}</span>
        <span class="grow"></span>
        <button type="button" class="btn tonal small" onClick=${() => onKeep(g.items)}>keep all ${g.items.length}</button>
        ${onBuild && html`<button type="button" class="btn tonal small" onClick=${() => onBuild(g.items)}>build sprites from these</button>`}
        ${g.at > 0 && html`<button type="button" class="btn text small" title="put these with look A"
          onClick=${() => state.merge(g.at, 0)}>merge into A</button>`}
      </div>
      <div class="gallery-grid">${g.items.map((img) => tile(img, ordered.indexOf(img)))}</div>
    </section>`)}
    ${ungrouped.length > 0 && html`<section class="look-group later" aria-label="not grouped yet">
      <div class="look-head">
        <span class="look-name">not grouped yet</span>
        <span class="hint">${ungrouped.length} image${ungrouped.length === 1 ? "" : "s"} rendered or shown since the grouping</span>
      </div>
      <div class="gallery-grid">${ungrouped.map((img) => tile(img, ordered.indexOf(img)))}</div>
    </section>`}
  </div>`;
}
