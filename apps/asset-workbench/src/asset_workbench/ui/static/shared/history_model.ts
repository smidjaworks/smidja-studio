// What an item's history says, in words (shared/history.tsx draws it): the chain back from an
// item, what was made from it grouped by how it was used, and how a step, a role and a count of
// things read. Pure, so the panel and a test read it the same.

import { sourceOf } from "./sources.js";
import { DAY_MS, agoText, dayText, pipelineFileName } from "../lib/format.js";
import { t, tn, tw, w } from "../lib/i18n.js";

export type HistoryNode = Schema<"ItemHistoryNode">;
export type HistoryLink = Schema<"ItemHistoryLink">;

// What a node is, in a word or two: a still, a clip, a frame set, a sheet in the library.
export function kindWord(node: HistoryNode): string {
  return sourceOf(node).word(node);
}

export const nameOf = (node: HistoryNode): string => sourceOf(node).name(node);

// A link's role as the server records it, read back from the item ("packed from") and forward from
// what it was made of ("packed into"). Written by studio.py, services/saves.py, the areas under
// features/ and sprite-workbench's operations.py; tests/ui/test_history_roles.py holds that each has
// its row. A role with none is a workflow's own ("start frame"), said as it is.
const ROLES: Record<string, { back: string; forward: string }> = {
  "made from": { back: w("made from"), forward: w("made into") },
  "kept from": { back: w("kept from"), forward: w("kept as") },
  "frames of": { back: w("frames of"), forward: w("frames in") },
  "packed from": { back: w("packed from"), forward: w("packed into") },
  "animated from": { back: w("animated from"), forward: w("animated into") },
  "composed from": { back: w("composed from"), forward: w("composed into") },
  "mirrored from": { back: w("mirrored from"), forward: w("mirrored into") },
  "layered from": { back: w("layered from"), forward: w("layered into") },
  "copied from": { back: w("copied from"), forward: w("copied as") },
  "edited from": { back: w("edited from"), forward: w("edited into") },
  "before the edit": { back: w("before the edit"), forward: w("after the edit") },
  "background removed from": { back: w("background removed from"), forward: w("background removed into") },
  "resized from": { back: w("resized from"), forward: w("resized into") },
  "normalised from": { back: w("normalised from"), forward: w("normalised into") },
  "cropped from": { back: w("cropped from"), forward: w("cropped into") },
  "redrawn from": { back: w("redrawn from"), forward: w("redrawn into") },
  "placed from": { back: w("placed from"), forward: w("placed into") },
  "warped from": { back: w("warped from"), forward: w("warped into") },
  "sequenced from": { back: w("sequenced from"), forward: w("sequenced into") },
  "cleaned from": { back: w("cleaned from"), forward: w("cleaned into") },
  "recoloured from": { back: w("recoloured from"), forward: w("recoloured into") },
  "more like": { back: w("more like"), forward: w("rendered again as") },
};

const backward = (role: string): string => (ROLES[role] ? tw(ROLES[role].back) : role);

// How a step was used, as the rail says it: "start frame", "8 frames of", "packed from · picked, cut out".
export function roleWords(link: HistoryLink): string {
  const role = link.role || link.op || "made from";
  const counted = link.count && role === "frames of" ? tn(link.count, "{n} frame of", "{n} frames of") : backward(role);
  return link.detail ? `${counted} · ${link.detail}` : counted;
}


// Within a day, how long ago; older, the day.
export function when(iso: string | undefined): string {
  const at = Date.parse(iso ?? "");
  return Number.isNaN(at) || Date.now() - at < DAY_MS ? agoText(iso) : dayText(iso);
}

// The line under a step: its pipeline, its seed, and where it is kept when not here.
export function metaLine(node: HistoryNode): string {
  const bits: string[] = [];
  if (node.workflow) bits.push(pipelineFileName(node.workflow));
  if (node.seed != null) bits.push(t("seed {seed}", { seed: node.seed }));
  const home = sourceOf(node).home;
  if (home) bits.push(tw(home));
  else if (!node.here && node.project_name) bits.push(t("in {project}", { project: node.project_name }));
  return bits.join(" · ");
}

// Drawn with tw().
export const STATE_WORDS: Record<string, string> = { gone: w("gone · from its snapshot"), "on disk": w("no longer held · file on disk") };

// The chain back from `item`: each level is the links to its parents; the walk goes on
// through the first, the others standing beside it.
export function chainOf(item: HistoryNode): { levels: HistoryLink[][]; root: HistoryNode } {
  const levels: HistoryLink[][] = [];
  let node = item;
  while (node && node.parents && node.parents.length) {
    levels.push(node.parents);
    node = node.parents[0].node;
  }
  return { levels, root: node };
}

export type MadeGroup = { key: string; role: string; links: HistoryLink[] };

// What was made from an item, by how it was used and what it is: "start frame of 8 clips".
export function groupsOf(links: ReadonlyArray<HistoryLink>): MadeGroup[] {
  const groups = new Map<string, MadeGroup>();
  for (const link of links) {
    const key = `${link.role}|${kindWord(link.node)}|${link.node.kind}`;
    if (!groups.has(key)) groups.set(key, { key, role: link.role, links: [] });
    groups.get(key)?.links.push(link);
  }
  return [...groups.values()];
}

// A link's role read from the parent's side: the still was the "start frame of" a clip,
// the render was "kept as" a library still, the set was "packed into" a sheet.
export function forward(role: string): string {
  return ROLES[role] ? tw(ROLES[role].forward) : t("{role} of", { role: role || t("used") });
}

const COUNTED: Record<string, (count: number) => string> = {
  "frame set": (count) => tn(count, "{n} frame set", "{n} frame sets"),
  still: (count) => tn(count, "{n} still", "{n} stills"),
  clip: (count) => tn(count, "{n} clip", "{n} clips"),
  track: (count) => tn(count, "{n} track", "{n} tracks"),
  sheet: (count) => tn(count, "{n} sheet", "{n} sheets"),
  animation: (count) => tn(count, "{n} animation", "{n} animations"),
  render: (count) => tn(count, "{n} render", "{n} renders"),
  "board picture": (count) => tn(count, "{n} board picture", "{n} board pictures"),
};

// `count` things like `node`, as a group's heading names them: "3 clips in the assets".
export function countedKinds(node: HistoryNode, count: number): string {
  const word = kindWord(node);
  const said = COUNTED[word] ? COUNTED[word](count) : `${count} ${word}`;
  const home = sourceOf(node).home;
  return home ? t("{things} in the {home}", { things: said, home: tw(home) }) : said;
}

export function countMade(item: HistoryNode): number {
  return (item.children || []).length;
}
