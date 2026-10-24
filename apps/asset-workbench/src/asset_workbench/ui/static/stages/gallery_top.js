"use strict";

// The gallery's slim filter row: once the full filter bars have scrolled away under the
// fixed header, one row stands in for them -- the search, a chip for each filter in force
// (each clears with its x), how many are shown, and "all filters", which goes back up to
// the full bars. It reads and sets the same state the full bars do, so the two never
// disagree.

import { html } from "../lib/html.js";
import { NO_SCOPE, runLabel } from "../shared/gallery_scope.js";
import { Chip } from "../ui/chip.js";
import { TextField } from "../ui/components.js";

const KEPT_WORDS = { kept: "kept", not: "not kept" };

// Every filter in force, as [key, label, clear()].
function activeFilters(scope, setScope, filter, setFilter) {
  const chips = [];
  if (scope.kept && scope.kept !== "all")
    chips.push(["kept", `kept: ${KEPT_WORDS[scope.kept] || scope.kept}`, () => setScope({ ...scope, kept: NO_SCOPE.kept })]);
  for (const name of scope.pipelines || [])
    chips.push([`p:${name}`, `pipeline: ${name}`,
      () => setScope({ ...scope, pipelines: scope.pipelines.filter((p) => p !== name) })]);
  if (scope.run) chips.push(["run", `run: ${runLabel(scope.run)}`, () => setScope({ ...scope, run: null })]);
  if (scope.busy) chips.push(["busy", "busy background", () => setScope({ ...scope, busy: false })]);
  if (scope.tab) chips.push(["tab", "one generate tab", () => setScope({ ...scope, tab: null })]);
  if (filter.starredOnly) chips.push(["star", "starred", () => setFilter({ ...filter, starredOnly: false })]);
  for (const tag of filter.tags || [])
    chips.push([`t:${tag}`, `tag: ${tag}`, () => setFilter({ ...filter, tags: filter.tags.filter((t) => t !== tag) })]);
  return chips;
}

export function SlimFilters({ scope, setScope, filter, setFilter, shown, total, onAll }) {
  const chips = activeFilters(scope, setScope, filter, setFilter);
  return html`<div class="fbar slim-filters" role="group" aria-label="filters, folded">
    <div class="fbar-row">
      <${TextField} bare type="search" className="fbar-search slim-search" label="search prompts, tags and seeds"
        placeholder="search prompts, tags, seeds" value=${filter.text}
        onInput=${(e) => setFilter({ ...filter, text: e.currentTarget.value })} />
      ${chips.length === 0
        ? html`<span class="hint">no filters</span>`
        : chips.map(([key, label, clear]) => html`<${Chip} key=${key} on=${true} className="slim-chip" label=${label} onRemove=${clear}>${label}<//>`)}
      ${shown !== total && html`<span class="hint mono">showing ${shown} of ${total}</span>`}
      <span class="grow"></span>
      <button type="button" class="btn text small" onClick=${onAll}>all filters</button>
    </div>
  </div>`;
}
