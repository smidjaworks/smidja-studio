"use strict";

// What the review stage narrows its renders by besides stars and tags: whether
// they are kept, which pipeline made them, and which run. The pure functions
// work on the image list the stage already holds; `ScopeBar` draws the controls.

import { html } from "../lib/html.js";
import { Segmented } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { Chip } from "../ui/chip.js";
import { t, tn } from "../lib/i18n.js";

// `busy` narrows to renders whose border is not one flat colour (they key badly in edit).
// `tab` narrows to the renders of one generate tab (null: every tab's).
export const NO_SCOPE = { kept: "all", pipelines: [], run: null, busy: false, tab: null };

export function isScoped(scope) {
  return scope.kept !== "all" || scope.pipelines.length > 0 || scope.run !== null || !!scope.busy || !!scope.tab;
}

// The generate tab a render was made in; one from before tabs is the first tab's.
export const tabOf = (image) => image.tab || "1";

// The run folder an image was rendered into (``run-20251008-162200``), from its file path.
export function runOf(image) {
  const found = /(run-\d{8}-\d{6}(?:-\d+)?)/.exec(image.file || "");
  return found ? found[1] : null;
}

export function pipelineOf(image) {
  return (image.params && image.params.workflow) || null;
}

// Picked pipelines (a multiple SelectBox, so a long list never runs off the bar) are alternatives (an image has one pipeline), while kept and
// run narrow further, so the three together read as "kept AND from flux OR sdxl AND this run".
export function applyScope(images, scope, kept, busy = NO_BUSY) {
  return images.filter(
    (image) =>
      (scope.kept === "all" || (scope.kept === "kept") === kept.has(image.id)) &&
      (scope.pipelines.length === 0 || scope.pipelines.includes(pipelineOf(image))) &&
      (scope.run === null || runOf(image) === scope.run) &&
      (!scope.busy || busy.has(image.id)) &&
      (!scope.tab || tabOf(image) === scope.tab)
  );
}

const NO_BUSY = new Set();

// The orders the gallery can show its renders in. "as rendered" is the order they came in.
export const SORTS = [
  ["rendered", "as rendered"],
  ["newest", "newest first"],
  ["seed", "seed"],
  ["prompt", "prompt"],
  ["starred", "starred first"],
  ["kept", "kept first"],
];

// The images in the order `sort` names; ties keep the order they came in.
export function sortImages(images, sort, kept) {
  const at = new Map(images.map((image, i) => [image.id, i]));
  const by = {
    newest: (a, b) => at.get(b.id) - at.get(a.id),
    seed: (a, b) => (a.seed ?? Infinity) - (b.seed ?? Infinity),
    prompt: (a, b) => (a.prompt || "").localeCompare(b.prompt || ""),
    starred: (a, b) => Number(!!b.starred) - Number(!!a.starred),
    kept: (a, b) => Number(kept.has(b.id)) - Number(kept.has(a.id)),
  }[sort];
  if (!by) return images;
  return [...images].sort((a, b) => by(a, b) || at.get(a.id) - at.get(b.id));
}

// [name, count] pairs, most used first.
export function pipelinesOf(images) {
  const counts = new Map();
  for (const image of images) {
    const name = pipelineOf(image);
    if (name) counts.set(name, (counts.get(name) || 0) + 1);
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

// The runs among the images, newest first: the folder names sort by time.
export function runsOf(images, kept) {
  const runs = new Map();
  for (const image of images) {
    const id = runOf(image);
    if (!id) continue;
    const run = runs.get(id) || { id, count: 0, keptCount: 0, pipelines: new Set() };
    run.count += 1;
    run.keptCount += kept.has(image.id) ? 1 : 0;
    if (pipelineOf(image)) run.pipelines.add(pipelineOf(image));
    runs.set(id, run);
  }
  return [...runs.values()].sort((a, b) => b.id.localeCompare(a.id));
}

// The images under their runs, newest run first; images with no run folder (a file
// rendered elsewhere) come last as one group with no id. Each keeps its given order.
export function groupByRun(images) {
  const groups = new Map();
  for (const image of images) {
    const id = runOf(image);
    const group = groups.get(id) || { id, items: [], pipelines: new Set() };
    group.items.push(image);
    if (pipelineOf(image)) group.pipelines.add(pipelineOf(image));
    groups.set(id, group);
  }
  return [...groups.values()].sort((a, b) =>
    a.id === null ? 1 : b.id === null ? -1 : b.id.localeCompare(a.id));
}

// The images under the prompt that made them, by prompt number. A prompt edited since
// some were rendered keeps those apart as its "earlier" take: `items` are the ones made
// from its newest words, `earlier` the rest. Images with no prompt number come last.
export function groupByPrompt(images) {
  const groups = new Map();
  for (const image of images) {
    const key = image.prompt_index ?? null;
    if (!groups.has(key)) groups.set(key, { index: key, all: [] });
    groups.get(key).all.push(image);
  }
  return [...groups.values()]
    .sort((a, b) => (a.index === null ? 1 : b.index === null ? -1 : a.index - b.index))
    .map(({ index, all }) => {
      const latest = all[all.length - 1].prompt;
      return {
        index,
        prompt: latest,
        items: all.filter((image) => image.prompt === latest),
        earlier: all.filter((image) => image.prompt !== latest),
      };
    });
}

// `seconds` tells apart runs started in the same minute.
export function runLabel(id, seconds = false) {
  const m = /^run-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})?(?:-(\d+))?/.exec(id || "");
  if (!m) return id || "";
  const when = new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +(m[6] || 0));
  const text = when.toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", ...(seconds ? { second: "2-digit" } : {}),
  });
  return seconds && m[7] ? `${text} (${m[7]})` : text;
}

