// What a picture can become (make from canvas 2026-11-15, 1A + 1B + 1C): one list, read by every
// surface that offers it, so the entries, their order and their words are the same everywhere:
// a tile's and the viewer's ⋯ menu, the viewer's "make from this" block (make_block.tsx), the
// selection bar's more, a board picture's right-click menu and the catalog portrait's make menu.
//
// An entry says whether it can run on the pictures it is given and, when it cannot, why: it then
// stays in its place, disabled, with the why under it. A new entry is one object in MAKE_LIST, at
// its place in the order, whose `open` starts its dialog.

import type { ComponentChildren } from "preact";
import { IconCompass, IconDice, IconFilm, IconGrid, IconPalette, IconPencil } from "../ui/icons.js";
import { t, tw, w } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { isPicture } from "./pipeline_kind.js";
import { openEdit } from "./edit_pictures.js";
import type { EditPicture } from "./edit_modes.js";
import { openRotate } from "./rotate_model.js";
import type { RotateLive, RotateSource } from "./rotate_model.js";
import { openMoves } from "./moves_open.js";
import type { MovesCharacter, MovesLive } from "./moves_open.js";
import { openRecolour } from "./recolour_open.js";
import type { RecolourLive } from "./recolour_open.js";
import type { ItemAction } from "./item_menu.js";

// A picture as the list reads it: how a dialog takes it (a held render of this project, or a
// library entry), and whether it is a still. `keep()` is for a picture that is in neither yet (a
// board's own): it is kept in assets first, and answers its library id.
export type MakeSubject = RotateSource & { isPicture: boolean; keep?: () => Promise<string> };

// The missing directions of a character's moves, where the place knows them (the catalog): what
// opens the dialog of the first move that has a side to start from (null when none has); what is
// owed is the place's hint under the entry (`hints.directions`).
export type MakeDirections = { open: (() => void) | null };

// One more of the asset itself, asked as it was (stages/assets/use_again.ts): why it cannot be, or null, and
// what opens the dialog; and, where the place takes other words (shared/again_words.tsx), what asks
// it with them. Only assets offers it, for the one it shows.
export type MakeAgain = { why: string | null; open: () => void; words?: ((prompt: string) => void) | null };

// What the place adds: the catalog character the picture is of, why nothing can be made here
// (`blocked`), a line of its own under an entry (`hints`, by entry id), whether each entry says what
// it makes (`told`: a menu of nothing but the list, as the board picture's bar), and its callbacks.
export type MakeContext = {
  character?: MovesCharacter | null;
  blocked?: string | null;
  hints?: Record<string, string>;
  told?: boolean;
  rotate?: RotateLive | null;
  moves?: MovesLive | null;
  recolour?: RecolourLive | null;
  directions?: MakeDirections | null;
  again?: MakeAgain | null;
  // Where the place takes an edit's words itself (assets' ask bar); else the edit dialog opens.
  edit?: ((subjects: MakeSubject[]) => void) | null;
  // Where a picture has a page with its colours (assets); else recolour's dialog opens.
  colours?: ((subject: MakeSubject) => void) | null;
  // A picture that is no character's (the board's): its sides and moves are a character's to make
  // (sides and moves belong to a character, 2026-12-18), so those entries are not listed.
  plain?: boolean;
};

export type MakeEntry = {
  id: string;
  label: () => string;
  icon: () => ComponentChildren;
  // What it makes, in a few words, where the list is told (`told`).
  about: () => string;
  // Listed only where the place has what it needs (missing directions: a character's sides).
  when?: (context: MakeContext) => boolean;
  // A character's to make: not listed for a plain picture (`plain`).
  isCharacters?: boolean;
  // Why it cannot run on these pictures; null when it can.
  why: (subjects: ReadonlyArray<MakeSubject>, context: MakeContext) => string | null;
  // Starts it: the subjects are in assets or held by then.
  open: (subjects: MakeSubject[], context: MakeContext) => void;
};

const allPictures = (subjects: ReadonlyArray<MakeSubject>): string | null =>
  (subjects.every((subject) => subject.isPicture) ? null : t("takes pictures; a clip, a track or a sheet is not one"));

const onePicture = (subjects: ReadonlyArray<MakeSubject>): string | null =>
  (subjects.length !== 1 ? t("takes one picture; choose one") : allPictures(subjects));

// A subject as an edit takes it.
export const editPicture = ({ key, render, library, thumb, name, seed }: MakeSubject): EditPicture => ({ key, render, library, thumb, label: name, seed });

// Edit… (TODO canvas 2026-11-18, E1; once *a variant…* and *edit with a pipeline…*): the pictures
// through a pipeline that takes one, with an instruction, or one picture's prompt rewritten.
const EDIT_ENTRY: MakeEntry = {
  id: "edit",
  label: () => t("edit…"),
  icon: () => <IconPencil size="md" />,
  about: () => t("an instruction, or its prompt rewritten"),
  why: allPictures,
  open: (subjects, { edit }) => (edit ? edit(subjects) : openEdit(subjects.map(editPicture))),
};

const ROTATE_ENTRY: MakeEntry = {
  id: "rotate",
  label: () => t("change view…"),
  icon: () => <IconCompass size="md" />,
  about: () => t("the same character from another side"),
  isCharacters: true,
  why: onePicture,
  open: ([subject], { character, rotate }) =>
    openRotate({ source: sourceOf(subject), character: character ? { id: character.id, name: character.name } : null }, rotate),
};

const MOVES_ENTRY: MakeEntry = {
  id: "moves",
  label: () => t("make moves…"),
  icon: () => <IconFilm size="md" />,
  about: () => t("a clip per move, on a sheet"),
  isCharacters: true,
  why: onePicture,
  open: ([subject], { character, moves }) => openMoves({ source: sourceOf(subject), character }, moves),
};

