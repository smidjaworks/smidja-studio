"use strict";

// The activity rail: a timeline of what this project has done -- prompts
// saved, batches rendered, images kept -- read from the server's per-project
// events.json. Each row is a verb, not a thumbnail, and clicking one jumps
// back to the stage that produced it. The rail collapses to a glyph strip.

import { useEffect, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import * as api from "./api.js";
import { BatchView } from "./batchview.js";
import { IconArrowRight, IconCheck, IconClock, IconImage, IconPencil } from "./icons.js";

// A relative "how long ago", kept short the way the stepper keeps its labels.
function ago(iso) {
  const then = Date.parse(iso);
  if (Number.isNaN(then)) return "";
  const secs = Math.max(0, Math.round((Date.now() - then) / 1000));
  if (secs < 45) return "now";
  const mins = Math.round(secs / 60);
  if (mins < 60) return `${mins}m`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `${hours}h`;
  return `${Math.round(hours / 24)}d`;
}

// Each event kind decides its glyph, its one-line label, its mono detail, and
// the stage a click returns to. The green tick is the shared "kept" mark.
const SHAPES = {
  prompts: (e) => ({
    icon: IconPencil,
    label: `wrote ${e.count} prompt${e.count === 1 ? "" : "s"}`,
    meta: e.target || "",
    stage: "prompts",
  }),
  rendered: (e) => ({
    icon: IconImage,
    label: `rendered ${e.count}`,
    meta: e.seed != null ? `seed ${e.seed}` : "",
    stage: "generate",
  }),
  kept: (e) => ({
    icon: IconCheck,
    tint: "ok",
    label: `kept ${e.count} · saved`,
    meta: "to library",
    stage: "gallery",
  }),
};

function shapeOf(event) {
  const build = SHAPES[event.kind];
  return build ? build(event) : { icon: IconClock, label: event.kind, meta: "", stage: null };
}

export function ActivityRail({ version, collapsed, onToggle, onJump }) {
  const [events, setEvents] = useState([]);
  const [open, setOpen] = useState(null);

  // A render row that recorded its images opens them; every other row (and
  // renders logged before ids were kept) jumps back to the stage as before.
  const activate = (event, shape) => {
    if (event.kind === "rendered" && Array.isArray(event.image_ids)) setOpen(event);
    else if (shape.stage) onJump(shape.stage);
  };

  useEffect(() => {
    api.events().then((data) => setEvents(data.events)).catch(() => {});
  }, [version]);

  return html`<aside class=${"rail" + (collapsed ? " collapsed" : "")} aria-label="recent activity">
    <div class="rail-head">
      <span class="rail-title">activity</span>
      <span class="grow"></span>
      <button class="icon-btn rail-chev" title=${collapsed ? "expand activity" : "collapse activity"}
        aria-label=${collapsed ? "expand activity" : "collapse activity"} onClick=${onToggle}>
        <${IconArrowRight} size=${15} />
      </button>
    </div>
    ${events.length === 0
      ? html`<div class="rail-empty">nothing yet — your renders and saves show here</div>`
      : html`<div class="rail-list">
          ${events.map((event, i) => {
            const shape = shapeOf(event);
            const Icon = shape.icon;
            return html`<button class="hi" key=${i} title=${shape.stage ? "jump to " + shape.stage : ""}
              disabled=${!shape.stage} onClick=${() => activate(event, shape)}>
              <span class=${"hi-ic" + (shape.tint ? " " + shape.tint : "")}><${Icon} size=${15} /></span>
              <span class="hi-body">
                <span class="hi-label">${shape.label}</span>
                ${shape.meta && html`<span class="hi-meta">${shape.meta}</span>`}
              </span>
              <span class="hi-time">${ago(event.at)}</span>
            </button>`;
          })}
        </div>`}
    <div class="rail-foot">
      <${IconClock} size=${13} />
      <span>this session · kept items live in the library</span>
    </div>
    ${open && html`<${BatchView} event=${open} onClose=${() => setOpen(null)} />`}
  </aside>`;
}
