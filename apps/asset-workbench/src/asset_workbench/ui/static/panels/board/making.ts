// What a make reads from the board (idea board canvas 2026-10-25, M), with nothing drawn: the scope
// a group or a selection is (its things, and the things it is kept on), the parts the writer can
// read of it (the notes' text, the pictures to describe, the swatches' colours and their names,
// the firm relations; a loose one is a "reminds me of" and is left out), and the idea the writer
// is given. The dialog is prompts_dialog.tsx; what talks to the server is make.tsx. The chat's
// chips name a thing as these do (chat.tsx).

import { joined } from "../../lib/format.js";
import { titleOf } from "../../lib/markdown.js";
import { membersOf, ownName } from "./model.js";
import type { BoardDoc, BoardItem, NoteItem, PictureItem } from "./model.js";
import { isContainer, kindFor, nameOf, reading } from "./kinds.js";
import type { CastRead } from "./cast.js";
import { tn } from "../../lib/i18n.js";

export const MAX_PALETTE = 16;

// What a make acts on: a group's things (and the things of the groups inside it), or the things
// selected (a selected group counts as its things). `owners` are what the made link is kept on.
export type Scope = { things: BoardItem[]; group: BoardItem | null; owners: BoardItem[] };

// Everything inside a group: its members, and the members of the groups inside it, all the way
// down (the groups too). The recipes place counts what its board step reads with it.
export function insideOf(items: ReadonlyArray<BoardItem>, groupId: string, seen = new Set<string>()): BoardItem[] {
  if (seen.has(groupId)) return [];
  seen.add(groupId);
  return membersOf(items, groupId).flatMap((it) => (isContainer(it) ? [it, ...insideOf(items, it.id, seen)] : [it]));
}

export function scopeOf(items: ReadonlyArray<BoardItem>, ids: ReadonlySet<string>): Scope {
  const picked = items.filter((it) => ids.has(it.id));
  const things = new Map<string, BoardItem>();
  for (const it of picked) {
    for (const thing of isContainer(it) ? insideOf(items, it.id).filter((inner) => !isContainer(inner)) : [it]) things.set(thing.id, thing);
  }
  const group = picked.length === 1 && isContainer(picked[0]) ? picked[0] : null;
  return { things: [...things.values()], group, owners: picked };
}

// The scope's name: its group's, or its one owner's (a picture's), else "".
export const scopeName = (scope: Scope): string =>
  (scope.group && ownName(scope.group)) || (scope.owners.length === 1 ? nameOf(scope.owners[0]) : "");

export type Parts = {
  pictures: PictureItem[];
  notes: NoteItem[];
  colours: string[];
  colourNames: Record<string, string>;
  relations: string[];
  loose: NoteItem[];
};

// A colour's name, where a swatch gives it one: the writer reads "coat #c84b2c".
function colourNamesOf(things: ReadonlyArray<BoardItem>, cast: CastRead | null): Record<string, string> {
  const names: Record<string, string> = {};
  for (const swatch of reading(things, "colours", cast)) {
    swatch.colours.forEach((colour, i) => { if (swatch.names?.[i] && !names[colour]) names[colour] = swatch.names[i]; });
  }
  return names;
}

// The firm relations that touch the scope, each as the writer reads it.
function relationsOf(doc: BoardDoc, ids: ReadonlySet<string>): string[] {
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  return doc.edges.filter((e) => !e.loose && (ids.has(e.from) || ids.has(e.to)) && byId.get(e.from) && byId.get(e.to))
    .map((e) => `${nameOf(byId.get(e.from))} — ${e.label || "related to"} → ${nameOf(byId.get(e.to))}`
      + (e.note?.trim() ? `: ${e.note.trim().replace(/\s+/g, " ")}` : ""));
}

