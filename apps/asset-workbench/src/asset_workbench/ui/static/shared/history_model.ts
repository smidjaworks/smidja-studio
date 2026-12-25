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

// A link's role as the server records it (the lineage's own words: build_flow.py, studio.py,
// sprite-workbench's operations.py). A role it does not know, as a workflow's own "start frame",
// is said as it is.
const BACKWARD: Record<string, string> = {
  "made from": w("made from"),
  "kept from": w("kept from"),
  "frames of": w("frames of"),
  "packed from": w("packed from"),
  "animated from": w("animated from"),
  "composed from": w("composed from"),
  "mirrored from": w("mirrored from"),
  "layered from": w("layered from"),
  "copied from": w("copied from"),
  "edited from": w("edited from"),
  "before the edit": w("before the edit"),
  "background removed from": w("background removed from"),
  "resized from": w("resized from"),
  "normalised from": w("normalised from"),
  "cropped from": w("cropped from"),
  "redrawn from": w("redrawn from"),
  "placed from": w("placed from"),
  "warped from": w("warped from"),
  "sequenced from": w("sequenced from"),
  "recoloured from": w("recoloured from"),
  "more like": w("more like"),
};

const backward = (role: string): string => (BACKWARD[role] ? tw(BACKWARD[role]) : role);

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
const FORWARD: Record<string, string> = {
  "kept from": w("kept as"),
  "frames of": w("frames in"),
  "packed from": w("packed into"),
  "animated from": w("animated into"),
  "composed from": w("composed into"),
  "mirrored from": w("mirrored into"),
  "background removed from": w("background removed into"),
  "resized from": w("resized into"),
  "normalised from": w("normalised into"),
  "redrawn from": w("redrawn into"),
  "recoloured from": w("recoloured into"),
  "more like": w("rendered again as"),
};

export function forward(role: string): string {
  return FORWARD[role] ? tw(FORWARD[role]) : t("{role} of", { role: role || t("used") });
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
