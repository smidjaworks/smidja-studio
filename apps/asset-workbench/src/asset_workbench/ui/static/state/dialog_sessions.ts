// The dialogs whose renders outlive them (make from canvas 2026-11-15, 4A): edit with a pipeline,
// change view, make moves, a cell's missing directions. One is opened from any place
// (`openDialog`), is drawn by the shell over whatever is shown (app/session_dialogs.tsx), and
// closes when it puts its renders on the line (`launchDialog`): the title bar's jobs pill then
// holds a strip for it, with one text button that opens it again where it had got.
//
// A session is what a dialog had reached with one thing (a picture, a catalog cell): how it was
// opened, where it was, and the renders it asked for. Once launched it is kept in the open
// project's preferences (`dialogs.index` names the slots, `dialogs.<slot>` holds one each), so a
// reload finds it again; its renders are found in the render line by their ids. Before that it
// lives here only, as it always did. A session too long for one preference (make moves with the
// text of every move written out) is kept as text in parts: `dialogs.<slot>` then says how many,
// and `dialogs.<slot>.<n>` holds each.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { ownPref, setPref } from "../lib/prefs.js";

// One image of a run, as the render line says it.
export type RunItem = { index: number; status: string; image_id?: string; seed?: number | null; error?: string };
// One render a session asked for: its id on the line, how many images it makes, and what it made
// (`made` null until it ends). `stopped`: it was stopped, or taken off the line, so `made` is not
// all it was asked for. `kept` marks one read back after a reload, which only the line settles.
export type SessionRun = {
  id: string | null;
  body?: unknown;
  label?: string;
  total: number;
  items: RunItem[];
  made: string[] | null;
  failed: string | null;
  stopped?: boolean;
  kept?: boolean;
};

export type DialogSession = {
  id: string; // `${kind}:${key}`; its runs' keys start with it
  kind: string;
  key: string;
  slot: string;
  props: unknown; // what the dialog is opened with, as JSON
  state: unknown; // where the dialog had got, its own shape
  runs: Record<string, SessionRun>;
  launched: boolean; // its renders are on the line: it has a strip and is kept
  told: boolean; // its done toast was shown
  dismissed: boolean; // its strip was dismissed
};

// What the jobs pill says of a kind's session: the strip's title and the button that opens it.
// `isReviewed`: what its renders make waits in assets for review (a variant, an edit), so its
// finished strip offers that review; a dialog whose renders are chosen in it (make moves) has none.
export type DialogWords = { title: (session: DialogSession) => string; reopen: (session: DialogSession) => string; isReviewed?: boolean };
export type OpenedDialog = { id: string; live: unknown };

const INDEX = "dialogs.index";
// A preference holds 8 KB as the server writes it: a session up to this is kept whole, a longer
// one as text in parts of this weight, and one past MAX_PARTS of them stays in memory only.
const MAX_KEPT = 7000;
const MAX_PARTS = 6;
// A session kept in parts: how many `dialogs.<slot>.<n>` hold its text.
type KeptParts = { parts: number };

const sessions = new Map<string, DialogSession>();
// The callbacks a place opened a session with: they outlive the dialog, not a reload.
const lives = new Map<string, unknown>();
// Runs of no session (a frame set's edit follows its own).
const loose = new Map<string, SessionRun>();
const words = new Map<string, DialogWords>();
const listeners = new Set<() => void>();
let opened: OpenedDialog | null = null;
// Whether the preferences held are the open project's: while another project's are being read,
// nothing is written (a change made in between is the old project's, and is dropped with it).
let isKeeping = true;

export function keepSessions(isOn: boolean): void {
  isKeeping = isOn;
}

const changed = (): void => { for (const hear of listeners) hear(); };
// Something drawn with the sessions changed elsewhere (a task, dialog_tasks.ts): draw again.
export const sessionsChanged = changed;
const newSlot = (): string => Math.random().toString(36).slice(2, 8).padEnd(6, "0");
export const sessionId = (kind: string, key: string): string => `${kind}:${key}`;

// A run as it is kept: without its body, its items only once it has ended.
function keptRun(run: SessionRun): SessionRun {
  const items = run.made === null ? [] : run.items.map(({ index, status, image_id, seed }) => ({ index, status, image_id, seed }));
  return { id: run.id, label: run.label, total: run.total, items, made: run.made, failed: run.failed, ...(run.stopped ? { stopped: true } : {}) };
}

