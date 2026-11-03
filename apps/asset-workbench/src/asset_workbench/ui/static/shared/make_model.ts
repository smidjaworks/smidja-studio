// What "add to the catalog…" (make_dialog.tsx) works out apart from drawing: the pictures it is
// handed, the kinds it can make, the question describe is asked and how its answer is read, and
// the pictures and size as the server's bodies take them.
//
// A picture is {id, kind: "render" | "library" | "board", ref, name, media?, src?}: `src` draws a
// board picture, the rest draw by their ref (fromRenders, fromLibrary).

import { tw } from "../lib/i18n.js";
import { LAYER_TYPES } from "./catalog_status.js";

export type MakePicture = { id: string; kind: "render" | "library" | "board"; ref: string; name?: string; media?: string; src?: string };
export type KindGroup = "character" | "asset" | "background";
// A kind in the side list: "character", "asset:<type id>" ("asset:" has no type), "background:<layer type>".
export type MakeKind = { id: string; group: KindGroup; name: string; typeId?: string | null; layer?: string; depth?: number };
type AssetType = { id: string; name: string; parent_id?: string | null };

export const fromRenders = (images: ReadonlyArray<{ id: string; prompt?: string; media?: string }>): MakePicture[] =>
  images.map((image) => ({ id: image.id, kind: "render", ref: image.id, name: image.prompt, media: image.media }));
export const fromLibrary = (entries: ReadonlyArray<{ id: string; prompt?: string; name?: string; media?: string }>): MakePicture[] =>
  entries.map((entry) => ({ id: entry.id, kind: "library", ref: entry.id, name: entry.prompt || entry.name, media: entry.media }));

const BODY_KEY = { render: "render_ids", library: "library_ids", board: "board_pictures" } as const;
const DESCRIBE_KEY = { render: "render_id", library: "library_id", board: "board" } as const;

// The asset types under `parent`, each followed by its own, indented a step deeper.
function typesUnder(types: ReadonlyArray<AssetType>, parent: string | null, depth: number): MakeKind[] {
  return types.filter((type) => (type.parent_id || null) === parent)
    .flatMap((type) => [{ id: `asset:${type.id}`, group: "asset" as const, name: type.name, typeId: type.id, depth }, ...typesUnder(types, type.id, depth + 1)]);
}

// The kinds, as the side list shows them.
export function kindsOf(catalog: { asset_types?: ReadonlyArray<AssetType> } | null): MakeKind[] {
  const types = catalog?.asset_types || [];
  return [
    { id: "character", group: "character", name: tw("character") },
    ...(types.length ? typesUnder(types, null, 0) : [{ id: "asset:", group: "asset" as const, name: tw("asset"), typeId: null, depth: 0 }]),
    ...LAYER_TYPES.map((layer: string) => ({ id: `background:${layer}`, group: "background" as const, name: tw(layer), layer, depth: 0 })),
  ];
}

// The question describe is asked: the look, then the kind on a line of its own.
export const question = (kinds: ReadonlyArray<MakeKind>): string => "Describe this picture for an image prompt: the subject, its look, colours and art style. " +
  "One short paragraph. Leave out the background unless it is the subject. Then, on a last line of its own, write " +
  `"kind:" and the one word from this list that fits it best: ${kinds.map((kind) => kind.name.toLowerCase()).join(", ")}.`;

// The answer's look, and the kind it named (a kind of the list, or null).
export function readKind(text: string, kinds: ReadonlyArray<MakeKind>): { look: string; kind: string | null } {
  const line = /^\s*kind\s*:\s*(.+?)\s*\.?\s*$/im.exec(text);
  const look = text.replace(/^\s*kind\s*:.*$/im, "").trim();
  if (!line) return { look, kind: null };
  const said = line[1].toLowerCase();
  const hit = kinds.find((kind) => kind.name.toLowerCase() === said) || kinds.find((kind) => said.includes(kind.name.toLowerCase()));
  return { look, kind: hit ? hit.id : null };
}

// What describe is asked of the portrait. The server fills what is left out (its detail and
// temperature), which the schema lists as given since they have defaults.
export const describeBody = (portrait: MakePicture, kinds: ReadonlyArray<MakeKind>, workflow: string | null): BodyOf<"describePicture"> =>
  ({ [DESCRIBE_KEY[portrait.kind]]: portrait.ref, question: question(kinds), shape: "free", workflow }) as unknown as BodyOf<"describePicture">;

// The pictures in the body's order (renders, library, board), the portrait by its place there.
export type PicturesBody = { portrait: number; render_ids?: string[]; library_ids?: string[]; board_pictures?: string[] };
export function picturesBody(chosen: ReadonlyArray<MakePicture>, portrait: MakePicture): PicturesBody {
  const order = (["render", "library", "board"] as const).flatMap((kind) => chosen.filter((picture) => picture.kind === kind));
  const body: PicturesBody = { portrait: order.indexOf(portrait) };
  for (const picture of order) (body[BODY_KEY[picture.kind]] ||= []).push(picture.ref);
  return body;
}

// The width and height typed, those that were.
export const sizeBody = (size: { w: string; h: string }) =>
  ({ ...(size.w ? { w: Number(size.w) } : {}), ...(size.h ? { h: Number(size.h) } : {}) });

// The text describe answered: its items' words, else the raw answer.
export const describedText = (answer: { items?: ReadonlyArray<{ text?: string | null }>; raw?: unknown }): string =>
  (answer.items || []).map((item) => item.text).filter(Boolean).join(" ").trim() || String(answer.raw || "").trim();
