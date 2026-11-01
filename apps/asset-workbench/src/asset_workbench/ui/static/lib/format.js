// @ts-check
"use strict";

// Small text and number helpers the pages share. Dates and times are written the way the
// page's language writes them (lib/i18n.js).

import { locale } from "./i18n.js";

// The last segment of a path, either slash style; the path itself if it has none, "" for none.
export function folderName(path) {
  const text = path == null ? "" : String(path);
  return text.split(/[\\/]/).filter(Boolean).pop() || text;
}

// "3 prompts", "1 prompt".
export function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

// "340 KB", "18 MB": a size on disk.
export function bytesText(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / 1024 / 1024).toFixed(bytes < 1e7 ? 1 : 0)} MB`;
}

export function clamp(value, lo, hi) {
  return Math.max(lo, Math.min(hi, value));
}

// The class attribute from the names that apply: `classes("tile", on && "on", className)` is
// "tile on" when `on`, with `className` after it when there is one.
/** @param {...(string | false | null | undefined)} names */
export const classes = (...names) => names.filter(Boolean).join(" ");

// How far along a job is, 0 to 100; 0 while its total is not known. The whole percent, capped.
/** @param {number | null | undefined} done @param {number | null | undefined} total */
export function percentOf(done, total) {
  if (total == null || !(total > 0)) return 0;
  return Math.min(100, Math.round((100 * (done || 0)) / total));
}

// A zero-padded counter, "01".
export function pad(n, width = 2) {
  return String(n).padStart(width, "0");
}

// "320×240", a picture's size; "" when either side is unknown.
export function sizeText(width, height) {
  return width && height ? `${width}×${height}` : "";
}

// "1:05" (with `cents`, "1:05.23"): a place in a clip or a track, given in seconds; "–:––"
// while it is not known.
export function playText(s, { cents = false } = {}) {
  if (!(s >= 0) || !Number.isFinite(s)) return "–:––";
  const whole = Math.floor(s);
  const text = `${Math.floor(whole / 60)}:${pad(whole % 60)}`;
  return cents ? `${text}.${pad(Math.floor((s - whole) * 100))}` : text;
}

// "1.2 s" or "340 ms", how long something took; "" for nothing measured.
export function msText(ms) {
  if (ms == null) return "";
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${ms} ms`;
}

const moment = (at) => {
  if (at == null || at === "") return null;
  const when = new Date(at);
  return Number.isNaN(when.getTime()) ? null : when;
};

// "Oct 23" (with `year`, "Oct 23, 2026"): the day of a moment; "" for none.
export function dayText(at, { year = false } = {}) {
  const when = moment(at);
  return when ? when.toLocaleDateString(locale, { month: "short", day: "numeric", ...(year ? { year: "numeric" } : {}) }) : "";
}

// The time of day of a moment, as the person's locale writes it ("14:05"); with `ms` always
// 24-hour, to the millisecond ("14:05:09.123"), for a log. "" for none.
export function timeText(at, { ms = false } = {}) {
  const when = moment(at);
  if (!when) return "";
  if (!ms) return when.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  return `${pad(when.getHours())}:${pad(when.getMinutes())}:${pad(when.getSeconds())}.${pad(when.getMilliseconds(), 3)}`;
}

// How long ago a moment was: "just now", "5 minutes ago", "3 hours ago", "2 days ago"; `short`
// for a tight column: "now", "5m", "3h", "2d". "" for none.
export function agoText(at, { short = false } = {}) {
  const when = moment(at);
  if (!when) return "";
  const secs = Math.max(0, Math.round((Date.now() - when.getTime()) / 1000));
  if (secs < 45) return short ? "now" : "just now";
  const mins = Math.max(1, Math.round(secs / 60));
  const hours = Math.round(mins / 60);
  const [n, unit] = mins < 60 ? [mins, "minute"] : hours < 24 ? [hours, "hour"] : [Math.round(hours / 24), "day"];
  return short ? `${n}${unit[0]}` : `${plural(n, unit)} ago`;
}