// What a character weighs in a preference as the server writes it (JSON in ASCII): a quote or a
// backslash is escaped, a letter outside ASCII is written as its six-character code.
const weightOf = (char: string): number => (char > "~" || char < " " ? 6 : char === '"' || char === "\\" ? 2 : 1);

// `text` cut into parts a preference can hold each.
function partsOf(text: string): string[] {
  const parts: string[] = [];
  let start = 0;
  let weight = 0;
  for (let at = 0; at < text.length; at += 1) {
    weight += weightOf(text[at]);
    if (weight <= MAX_KEPT) continue;
    parts.push(text.slice(start, at));
    start = at;
    weight = weightOf(text[at]);
  }
  return [...parts, text.slice(start)];
}

const partsHeld = (slot: string): number => (ownPref<Partial<KeptParts>>(`dialogs.${slot}`)?.parts as number | undefined) || 0;

// The session's text under its slot: whole when it fits one preference, else in parts; `null`
// takes it out. Parts it no longer needs are forgotten.
function writeSlot(slot: string, text: string | null): void {
  const parts = text !== null && text.length > MAX_KEPT ? partsOf(text) : [];
  const held = partsHeld(slot);
  setPref(`dialogs.${slot}`, text === null ? null : parts.length ? { parts: parts.length } : JSON.parse(text));
  parts.forEach((part, at) => setPref(`dialogs.${slot}.${at}`, part));
  for (let at = parts.length; at < held; at += 1) setPref(`dialogs.${slot}.${at}`, null);
}

// A session as its preference holds it.
function keptText(session: DialogSession): string {
  const runs = Object.fromEntries(Object.entries(session.runs).map(([key, run]) => [key, keptRun(run)]));
  return JSON.stringify({ ...session, runs });
}

const fits = (text: string): boolean => text.length <= MAX_KEPT || partsOf(text).length <= MAX_PARTS;
// Whether the session can be kept over a reload: one too long stays in this page only, which
// what launches it says (dialog_watch.ts).
export const isKeepable = (session: DialogSession): boolean => fits(keptText(session));

// A launched session goes to the project's preferences; one forgotten, or too big, leaves them.
function keep(session: DialogSession): void {
  if (!isKeeping) return;
  const slots = new Set(ownPref<string[]>(INDEX) || []);
  const text = keptText(session);
  const isKept = session.launched && sessions.has(session.id) && fits(text);
  if (!isKept && !slots.has(session.slot)) return;
  writeSlot(session.slot, isKept ? text : null);
  if (isKept) slots.add(session.slot); else slots.delete(session.slot);
  setPref(INDEX, [...slots]);
}

// The session a slot holds, put together again when it was kept in parts; none when a part is lost.
function heldIn(slot: string): DialogSession | undefined {
  const held = ownPref<DialogSession | KeptParts>(`dialogs.${slot}`);
  if (!held || typeof held !== "object" || !("parts" in held)) return held as DialogSession | undefined;
  const parts = Array.from({ length: held.parts }, (_part, at) => ownPref<string>(`dialogs.${slot}.${at}`));
  if (!parts.every((part) => typeof part === "string")) return undefined;
  try {
    return JSON.parse(parts.join("")) as DialogSession;
  } catch (error) {
    return undefined; // a part of another save: the session is not brought back
  }
}

// The sessions the open project keeps, read after its preferences (a reload, another project).
export function loadSessions(): void {
  sessions.clear();
  lives.clear();
  opened = null;
  for (const slot of ownPref<string[]>(INDEX) || []) {
    const held = heldIn(slot);
    if (!held || typeof held !== "object" || !held.id) continue;
    const runs = Object.fromEntries(Object.entries(held.runs || {}).map(([key, run]) => [key, { ...run, kept: true }]));
    sessions.set(held.id, { ...held, slot, runs });
  }
  changed();
}

export function registerDialogWords(kind: string, kindWords: DialogWords): void {
  words.set(kind, kindWords);
}

export const wordsOf = (session: DialogSession): DialogWords | undefined => words.get(session.kind);
export const sessionOf = (id: string): DialogSession | undefined => sessions.get(id);

// Open the dialog of `kind` on `key` (a picture's, a cell's): the session it had, or a new one.
// `props` is what the dialog is drawn from (JSON); `live` the callbacks of the place that opens it.
export function openDialog(kind: string, key: string, props: unknown, live: unknown = null): void {
  const id = sessionId(kind, key);
  const session = sessions.get(id);
  if (!session) {
    sessions.set(id, { id, kind, key, slot: newSlot(), props, state: null, runs: {}, launched: false, told: false, dismissed: false });
  } else if (!session.launched) {
    sessions.set(id, { ...session, props });
  }
  if (live) lives.set(id, live);
  opened = { id, live: lives.get(id) ?? null };
  changed();
}

