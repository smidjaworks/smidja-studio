"use strict";

// The activity rail: a timeline of what this project has done -- prompts
// saved, batches rendered, images kept -- read from the server's per-project
// events.json, grouped by day. A job that is running now is pinned above the
// history, the counters double as the filter, a render row shows thumbnails
// and expands to its parameters, and a click jumps back to the stage that
// produced it. It is closed until asked for: the title bar's activity button opens
// it over the stage, and a pin docks it beside the stage instead.

import { useEffect, useMemo, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { bytesText } from "../lib/format.js";
import { BatchView } from "./batchview.js";
import { clock, useLiveJob } from "../state/progress.js";
import {
  IconArrowRight, IconCheck, IconChevronDown, IconClock, IconExpand, IconFilm, IconFolder,
  IconImage, IconLibrary, IconPencil, IconPin, IconTrash, IconX,
} from "../ui/icons.js";
import { Thumb, renderRef } from "../shared/thumb.js";

const THUMBS = 4;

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

// Which day an event belongs to, for the group headings.
function dayOf(iso) {
  const then = new Date(iso);
  if (Number.isNaN(then.getTime())) return "earlier";
  const midnight = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((midnight(new Date()) - midnight(then)) / 86400000);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  return then.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function clockTime(iso) {
  const then = new Date(iso);
  return Number.isNaN(then.getTime())
    ? ""
    : then.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

// Each event kind decides its glyph, its one-line label, its chips, and the stage
// a click returns to. The green tick is the shared "kept" mark.
const SHAPES = {
  prompts: (e) => ({
    icon: IconPencil,
    label: `wrote ${e.count} prompt${e.count === 1 ? "" : "s"}`,
    chips: [e.target].filter(Boolean),
    quote: e.snippet || "",
    stage: "prompts",
    open: "open prompts",
  }),
  described: (e) => ({
    icon: IconImage,
    label: `read ${e.count} thing${e.count === 1 ? "" : "s"} off a picture`,
    chips: [e.workflow].filter(Boolean),
    quote: e.snippet || "",
    stage: "prompts",
    open: "open prompts",
  }),
  rendered: (e) => ({
    icon: IconImage,
    label: `rendered ${e.count}`,
    chips: [e.seed != null ? `seed ${e.seed}` : null, e.workflow].filter(Boolean),
    stage: "generate",
    open: Array.isArray(e.image_ids) ? "open images" : "",
  }),
  kept: (e) => ({
    icon: IconCheck,
    tint: "ok",
    label: `kept ${e.count} · saved`,
    chips: ["to library"],
    stage: "library",
    open: "open library",
  }),
  deleted: (e) => ({
    icon: IconTrash,
    label: `deleted ${e.count} render${e.count === 1 ? "" : "s"}`,
    chips: [],
    stage: null,
  }),
  // The build half: each save names its frame set and jumps to its own step.
  built: (e) => ({
    icon: IconFolder,
    tint: "build",
    label: `built a set of ${e.count}`,
    chips: [e.set, `from ${e.count} render${e.count === 1 ? "" : "s"}`].filter(Boolean),
    stage: "pick",
    open: "open pick",
  }),
  removed: (e) => ({
    icon: IconTrash,
    tint: "build",
    label: `removed a set of ${e.frames}`,
    chips: [e.set].filter(Boolean),
    stage: null,
  }),
  pruned: (e) => ({
    icon: IconTrash,
    label: `pruned ${bytesText(e.freed || 0)}`,
    chips: Object.keys(e.rules || {}),
    stage: null,
  }),
  // A frame set's frames on pick, or held renders in the build hand-off sheet.
  likeness: (e) => {
    const what = e.scope === "renders" ? "renders" : "frames";
    return {
      icon: IconImage,
      tint: e.scope === "renders" ? undefined : "build",
      label: e.odd ? `${e.odd} of ${e.checked} ${what} looked odd` : `${e.checked} ${what} look alike`,
      chips: [e.set, e.workflow].filter(Boolean),
      stage: e.scope === "renders" ? "gallery" : "pick",
      open: e.scope === "renders" ? "open gallery" : "open pick",
    };
  },
  grouped: (e) => ({
    icon: IconImage,
    label: `grouped ${e.count} renders into ${e.groups} look${e.groups === 1 ? "" : "s"}`,
    chips: [e.workflow].filter(Boolean),
    stage: "gallery",
    open: "open gallery",
  }),
  picked: (e) => ({
    icon: IconCheck,
    tint: "build",
    label: `picked ${e.count} frame${e.count === 1 ? "" : "s"}`,
    chips: [e.set].filter(Boolean),
    stage: "pick",
    open: "open pick",
  }),
  cutout: (e) => ({
    icon: IconExpand,
    tint: "build",
    label: `cut out ${e.count} frame${e.count === 1 ? "" : "s"}`,
    chips: [e.set].filter(Boolean),
    stage: "edit",
    open: "open edit",
  }),
  packed: (e) => ({
    icon: IconLibrary,
    tint: "build",
    label: `packed ${e.name || "a sheet"}`,
    chips: [e.set].filter(Boolean),
    stage: "pack",
    open: "open pack",
  }),
  animated: (e) => ({
    icon: IconFilm,
    tint: "build",
    label: `animated ${e.name || "an animation"}`,
    chips: [e.set].filter(Boolean),
    stage: "animate",
    open: "open animate",
  }),
  composed: (e) => ({
    icon: IconFilm,
    tint: "build",
    label: `composed ${e.name || "an animation"}`,
    chips: [e.set].filter(Boolean),
    stage: "compose",
    open: "open compose",
  }),
};

// The build half's kinds, which the "build" filter groups.
const BUILD_KINDS = ["built", "removed", "picked", "cutout", "packed", "animated", "composed"];
const inFilter = (event, filter) =>
  filter === "all" || (filter === "build" ? BUILD_KINDS.includes(event.kind) : event.kind === filter);

function shapeOf(event) {
  const build = SHAPES[event.kind];
  return build ? build(event) : { icon: IconClock, label: event.kind, chips: [], stage: null };
}

const FILTERS = [
  { id: "all", label: "all" },
  { id: "prompts", label: "prompts" },
  { id: "rendered", label: "renders" },
  { id: "build", label: "build" },
  { id: "kept", label: "kept" },
];

function LiveCard({ job, cancel }) {
  const known = job.total != null && job.total > 0;
  const percent = known ? Math.min(100, Math.round((100 * job.done) / job.total)) : 0;
  const current = job.items.find((i) => i.status === "running" || i.status === "writing");
  return html`<div class="rl-live" role="status">
    <div class="rl-live-row">
      <span class="jdot"></span>
      <span class="rl-live-title">
        ${job.label}${known && html` <span class="mono">${Math.min(job.done + 1, job.total)}</span> of <span class="mono">${job.total}</span>`}
      </span>
      <span class="grow"></span>
      <span class="mono rl-live-time">${clock(job.elapsed_ms)}</span>
      <button class="rl-stop" title="stop" aria-label=${"stop " + job.label}
        disabled=${job.cancelling} onClick=${cancel}>
        <svg width="9" height="9" viewBox="0 0 10 10" fill="currentColor"><rect width="10" height="10" rx="1.5" /></svg>
      </button>
    </div>
    <div class="rl-bar" role="progressbar" aria-label=${job.label} aria-valuemin="0" aria-valuemax="100"
        aria-valuenow=${known ? percent : null}>
      <span class=${known ? "" : "indeterminate"} style=${known ? `width: ${percent}%` : null}></span>
    </div>
    ${current && (current.label || current.prompt) &&
      html`<div class="rl-live-item mono">${current.label || current.prompt}</div>`}
  </div>`;
}

function Thumbs({ ids }) {
  const [broken, setBroken] = useState(false);
  if (broken || !ids || ids.length === 0) return null;
  const more = ids.length - THUMBS;
  return html`<div class="rl-thumbs">
    ${ids.slice(0, THUMBS).map((id) => html`<${Thumb} key=${id} className="rl-thumb" item=${renderRef(id)} w=${96}
      onError=${() => setBroken(true)} />`)}
    ${more > 0 && html`<span class="rl-thumb more mono">+${more}</span>`}
  </div>`;
}

function Row({ event, last, expanded, onToggle, onActivate }) {
  const shape = shapeOf(event);
  const Icon = shape.icon;
  const expandable = event.kind === "rendered";
  return html`<div class=${"rl" + (last ? " last" : "")}>
    <span class=${"rl-node" + (shape.tint ? " " + shape.tint : "")}><${Icon} size=${13} /></span>
    <div class=${"rl-card" + (expanded ? " open" : "")}>
      <div class="rl-top">
        <button class="rl-main" disabled=${!shape.stage}
          title=${shape.stage ? "jump to " + shape.stage : ""} onClick=${() => onActivate(event, shape)}>
          <span class="rl-label">${shape.label}</span>
        </button>
        <span class="rl-time mono" title=${event.at}>${ago(event.at)}</span>
        ${expandable && html`<button class=${"rl-chev" + (expanded ? " open" : "")}
          aria-expanded=${expanded} aria-label=${expanded ? "hide details" : "show details"}
          onClick=${onToggle}><${IconChevronDown} size=${13} /></button>`}
      </div>
      ${event.kind === "rendered" && html`<${Thumbs} ids=${event.image_ids} />`}
      ${shape.quote && html`<div class="rl-quote mono">${shape.quote}</div>`}
      ${expanded && html`<div class="rl-kv">
        <span>workflow</span><span>${event.workflow || "—"}</span>
        <span>seed</span><span>${event.seed != null ? event.seed : "—"}</span>
        <span>images</span><span>${event.count}</span>
        <span>finished</span><span>${clockTime(event.at)}</span>
      </div>`}
      ${(shape.chips.length > 0 || shape.open) && html`<div class="rl-foot">
        ${shape.chips.map((chip) => html`<span class="rl-chip mono" key=${chip}>${chip}</span>`)}
        <span class="grow"></span>
        ${shape.open && html`<button class="rl-open" onClick=${() => onActivate(event, shape)}>
          ${shape.open} <${IconArrowRight} size=${11} /></button>`}
      </div>`}
    </div>
  </div>`;
}

export function ActivityRail({ version, pinned, onPin, onClose, onJump }) {
  const railRef = useRef(null);
  const [events, setEvents] = useState([]);
  const [open, setOpen] = useState(null);
  const [filter, setFilter] = useState("all");
  const [expanded, setExpanded] = useState(null);
  const { job: live, cancel } = useLiveJob();

  // A render row that recorded its images opens them; every other row (and
  // renders logged before ids were kept) jumps back to the stage as before.
  const activate = (event, shape) => {
    if (event.kind === "rendered" && Array.isArray(event.image_ids)) setOpen(event);
    else if (shape.stage) onJump(shape.stage);
  };

  // Opened over the stage, it takes focus, so Escape and the keyboard work at once. Without
  // preventScroll the browser scrolls the clipped layer to the rail while it is still off screen.
  useEffect(() => { if (!pinned && railRef.current) railRef.current.focus({ preventScroll: true }); }, []);

  useEffect(() => {
    api.events().then((data) => setEvents(data.events)).catch(() => {});
  }, [version]);

  const counts = useMemo(() => {
    const tally = { all: events.length, prompts: 0, rendered: 0, build: 0, kept: 0 };
    for (const event of events) {
      if (BUILD_KINDS.includes(event.kind)) tally.build += 1;
      else if (event.kind in tally) tally[event.kind] += 1;
    }
    return tally;
  }, [events]);

  // Events arrive newest first, so a group heading is just where the day changes.
  const shown = events.filter((event) => inFilter(event, filter));
  const groups = [];
  for (const event of shown) {
    const day = dayOf(event.at);
    if (!groups.length || groups[groups.length - 1].day !== day) groups.push({ day, events: [] });
    groups[groups.length - 1].events.push(event);
  }

  return html`<aside class=${"rail " + (pinned ? "docked" : "overlay")} aria-label="recent activity"
      ref=${railRef} tabIndex="-1">
    <div class="rail-head">
      <span class="rail-title">activity</span>
      ${events.length > 0 && html`<span class="rail-count mono">${events.length}</span>`}
      <span class="grow"></span>
      <button class=${"icon-btn rail-pin" + (pinned ? " on" : "")} aria-pressed=${pinned}
        title=${pinned ? "unpin: show it only when opened" : "pin beside the page"}
        aria-label=${pinned ? "unpin activity" : "pin activity beside the page"} onClick=${onPin}>
        <${IconPin} size=${15} filled=${pinned} /></button>
      <button class="icon-btn" title="close activity" aria-label="close activity" onClick=${onClose}>
        <${IconX} size=${15} /></button>
    </div>
        ${events.length > 0 && html`<div class="rl-filter" role="group" aria-label="filter activity">
          ${FILTERS.map((f) => html`<button key=${f.id} class=${"rl-count" + (filter === f.id ? " on" : "")}
            aria-pressed=${filter === f.id} onClick=${() => setFilter(f.id)}>
            <span class=${"mono" + (f.id === "kept" ? " ok" : "")}>${counts[f.id]}</span>
            <span>${f.label}</span>
          </button>`)}
        </div>`}
        ${live && html`<${LiveCard} job=${live} cancel=${cancel} />`}
        ${events.length === 0
          ? html`<div class="rail-empty">
              <div class="rail-empty-title">nothing yet</div>
              <div>write prompts, render a batch or keep an image and each step lands here, newest first</div>
              <button class="rl-open" onClick=${() => onJump("prompts")}>start with prompts <${IconArrowRight} size=${11} /></button>
            </div>`
          : html`<div class="rail-list">
              ${shown.length === 0 && html`<div class="rail-empty">no ${FILTERS.find((f) => f.id === filter).label} yet</div>`}
              ${groups.map((group) => html`<section key=${group.day}>
                <div class="rl-day"><span>${group.day}</span><span class="rl-rule"></span></div>
                ${group.events.map((event, i) => {
                  const key = event.at + event.kind + i;
                  return html`<${Row} key=${key} event=${event}
                    last=${i === group.events.length - 1}
                    expanded=${expanded === key}
                    onToggle=${() => setExpanded(expanded === key ? null : key)}
                    onActivate=${activate} />`;
                })}
              </section>`)}
            </div>`}
        <div class="rail-foot">
          <${IconClock} size=${13} />
          <span>this session · kept items live in the library</span>
        </div>
    ${open && html`<${BatchView} event=${open} onClose=${() => setOpen(null)} />`}
  </aside>`;
}