// Its colours as groups, moved into a new picture beside it (recolour_picture.tsx).
const RECOLOUR_ENTRY: MakeEntry = {
  id: "recolour",
  label: () => t("recolour…"),
  icon: () => <IconPalette size="md" />,
  about: () => t("its colour groups, moved"),
  why: onePicture,
  open: ([subject], { recolour, colours }) => (colours ? colours(subject) : openRecolour({ source: sourceOf(subject) }, recolour)),
};

// The sides a character's move still lacks, made from one it has (stages/catalog/directions.ts):
// the fifth maker, on the list wherever the place names the character's sides.
const DIRECTIONS_ENTRY: MakeEntry = {
  id: "directions",
  label: () => t("missing directions…"),
  icon: () => <IconGrid size="md" />,
  about: () => t("the sides a move lacks, from one it has"),
  when: (context) => !!context.directions,
  why: (_subjects, context) => (context.directions?.open ? null : t("no move has a side to make the others from yet")),
  open: (_subjects, context) => context.directions?.open?.(),
};

// The asset once more, with another seed; a clip and a track too.
const AGAIN_ENTRY: MakeEntry = {
  id: "again",
  label: () => t("again, new seed"),
  icon: () => <IconDice size="md" />,
  about: () => t("asked as it was, with another seed"),
  when: (context) => !!context.again,
  why: (_subjects, context) => context.again?.why ?? null,
  open: (_subjects, context) => context.again?.open(),
};

// The list, in the order every surface shows it.
export const MAKE_LIST: ReadonlyArray<MakeEntry> = [AGAIN_ENTRY, EDIT_ENTRY, ROTATE_ENTRY, MOVES_ENTRY, RECOLOUR_ENTRY, DIRECTIONS_ENTRY];
// The entries a place lists: all, but one that needs what the place does not have.
export const listedMakes = (context: MakeContext): MakeEntry[] =>
  MAKE_LIST.filter((entry) => (!entry.when || entry.when(context)) && !(entry.isCharacters && context.plain));

const PREFIX = "make:";
export const isMake = (id: string): boolean => id.startsWith(PREFIX);
// The four a selection bar says as a word of its own (w-select), by their id in a menu.
const VERBS: Record<string, string> = { edit: w("edit"), rotate: w("sides"), moves: w("moves"), recolour: w("recolour") };
export const isVerb = (id: string): boolean => isMake(id) && id.slice(PREFIX.length) in VERBS;
export const makeVerb = (id: string): string => tw(VERBS[id.slice(PREFIX.length)]);
// The head the entries stand under in a menu.
export const makeGroup = (): string => t("make from this picture");

// The picture as a dialog is opened with it (and as its session keeps it).
function sourceOf({ key, name, thumb, seed, render, library, step }: MakeSubject): RotateSource {
  return { key, name, thumb, seed, render, library, step };
}

// Why `entry` cannot run here: the place's own reason first, then the entry's.
export function whyNot(entry: MakeEntry, subjects: ReadonlyArray<MakeSubject>, context: MakeContext = {}): string | null {
  return (entry.when ? null : context.blocked) || entry.why(subjects, context);
}

// The entries as a menu's rows, under their head; one that cannot run is disabled, the why under it
// (else the place's hint, else, where the list is told, what the entry makes).
export function makeItems(subjects: ReadonlyArray<MakeSubject>, context: MakeContext = {}): MenuItem[] {
  return listedMakes(context).map((entry) => {
    const why = whyNot(entry, subjects, context);
    return { id: PREFIX + entry.id, label: entry.label(), icon: entry.icon(), group: makeGroup(), disabled: !!why, desc: why || context.hints?.[entry.id] || (context.told ? entry.about() : undefined) };
  });
}

// A subject as a dialog can take it: one in neither assets nor the renders is kept in assets first.
async function kept(subject: MakeSubject): Promise<MakeSubject> {
  if (!subject.keep || subject.render || subject.library) return subject;
  const library = await subject.keep();
  return { ...subject, library, key: "library:" + library, keep: undefined };
}

// A picked row (`id` as makeItems names it) started; nothing happens for one that cannot run.
export async function runMake(id: string, subjects: ReadonlyArray<MakeSubject>, context: MakeContext = {}): Promise<void> {
  const entry = MAKE_LIST.find((one) => PREFIX + one.id === id);
  if (!entry || whyNot(entry, subjects, context)) return;
  entry.open(await Promise.all(subjects.map(kept)), context);
}

// The entries as an ItemMenu's actions; `onError` hears a picture that could not be kept.
export function makeActions(subjects: ReadonlyArray<MakeSubject>, context: MakeContext, onError: (error: unknown) => void): ItemAction[] {
  return makeItems(subjects, context).map((item) => {
    const { id, label, icon, group, disabled, desc } = item as Exclude<MenuItem, "divider">;
    return { id, label, icon, group, disabled, desc, onPick: () => { runMake(id, subjects, context).catch(onError); } };
  });
}

type HeldRender = { id: string; label?: string | null; seed?: number | null; media?: string | null; file?: string | null };

// A render held in the open project (generate's run, a batch), as the list reads it.
export function renderSubject(image: HeldRender): MakeSubject {
  return {
    key: image.id, render: image.id, name: image.label || (image.seed != null ? t("seed {seed}", { seed: image.seed }) : t("the render")),
    seed: image.seed ?? null, thumb: api.generate.thumbUrl(image.id, 320), isPicture: isPicture(image as Parameters<typeof isPicture>[0]),
  };
}
