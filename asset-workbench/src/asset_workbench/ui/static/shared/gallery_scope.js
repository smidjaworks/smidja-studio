"use strict";

// What the review stage narrows its renders by besides stars and tags: whether
// they are kept, which pipeline made them, and which run. The pure functions
// work on the image list the stage already holds; `ScopeBar` draws the controls.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";

export const NO_SCOPE = { kept: "all", pipelines: [], run: null };

export function isScoped(scope) {
  return scope.kept !== "all" || scope.pipelines.length > 0 || scope.run !== null;
}

// The run folder an image was rendered into (``run-20251008-162200``), from its file path.
export function runOf(image) {
  const found = /(run-\d{8}-\d{6}(?:-\d+)?)/.exec(image.file || "");
  return found ? found[1] : null;
}

export function pipelineOf(image) {
  return (image.params && image.params.workflow) || null;
}

// Picked pipelines are alternatives (an image has one pipeline), while kept and
// run narrow further, so the three together read as "kept AND from flux OR sdxl AND this run".
export function applyScope(images, scope, kept) {
  return images.filter(
    (image) =>
      (scope.kept === "all" || (scope.kept === "kept") === kept.has(image.id)) &&
      (scope.pipelines.length === 0 || scope.pipelines.includes(pipelineOf(image))) &&
      (scope.run === null || runOf(image) === scope.run)
  );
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

export function runLabel(id) {
  const m = /^run-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})/.exec(id || "");
  if (!m) return id || "";
  const when = new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]);
  return when.toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

const KEPT = [
  ["all", "all"],
  ["kept", "kept"],
  ["not", "not kept"],
];

// `showKept` is off where the keep marks are not known (the picture picker).
export function ScopeBar({ images, kept, scope, onChange, showKept = true }) {
  const [listing, setListing] = useState(false);
  const pipelines = pipelinesOf(images);
  const runs = runsOf(images, kept);
  const chosenRun = runs.find((run) => run.id === scope.run);
  const togglePipeline = (name) =>
    onChange({
      ...scope,
      pipelines: scope.pipelines.includes(name)
        ? scope.pipelines.filter((p) => p !== name)
        : [...scope.pipelines, name],
    });
  const keptCount = (id) =>
    id === "all" ? images.length : images.filter((image) => kept.has(image.id) === (id === "kept")).length;

  return html`<div class="fbar scope" role="group" aria-label="filter by kept, pipeline and run">
    <div class="fbar-row">
      ${showKept && html`<div class="fseg" role="group" aria-label="kept">
        ${KEPT.map(([id, text]) => html`<button type="button" key=${id} class=${scope.kept === id ? "on" : ""}
          aria-pressed=${scope.kept === id} onClick=${() => onChange({ ...scope, kept: id })}>
          ${text} <span class="mono">${keptCount(id)}</span></button>`)}
      </div>`}
      ${pipelines.length > 1 && html`${showKept && html`<span class="fbar-sep"></span>`}<span class="hint">pipeline</span>
        ${pipelines.map(([name, count]) => html`<button type="button" key=${name}
          class=${"fchip" + (scope.pipelines.includes(name) ? " on" : "")}
          aria-pressed=${scope.pipelines.includes(name)} onClick=${() => togglePipeline(name)}>
          ${name} <span class="mono">${count}</span></button>`)}`}
      ${runs.length > 1 && html`<span class="fbar-sep"></span><span class="hint">run</span>
        <span class="runpick">
          <button type="button" class=${"fchip" + (scope.run ? " on" : "")} aria-expanded=${listing}
            onClick=${() => setListing(!listing)}>
            ${chosenRun ? runLabel(chosenRun.id) : "any run"} ▾</button>
          ${listing && html`<div class="runpop" role="listbox" aria-label="runs">
            <button type="button" role="option" aria-selected=${scope.run === null}
              class=${scope.run === null ? "on" : ""}
              onClick=${() => { onChange({ ...scope, run: null }); setListing(false); }}>
              <b>any run</b><span class="hint">${images.length} images</span></button>
            ${runs.map((run) => html`<button type="button" role="option" key=${run.id}
              aria-selected=${scope.run === run.id} class=${scope.run === run.id ? "on" : ""}
              onClick=${() => { onChange({ ...scope, run: run.id }); setListing(false); }}>
              <b>${runLabel(run.id)}</b>
              <span class="hint">${[...run.pipelines].join(", ") || "unknown pipeline"} · ${run.count} images · ${run.keptCount} kept</span>
            </button>`)}
          </div>`}
        </span>`}
      <span class="grow"></span>
      ${isScoped(scope) && html`<button type="button" class="btn text small" onClick=${() => onChange(NO_SCOPE)}>clear</button>`}
    </div>
  </div>`;
}
