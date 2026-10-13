"use strict";

// How the catalog says a status: one word and one colour, shared by every view that shows one.
// The colour is never the only signal: each status also has its word, and a mark in front.

import { html } from "../lib/html.js";

// Lowest first, as the server orders them: a cell shows the lowest among its directions.
export const STATUSES = [
  { id: "missing", label: "missing", cls: "missing" },
  { id: "planned", label: "planned", cls: "planned" },
  { id: "in_progress", label: "in progress", cls: "wip" },
  { id: "needs_review", label: "review", cls: "review" },
  { id: "approved", label: "approved", cls: "done" },
];

export const PRIORITIES = [{ id: "must", label: "must" }, { id: "nice", label: "nice" }];

export const STATUS_OPTIONS = STATUSES.map((s) => ({ value: s.id, label: s.label }));

export const statusMeta = (id) => STATUSES.find((s) => s.id === id) || STATUSES[0];

export const directionLabel = (name) => (name ? name.replace(/_/g, " ") : "");

// A status as a tag; `none` draws a requirement that does not apply ("not required").
export function StatusTag({ status, none = false, title, full = false }) {
  if (none) return html`<span class="st none" title=${title}>not required</span>`;
  const meta = statusMeta(status);
  return html`<span class=${"st " + meta.cls + (full ? " full" : "")} title=${title}>${meta.label}</span>`;
}

// One small square per direction, coloured by that direction's status.
export function DirectionDots({ slots }) {
  return html`<span class="dir" aria-hidden="true">
    ${slots.map((slot) => html`<i key=${slot.direction} class=${statusMeta(slot.status).cls} title=${directionLabel(slot.direction) + ": " + statusMeta(slot.status).label}></i>`)}
  </span>`;
}