// Each run's label, with the seconds only where two would otherwise read the same.
function runLabels(runs) {
  const plain = runs.map((run) => runLabel(run.id));
  return runs.map((run, i) => (plain.indexOf(plain[i]) !== plain.lastIndexOf(plain[i]) ? runLabel(run.id, true) : plain[i]));
}

export const KEPT = [
  ["all", "all"],
  ["kept", "kept"],
  ["not", "not kept"],
];

// `showKept` is off where the keep marks are not known (the picture picker).
// `busy` is the ids of renders with a busy background; with any, a chip narrows to them.
// `tabs` ([{id, name}], the generate tabs that made any of them) narrows to one tab's renders
// (canvas 2026-10-24, F); with one tab there is nothing to tell apart.
export function ScopeBar({ images, kept, scope, onChange, showKept = true, busy = NO_BUSY, tabs = [] }) {
  const pipelines = pipelinesOf(images);
  const runs = runsOf(images, kept);
  const labels = runLabels(runs);
  const keptCount = (id) =>
    id === "all" ? images.length : images.filter((image) => kept.has(image.id) === (id === "kept")).length;

  return html`<div class="fbar scope" role="group" aria-label="filter by kept, pipeline and run">
    <div class="fbar-row">
      ${showKept && html`<${Segmented} label="kept" value=${scope.kept} onChange=${(id) => onChange({ ...scope, kept: id })}
        options=${KEPT.map(([id, text]) => ({ value: id, label: html`${text} <span class="mono">${keptCount(id)}</span>` }))} />`}
      ${tabs.length > 1 && html`<span class="fbar-sep"></span><${Segmented} label="generate tab" value=${scope.tab || "every"}
        onChange=${(id) => onChange({ ...scope, tab: id === "every" ? null : id })}
        options=${[{ value: "every", label: html`every tab <span class="mono">${images.length}</span>` },
          ...tabs.map((t) => ({ value: t.id, label: html`${t.name} <span class="mono">${images.filter((image) => tabOf(image) === t.id).length}</span>` }))]} />`}
      ${pipelines.length > 1 && html`${showKept && html`<span class="fbar-sep"></span>`}<span class="hint">pipeline</span>
        <${SelectBox} variant="chip" multiple searchable label="pipeline" placeholder=${t("any pipeline")} value=${scope.pipelines}
          options=${[
            { value: "", label: t("any pipeline"), detail: tn(images.length, "{n} image", "{n} images") },
            ...pipelines.map(([name, count]) => ({ value: name, label: name, detail: tn(count, "{n} image", "{n} images") })),
          ]}
          onChange=${(e) => onChange({ ...scope, pipelines: e.currentTarget.value })} />`}
      ${runs.length > 1 && html`<span class="fbar-sep"></span><span class="hint">run</span>
        <${SelectBox} variant="chip" searchable label="run" placeholder="any run" value=${scope.run || ""}
          options=${[
            { value: "", label: "any run", detail: `${images.length} images` },
            ...runs.map((run, i) => ({
              value: run.id, label: labels[i], search: run.id,
              detail: `${[...run.pipelines].join(", ") || "unknown pipeline"} · ${run.count} images · ${run.keptCount} kept`,
            })),
          ]}
          onChange=${(e) => onChange({ ...scope, run: e.currentTarget.value || null })} />`}
      ${busy.size > 0 && html`<span class="fbar-sep"></span>
        <${Chip} className="busy-chip" on=${!!scope.busy} count=${images.filter((image) => busy.has(image.id)).length}
          title="renders whose border is not one flat colour; edit's sampled key will leave some of it"
          onClick=${() => onChange({ ...scope, busy: !scope.busy })}>busy background<//>`}
      <span class="grow"></span>
      ${isScoped(scope) && html`<button type="button" class="btn text small" onClick=${() => onChange(NO_SCOPE)}>clear</button>`}
    </div>
  </div>`;
}
