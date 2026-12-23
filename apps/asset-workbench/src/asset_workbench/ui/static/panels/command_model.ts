// What the ctrl+K palette (command.tsx) lists, worked out from what it holds: the hits the
// server found, what the page offers now, what was opened before (`command.recent`), and the
// hit whose actions Tab opened. Pure, so the palette's hook only gathers and the rows are said
// once.

import { rank } from "../lib/commands.js";
import type { OfferedCommand } from "../lib/commands.js";
import { keyOf } from "../lib/keymap.js";
import { pref, setPref } from "../lib/prefs.js";
import { t, tw } from "../lib/i18n.js";

// A hit as the palette opens it: what the server found, with the words typed to find it.
export type Hit = Schema<"SearchHit"> & { q?: string };
// What the palette remembers of a hit or a command it opened.
type RecentCommand = Pick<OfferedCommand, "id" | "group" | "label">;
export type RecentEntry = { key: string; hit?: Hit; command?: RecentCommand };

// One row of the list: its section, its words, the hit Tab can open on, the key that runs it.
export type PaletteRow = { key: string; section: string; label: string; detail?: string; hit?: Hit; chord?: string | null; experimental?: boolean; go: () => void };
export type PaletteSection = { name: string; rows: PaletteRow[] };

const RECENT_PREF = "command.recent";
const RECENT_MAX = 8;
// The build steps a frame set opens on, for Tab on a set or a project.
const STEPS = [["pick", "pick"], ["edit", "edit"], ["pack", "sheet"], ["compose", "scene"]];

export const hitKey = (hit: Hit): string => `${hit.kind}:${hit.project || ""}:${hit.id}`;
export const commandKey = (command: RecentCommand): string => `do:${command.group}:${command.id}`;

// A command that names a keymap action ("board.fit") shows that action's key, as bound now.
function chordOfCommand(command: OfferedCommand): string | null {
  if (!command.key) return null;
  const dot = command.key.lastIndexOf(".");
  return keyOf(command.key.slice(0, dot), command.key.slice(dot + 1)) || null;
}

export function recentNow(): RecentEntry[] {
  const kept = pref<unknown>(RECENT_PREF, []);
  // What the preference holds is what remember() wrote there.
  return Array.isArray(kept) ? (kept as RecentEntry[]) : [];
}

export function remember(entry: RecentEntry): void {
  const rest = recentNow().filter((kept) => kept.key !== entry.key);
  setPref(RECENT_PREF, [entry, ...rest].slice(0, RECENT_MAX), { scope: "global" });
}

type HitAction = { id: string; label: string; step?: string };

// What Tab offers on a hit: where it can be opened.
function actionsOn(hit: Hit): HitAction[] {
  if (hit.kind === "frameset" || hit.kind === "project") {
    return STEPS.map(([step, name]) => ({ id: step, label: t("open in {step}", { step: tw(name) }), step }));
  }
  return [{ id: "open", label: t("open") }];
}

// What the palette goes to and runs, for the rows' `go`.
export type PaletteGo = { openHit: (hit: Hit, step?: string) => void; runCommand: (command: OfferedCommand) => void };

// The rows while Tab is open on a hit: where it can be opened.
function actionRows(on: Hit, { openHit }: PaletteGo): PaletteRow[] {
  return actionsOn(on).map((action) => ({
    key: action.id, section: t("on {name}", { name: on.label }), label: action.label, detail: on.detail, go: () => openHit(on, action.step),
  }));
}

// What was opened before, while nothing is typed: hits (unless only actions are asked) and the
// commands still offered.
function recentRows(recent: RecentEntry[], commands: OfferedCommand[], isActionsOnly: boolean, { openHit, runCommand }: PaletteGo): PaletteRow[] {
  const live = new Map(commands.map((command) => [commandKey(command), command]));
  const rows: PaletteRow[] = [];
  for (const entry of recent) {
    const hit = entry.hit;
    if (hit && !isActionsOnly) rows.push({ key: entry.key, section: t("recent"), label: hit.label, detail: hit.detail, hit, go: () => openHit(hit) });
    const command = entry.command && live.get(entry.key);
    if (command) rows.push({ key: entry.key, section: t("recent"), label: command.label, detail: command.detail || command.group, experimental: command.experimental, go: () => runCommand(command) });
  }
  return rows;
}

// The commands that fit the words, best first; with no words, those not already recent.
function commandRows(commands: OfferedCommand[], needle: string, recentKeys: ReadonlySet<string>, { runCommand }: PaletteGo): PaletteRow[] {
  return commands
    .map((command) => ({ command, score: rank(command.label, needle) }))
    .filter(({ command, score }) => score !== null && !(needle === "" && recentKeys.has(commandKey(command))))
    .sort((a, b) => (needle ? (a.score ?? 0) - (b.score ?? 0) : 0))
    .map(({ command }) => ({
      key: commandKey(command), section: command.group, label: command.label, detail: command.detail,
      chord: chordOfCommand(command), experimental: command.experimental, go: () => runCommand(command),
    }));
}

export type RowsOptions = {
  on: Hit | null;
  hits: Hit[];
  commands: OfferedCommand[];
  recent: RecentEntry[];
  needle: string;
  isActionsOnly: boolean;
  // What was typed is a file's path: the hits are what made it, the nearest first.
  isFile: boolean;
};

// The rows, in order: recent, the server's hits (those opened before first), then the commands.
export function paletteRows({ on, hits, commands, recent, needle, isActionsOnly, isFile }: RowsOptions, go: PaletteGo): PaletteRow[] {
  if (on) return actionRows(on, go);
  const recentKeys = new Set(recent.map((entry) => entry.key));
  const ordered = isFile ? hits : [...hits].sort((a, b) => Number(recentKeys.has(hitKey(b))) - Number(recentKeys.has(hitKey(a))));
  return [
    ...(needle ? [] : recentRows(recent, commands, isActionsOnly, go)),
    ...ordered.map((hit) => ({ key: hitKey(hit), section: isFile ? t("made this file") : t("go to"), label: hit.label, detail: hit.detail, hit, go: () => go.openHit(hit) })),
    ...commandRows(commands, needle, recentKeys, go),
  ];
}

// A section's rows together, in the order the sections first appear.
export function sectionsOf(rows: PaletteRow[]): PaletteSection[] {
  const sections: PaletteSection[] = [];
  for (const row of rows) {
    let section = sections.find((each) => each.name === row.section);
    if (!section) sections.push((section = { name: row.section, rows: [] }));
    section.rows.push(row);
  }
  return sections;
}
