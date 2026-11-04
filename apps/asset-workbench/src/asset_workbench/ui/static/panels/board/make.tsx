// Making things from the board (idea board canvas 2026-10-25, M): what a group or a selection holds
// becomes a character, an asset or a background in the catalog, prompts in a generate tab, or the palette of a tab. Each is
// remembered on the thing it was made from (`made`, drawn as chips the person can follow). Also the
// empty board's "start from a sentence" (R1): the writer turns one line into notes and a palette.
//
// This module holds what goes to the server and the catalog's dialog: each picture described in
// turn, the palette handed to a tab, the catalog's make. What is read from the board is
// making.ts's; the prompts dialog is prompts_dialog.tsx, the sentence dialog sentence_dialog.tsx.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { pref, setPref, tabKey } from "../../lib/prefs.js";
import { useProgress } from "../../state/progress.js";
import { MakeDialog } from "../../shared/make_dialog.js";
import { ownName, pictureUrl } from "./model.js";
import type { BoardDoc, MadeLink, PictureItem } from "./model.js";
import { nameOf } from "./kinds.js";
import { MAX_PALETTE, partsOf } from "./making.js";
import type { Scope } from "./making.js";
import { t } from "../../lib/i18n.js";

const DESCRIBE = "Describe this picture for an image prompt: the subject, its look, colours and art style. " +
  "One short paragraph. Leave out the background unless it is the subject.";

export type Track = ReturnType<typeof useProgress>;
export type GenerateTabs = Answer<"openGenerateTab">;

// A tracked call the person took off the line answers `{cancelled: true}` instead of its answer.
export const isCancelled = (answer: object): boolean => "cancelled" in answer && !!answer.cancelled;

// A board picture as describe and the catalog take it; the server fills the rest of a describe
// (its detail and temperature) with their defaults.
const describeBody = (p: PictureItem): BodyOf<"describePicture"> =>
  ({ ...(p.source.kind === "library" ? { library_id: p.source.ref } : { board: p.source.ref }), question: DESCRIBE, shape: "free" }) as BodyOf<"describePicture">;

// What a describe said: its lines' words, else its raw answer.
const saidOf = (answer: Answer<"describePicture">): string =>
  (answer.items || []).map((x) => x.text).filter(Boolean).join(" ").trim() || String(answer.raw || "").trim();

// One describe per picture, in turn; {item id: text}. Stops at the first failure.
export async function describePictures(track: Track, pictures: ReadonlyArray<PictureItem>): Promise<Record<string, string>> {
  const said: Record<string, string> = {};
  for (const [i, p] of pictures.entries()) {
    const label = t("describing {name} ({at} of {all})", { name: nameOf(p) || t("a picture"), at: i + 1, all: pictures.length });
    const answer = await track(label, (id) => api.describe.run(describeBody(p), id), { stage: "board" });
    if (isCancelled(answer)) break;
    said[p.id] = saidOf(answer);
  }
  return said;
}

// "palette for generate": the colours become the active tab's palette, switched on; the rest of
// that palette's choices (in the words, as a picture, snapped) stay as they were.
export function handPalette(tabs: GenerateTabs | null, colours: ReadonlyArray<string>): MadeLink {
  const tab = tabs?.active || "1";
  const key = tabKey(tab, "palette");
  const was = pref<object | null>(key, null, (value) => !!value && typeof value === "object");
  setPref(key, { prompt: true, picture: false, snap: false, ...(was || {}), on: true, colors: colours.slice(0, MAX_PALETTE) });
  return { kind: "palette", label: `palette · tab ${tab}`, tab };
}

type CatalogDialogProps = { doc: BoardDoc; scope: Scope; boardId: string; onMade: (link: MadeLink) => void; onClose: () => void };

// "add to the catalog…": the pictures become a character (one the portrait, the rest its references),
// an asset or a background (one, its source), through the catalog's own dialog; the notes start its
// look, the group's name its name. A character remembers the board and the things it was made of.
export function CatalogDialog({ doc, scope, boardId, onMade, onClose }: CatalogDialogProps): JSX.Element {
  const parts = partsOf(doc, scope);
  const pictures = parts.pictures.map((p) => ({ id: p.id, kind: p.source.kind, ref: p.source.ref, name: p.name, src: pictureUrl(p, 320) }));
  return <MakeDialog pictures={pictures}
    name={(scope.group && ownName(scope.group)) || (pictures.length === 1 ? pictures[0].name || "" : "")}
    words={parts.notes.map((note) => note.text.trim()).join("\n\n").slice(0, 2000)}
    extra={{ character: { board: { board_id: boardId, item_ids: scope.owners.map((owner) => owner.id) } } }}
    onClose={onClose} onMade={(made) => onMade({ kind: made.kind, label: `${made.kind} ${made.name}`, name: made.name, ref: made.id })} />;
}