// The session a page keeps its own work in (a picture's moves, stages/assets/picture_moves.tsx):
// it is there to be read and changed like a dialog's, and nothing is opened.
export function holdSession(kind: string, key: string, props: unknown): string {
  const id = sessionId(kind, key);
  if (!sessions.has(id)) sessions.set(id, { id, kind, key, slot: newSlot(), props, state: null, runs: {}, launched: false, told: false, dismissed: false });
  return id;
}

// The sessions a page shows itself (a set redrawn in the editor): that page says what comes in, so
// no toast does. Answers how to stop.
const watched = new Set<string>();
export function watchSession(id: string): () => void {
  watched.add(id);
  return () => { watched.delete(id); };
}
export const isWatched = (id: string): boolean => watched.has(id);
// Whether a render is one of a watched session's.
export const isWatchedJob = (jobId: string): boolean =>
  [...watched].some((id) => Object.values(sessions.get(id)?.runs ?? {}).some((run) => run.id === jobId));

// A session opened again, from the jobs pill or a toast.
export function reopenDialog(id: string): void {
  if (!sessions.has(id)) return;
  opened = { id, live: lives.get(id) ?? null };
  changed();
}

export function closeDialog(): void {
  opened = null;
  changed();
}

type SessionChange = Partial<Pick<DialogSession, "state" | "launched" | "told" | "dismissed">>;

export function changeSession(id: string, change: SessionChange): void {
  const session = sessions.get(id);
  if (!session) return;
  const next = { ...session, ...change };
  sessions.set(id, next);
  keep(next);
  changed();
}

// The session's renders are on the line: it closes, and the jobs pill follows it from here.
export function launchDialog(id: string): void {
  changeSession(id, { launched: true, told: false, dismissed: false });
  if (opened?.id === id) closeDialog();
}

// The dialog's work is done (or thrown away): the session and its runs are forgotten.
export function forgetSession(id: string): void {
  const session = sessions.get(id);
  if (!session) return;
  sessions.delete(id);
  lives.delete(id);
  keep(session);
  if (opened?.id === id) opened = null;
  changed();
}

// The session a run's key belongs to: the one whose id the key starts with.
function ownerOf(runKey: string): DialogSession | undefined {
  let found: DialogSession | undefined;
  for (const session of sessions.values()) {
    if (runKey.startsWith(session.id + ":") && (!found || session.id.length > found.id.length)) found = session;
  }
  return found;
}

export function runOf(runKey: string): SessionRun | undefined {
  return ownerOf(runKey)?.runs[runKey] ?? loose.get(runKey);
}

// A run added, changed (`run` is then the one held, changed in place) or, with null, forgotten.
export function setRun(runKey: string, run: SessionRun | null): void {
  const session = ownerOf(runKey);
  if (!session) {
    if (run) loose.set(runKey, run); else loose.delete(runKey);
    changed();
    return;
  }
  const runs = { ...session.runs };
  if (run) runs[runKey] = run; else delete runs[runKey];
  const next = { ...session, runs };
  sessions.set(session.id, next);
  keep(next);
  changed();
}

export const allSessions = (): DialogSession[] => [...sessions.values()];

// Draws again whenever a session, a run or the open dialog changes.
export function useDialogSessions(): { sessions: DialogSession[]; opened: OpenedDialog | null } {
  const [, bump] = useState(0);
  useEffect(() => {
    const hear = (): void => bump((count: number) => count + 1);
    listeners.add(hear);
    return () => { listeners.delete(hear); };
  }, []);
  return { sessions: allSessions(), opened };
}

type StateChange<T> = Partial<T> | ((now: T) => Partial<T>);

// Where the dialog of session `id` had got, and a change to it that the session remembers.
export function useSessionState<T extends object>(id: string, fresh: () => T): { state: T; update: (change: StateChange<T>) => void } {
  useDialogSessions();
  const held = sessions.get(id)?.state as T | null | undefined;
  const [first] = useState(fresh);
  const state = held ?? first;
  const update = (change: StateChange<T>): void => {
    const now = (sessions.get(id)?.state as T | null | undefined) ?? first;
    changeSession(id, { state: { ...now, ...(typeof change === "function" ? change(now) : change) } });
  };
  return { state, update };
}
