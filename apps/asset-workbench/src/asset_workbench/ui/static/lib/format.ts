// Small text and number helpers the pages share. Dates and times are written the way the
// page's language writes them (lib/i18n.js).

import { locale, t } from "./i18n.js";

// A moment as the server or a Date gives it: an ISO string, a millisecond count, a Date.
type Moment = string | number | Date | null | undefined;

// The last segment of a path, either slash style; the path itself if it has none, "" for none.
export function folderName(path: unknown): string {
  const text = path == null ? "" : String(path);
  return text.split(/[\\/]/).filter(Boolean).pop() || text;
}

// A game as the page names it: the label it was given, else its folder's name.
export const gameName = (entry: { label?: string | null; path: string }): string => entry.label || folderName(entry.path);

// A stage's input folder as the set it is: a version folder (`versions/<set>/<n>`, ADR 0004) is
// its set and version, any other folder its own name.
export function setOfFolder(path: unknown): { name: string; version: number | null } {
  const parts = (path == null ? "" : String(path)).split(/[\\/]/).filter(Boolean);
  const [root, set, n] = parts.slice(-3);
  return root === "versions" && set && /^\d+$/.test(n || "") ? { name: set, version: Number(n) } : { name: folderName(path), version: null };
}

// The folder a stage reads, as a person says it: `fox-walk · v2` for a version, else its name.
export function folderLabel(path: unknown): string {
  const { name, version } = setOfFolder(path);
  return version === null ? name : `${name} · v${version}`;
}

// "340 KB", "18 MB": a size on disk.
export function bytesText(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / 1024 / 1024).toFixed(bytes < 1e7 ? 1 : 0)} MB`;
}

export function clamp(value: number, low: number, high: number): number {
  return Math.max(low, Math.min(high, value));
}

// A pipeline's file as the page names it, from its ref ("game:walk.json") or its file name: "walk".
export const pipelineFileName = (ref: string | null | undefined): string =>
  (String(ref || "").split(":").pop() ?? "").replace(/\.json$/, "");

// The class attribute from the names that apply: `classes("tile", on && "on", className)` is
// "tile on" when `on`, with `className` after it when there is one.
export const classes = (...names: (string | false | null | undefined)[]): string => names.filter(Boolean).join(" ");

// The parts that are there, one line: `joined(size, isNew && t("new"))` is "320×240 · new".
export const joined = (...parts: (string | 0 | false | null | undefined)[]): string => parts.filter(Boolean).join(" · ");

// A text at most `max` characters long, the … of a cut one among them.
export const cutText = (text: string, max: number): string => (text.length > max ? text.slice(0, max - 1) + "…" : text);

// The words typed into a filter, lowercased: a row fits when it holds every one.
export const queryWords = (query: string): string[] => query.toLowerCase().split(/\s+/).filter(Boolean);

// A count on a badge, which has room for one digit: "7", "9+".
const BADGE_MOST = 9;
export const badgeText = (count: number): string => (count > BADGE_MOST ? `${BADGE_MOST}+` : String(count));

// How far along a job is, 0 to 100; 0 while its total is not known. The whole percent, capped.
export function percentOf(done: number | null | undefined, total: number | null | undefined): number {
  if (total == null || !(total > 0)) return 0;
  return Math.min(100, Math.round((100 * (done || 0)) / total));
}

// A zero-padded counter, "01".
export function pad(count: number | string, width = 2): string {
  return String(count).padStart(width, "0");
}

// "320×240", a picture's size; "" when either side is unknown.
export function sizeText(width: number | null | undefined, height: number | null | undefined): string {
  return width && height ? `${width}×${height}` : "";
}

// "1:05" (with `cents`, "1:05.23"): a place in a clip, given in seconds; "–:––" while it is not
// known. A track's is `trackText`.
export function playText(seconds: number | null | undefined, { cents = false }: { cents?: boolean } = {}): string {
  if (seconds == null || !(seconds >= 0) || !Number.isFinite(seconds)) return "–:––";
  const whole = Math.floor(seconds);
  const text = `${Math.floor(whole / 60)}:${pad(whole % 60)}`;
  return cents ? `${text}.${pad(Math.floor((seconds - whole) * 100))}` : text;
}

// The length from which a track is said as a clock: what would round to "10.0 s" is there already.
const CLOCK_FROM = 9.95;

// A track's length, or a place in one `length` long: "0.4 s" while the track is under ten seconds, where a
// clock would say 0:00 of a step or a blow; from there up "1:05".
export function trackText(seconds: number | null | undefined, length: number | null | undefined = seconds): string {
  if (seconds != null && length && length < CLOCK_FROM) return t("{n} s", { n: seconds.toFixed(1) });
  return playText(seconds != null && seconds >= CLOCK_FROM ? Math.max(seconds, 10) : seconds);
}

// "1.2 s" or "340 ms", how long something took; "" for nothing measured.
export function msText(ms: number | null | undefined): string {
  if (ms == null) return "";
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${ms} ms`;
}

