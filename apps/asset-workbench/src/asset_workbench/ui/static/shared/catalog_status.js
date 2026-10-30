"use strict";

// How the catalog says a status, who something belongs to, and how much of it is done: one word with a
// mark in front, a round mark with initials, a ring. Every view that shows one uses these, so a status
// looks the same in the matrix, a drawer and the gap list. The colour is never the only signal: each
// status also has its word, and planned and in progress have their own shape of mark.

import { html } from "../lib/html.js";
import { IconStar } from "../ui/icons.js";
import { Thumb } from "./thumb.js";
import { clamp } from "../lib/format.js";

// Lowest first, as the server orders them: a cell shows the lowest among its directions.
export const STATUSES = [
  { id: "missing", label: "missing", cls: "missing" },
  { id: "planned", label: "planned", cls: "planned" },
  { id: "in_progress", label: "in progress", cls: "wip" },
  { id: "needs_review", label: "review", cls: "review" },
  { id: "approved", label: "approved", cls: "done" },
];

// A character's role, and the types a background layer may be.
export const ROLES = ["player", "npc", "enemy", "boss", "other"];
export const LAYER_TYPES = ["parallax", "scene", "tileset", "skybox", "overlay"];

export const PRIORITIES = [{ id: "must", label: "must" }, { id: "nice", label: "nice" }];

export const STATUS_OPTIONS = STATUSES.map((s) => ({ value: s.id, label: s.label }));

export const statusMeta = (id) => STATUSES.find((s) => s.id === id) || STATUSES[0];

export const directionLabel = (name) => (name ? name.replace(/_/g, " ") : "");

// A status as a word with its mark; `none` draws a requirement that does not apply.
export function StatusTag({ status, none = false, title }) {
  if (none) return html`<span class="st none" title=${title}>-</span>`;
  const meta = statusMeta(status);
  return html`<span class=${"st " + meta.cls} title=${title}>${meta.label}</span>`;
}

// One square per direction, coloured by that direction's status. A single-direction cell still draws
// its one square, so every cell is the same height.
export function DirectionSquares({ slots }) {
  return html`<span class="sq" aria-hidden="true">
    ${slots.map((slot, i) => html`<i key=${slot.direction || i} class=${statusMeta(slot.status).cls}
      title=${(directionLabel(slot.direction) || "single direction") + ": " + statusMeta(slot.status).label}></i>`)}
  </span>`;
}

// How far a linked frame set got through the build half (the server reads it from the disk and
// the library: `source.stages`). `step` is the stage of the workbench that does the next one.
export const STAGES = [
  { id: "frames", label: "frames", step: null },
  { id: "picked", label: "picked", step: "pick" },
  { id: "cutout", label: "cutout", step: "edit" },
  { id: "sheet", label: "sheet", step: "pack" },
  { id: "animation", label: "anim", step: "animate" },
];

// The stages of the slots a cell is made of: a stage counts as reached when every linked slot has it,
// and `null` when none of them is linked to a frame set (nothing to read).
export function stagesOf(slots) {
  const linked = slots.map((s) => s.source && s.source.stages).filter(Boolean);
  if (linked.length === 0) return null;
  return Object.fromEntries(STAGES.map((st) => [st.id, linked.every((l) => l[st.id])]));
}

// The first stage not reached, after the frames the set is made of; null when all are, or when
// there are no frames to go on from.
export function nextStage(stages) {
  if (!stages || !stages.frames) return null;
  return STAGES.find((st) => !stages[st.id]) || null;
}

// Five small marks, one per stage, in order. Green is reached, the next one is outlined, the rest empty.
export function StagePips({ stages }) {
  const next = nextStage(stages);
  const reached = stages ? STAGES.filter((st) => stages[st.id]).map((st) => st.label) : [];
  return html`<span class="stage-pips" role="img"
    aria-label=${stages ? `stages reached: ${reached.join(", ") || "none"}` : "not linked to a frame set"}
    title=${stages ? `reached: ${reached.join(", ") || "none"}${next ? ` · next: ${next.label}` : ""}` : "no frame set linked"}>
    ${STAGES.map((st) => html`<i key=${st.id}
      class=${stages ? (stages[st.id] ? "done" : next && next.id === st.id ? "next" : "") : "off"}></i>`)}
  </span>`;
}

// A quest's steps as pips (story canvas 2026-10-29, 1D): one per step, filled when done, half
// when begun. The same shape as StagePips, so a row's progress reads the same in the story and the
// catalog; `label` says it in words for a screen reader.
export function StepPips({ states, label }) {
  if (!states.length) return null;
  return html`<span class="stage-pips steps" role="img" aria-label=${label} title=${label}>
    ${states.map((state, i) => html`<i key=${i} class=${state === "done" ? "done" : state === "begun" ? "half" : ""}></i>`)}
  </span>`;
}

// The round mark of a character, area or asset: its initials on one of six identity colours, chosen
// from the name so it never changes. A linked portrait replaces it.
const IDENTITIES = 6;

function identity(name) {
  let sum = 0;
  for (const ch of String(name)) sum = (sum * 31 + ch.charCodeAt(0)) % 997;
  return sum % IDENTITIES;
}

export function initials(name) {
  const words = String(name).split(/[\s-]+/).filter(Boolean);
  return ((words[0] || "?")[0] + (words.length > 1 ? words[1][0] : "")).toUpperCase();
}

// `src` is a linked portrait's thumbnail and replaces the initials; `starred` adds the small star
// that says the picture is starred in the library.
export function Avatar({ name, size = "m", src = "", starred = false }) {
  if (!src) return html`<span class=${`av av-${identity(name)} ${size}`} aria-hidden="true">${initials(name)}</span>`;
  return html`<span class="avw" aria-hidden="true"><span class=${`av ph ${size}`}><${Thumb} src=${src} fallback=${initials(name)} /></span>
    ${starred && html`<span class="mini"><${IconStar} size="xs" filled=${true} /></span>`}</span>`;
}

// How much of a row is approved, as a ring.
export function Ring({ percent, label }) {
  return html`<span class="ring" style=${`--p:${clamp(percent, 0, 100)}`} role="img"
    aria-label=${label || `${percent}% approved`}></span>`;
}