// The scope's parts the writer can read; a character's card is read from the board's catalog `cast`.
export function partsOf(doc: BoardDoc, scope: Scope, cast: CastRead | null): Parts {
  const things = scope.things;
  const ids = new Set(things.map((thing) => thing.id));
  return {
    pictures: reading(things, "pictures", cast),
    notes: reading(things, "notes", cast).filter((note) => note.text.trim()),
    colours: [...new Set(reading(things, "colours", cast).flatMap((swatch) => swatch.colours))].slice(0, MAX_PALETTE),
    colourNames: colourNamesOf(things, cast),
    relations: relationsOf(doc, ids),
    // A group's make may also read the notes of no group: the board's loose thoughts about the game.
    loose: scope.group ? reading(doc.items, "notes", cast).filter((it) => !it.group && it.text.trim() && !ids.has(it.id)) : [],
  };
}

// The palette of a scope: its swatches' colours.
export const paletteOf = (doc: BoardDoc, scope: Scope, cast: CastRead | null): string[] => partsOf(doc, scope, cast).colours;

// A scope's swatches' colours as "save as palette…" keeps them: every one, each once, with the
// name a swatch gave it.
export function namedColoursOf(scope: Scope, cast: CastRead | null): { hex: string; name?: string }[] {
  const names = colourNamesOf(scope.things, cast);
  const hexes = [...new Set(reading(scope.things, "colours", cast).flatMap((swatch) => swatch.colours))];
  return hexes.map((hex) => (names[hex] ? { hex, name: names[hex] } : { hex }));
}

export type Idea = {
  name: string;
  notes: ReadonlyArray<NoteItem>;
  described: ReadonlyArray<[string, string]>;
  relations: ReadonlyArray<string>;
  colours: ReadonlyArray<string>;
  colourNames?: Record<string, string>;
};

// What the writer is given: the scope's name, its notes, the pictures as described, the relations and
// the colours, each as a short section.
export function ideaOf({ name, notes, described, relations, colours, colourNames = {} }: Idea): string {
  const parts: string[] = [];
  if (name) parts.push(`Subject: ${name}`);
  if (notes.length) parts.push("Notes:\n" + notes.map((note) => note.text.trim()).join("\n\n"));
  if (described.length) parts.push("Reference pictures:\n" + described.map(([named, said]) => `- ${named ? named + ": " : ""}${said}`).join("\n"));
  if (relations.length) parts.push("Relations:\n" + relations.map((relation) => `- ${relation}`).join("\n"));
  if (colours.length) parts.push(`Palette: ${colours.map((colour) => (colourNames[colour] ? `${colourNames[colour]} ${colour}` : colour)).join(", ")}`);
  return parts.join("\n\n");
}

// The pictures as described, by name, for those that were.
export const describedOf = (pictures: ReadonlyArray<PictureItem>, said: Record<string, string>): [string, string][] =>
  pictures.filter((p) => said[p.id]).map((p) => [p.name, said[p.id]]);

// What a thing is called on a chip: a note without a title by its first words.
export function chipName(it: BoardItem): string {
  if (it.kind !== "note" || kindFor(it).reads !== "notes" || titleOf(it.text)) return nameOf(it);
  const words = it.text.replace(/[#*_`>[\]]|- \[[ x]\]/g, " ").replace(/\s+/g, " ").trim();
  return words.length > 32 ? words.slice(0, 31) + "…" : words || nameOf(it);
}

// "2 notes · a page · a picture · a swatch": what the things read are.
export function readsSummary(things: ReadonlyArray<BoardItem>, cast: CastRead | null): string {
  const notes = reading(things, "notes", cast);
  const pages = notes.filter((note) => note.page).length;
  const pictures = reading(things, "pictures", cast).length;
  const swatches = reading(things, "colours", cast).length;
  return joined(
    notes.length - pages && tn(notes.length - pages, "{n} note", "{n} notes"),
    pages && tn(pages, "{n} page", "{n} pages"),
    pictures && tn(pictures, "{n} picture", "{n} pictures"),
    swatches && tn(swatches, "{n} swatch", "{n} swatches"),
  );
}