// "40 s", "14 min", "2 h": about how long something takes or took, rounded to its unit.
export function durationText(seconds: number): string {
  if (seconds < 90) return t("{n} s", { n: Math.max(1, Math.round(seconds)) });
  const minutes = Math.round(seconds / 60);
  return minutes < 90 ? t("{n} min", { n: minutes }) : t("{n} h", { n: Math.round(minutes / 60) });
}

// A count in a tight column: "980", "1.2k", "34k", "2.1M".
export function countText(count: number): string {
  if (count >= 1e6) return `${(count / 1e6).toFixed(1)}M`;
  if (count >= 1e4) return `${Math.round(count / 1e3)}k`;
  return count >= 1e3 ? `${(count / 1e3).toFixed(1)}k` : String(count);
}

// About what something cost: "$0.004", or "–" when nothing in it had a price.
export function costText(cost: number | null | undefined): string {
  if (!cost) return "–";
  return "$" + (cost < 0.001 ? cost.toFixed(4) : cost.toFixed(3));
}

const dateOf = (at: Moment): Date | null => {
  if (at == null || at === "") return null;
  const when = new Date(at);
  return Number.isNaN(when.getTime()) ? null : when;
};

// "Oct 23" (with `year`, "Oct 23, 2026"): the day of a moment; "" for none.
export function dayText(at: Moment, { year = false }: { year?: boolean } = {}): string {
  const when = dateOf(at);
  if (!when) return "";
  return when.toLocaleDateString(locale, { month: "short", day: "numeric", ...(year ? { year: "numeric" } : {}) });
}

// The time of day of a moment, as the person's locale writes it ("14:05"); with `ms` always
// 24-hour, to the millisecond ("14:05:09.123"), for a log. "" for none.
export function timeText(at: Moment, { ms = false }: { ms?: boolean } = {}): string {
  const when = dateOf(at);
  if (!when) return "";
  if (!ms) return when.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  return `${pad(when.getHours())}:${pad(when.getMinutes())}:${pad(when.getSeconds())}.${pad(when.getMilliseconds(), 3)}`;
}

// When a moment was, to the minute: "today 14:03", else its day and time ("Oct 23 14:03").
export function whenText(at: Moment): string {
  const when = dateOf(at);
  if (!when) return "";
  const day = when.toDateString() === new Date().toDateString() ? t("today") : dayText(at);
  return `${day} ${timeText(at)}`;
}

export const DAY_MS = 24 * 60 * 60 * 1000;

// How long ago a moment was: "just now", "5 minutes ago", "3 hours ago", "2 days ago"; `short`
// for a tight column: "now", "5m", "3h", "2d". "" for none.
export function agoText(at: Moment, { short = false }: { short?: boolean } = {}): string {
  const when = dateOf(at);
  if (!when) return "";
  const seconds = Math.max(0, Math.round((Date.now() - when.getTime()) / 1000));
  if (seconds < 45) return short ? t("now") : t("just now");
  const minutes = Math.max(1, Math.round(seconds / 60));
  const hours = Math.round(minutes / 60);
  const [count, unit]: [number, "minute" | "hour" | "day"] = minutes < 60 ? [minutes, "minute"] : hours < 24 ? [hours, "hour"] : [Math.round(hours / 24), "day"];
  // The language writes "3 days ago" its own way; English stays "3 days ago".
  return short ? `${count}${unit[0]}` : new Intl.RelativeTimeFormat(locale ?? "en", { numeric: "always" }).format(-count, unit);
}
