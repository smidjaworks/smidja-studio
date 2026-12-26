// Import into the assets (import canvas 2026-11-15), apart from its drawing: which files it takes
// (settings › assets › import says which kinds), what is said of one before it is sent, the turns
// the files are sent in, and the sentences of what happened. The server decides again, and by a
// file's bytes where this side goes by its name (features/gallery/importing.py): this side only
// keeps a file that cannot come in from being read and sent.

import { joined } from "../../lib/format.js";
import { errorText, t, tn } from "../../lib/i18n.js";
import { MAX_PICTURE_MB } from "../../shared/picker_disk.js";

export type ImportedFile = Schema<"ImportedFile">;
// What a sending in turns came to: what was said of each file that was answered, why it ended
// early (a turn failed, or it was stopped between turns), and how many files that left unsent.
export type Sent = { files: ImportedFile[]; failed: unknown; isStopped: boolean; left: number };
export type KindId = "pictures" | "sounds";

type Kind = { id: KindId; suffixes: string[]; maxMb: number };

// As the server's kinds: the suffixes that say a file is one, and how large one may be.
export const KINDS: Kind[] = [
  { id: "pictures", suffixes: [".png", ".jpg", ".jpeg", ".webp", ".gif"], maxMb: MAX_PICTURE_MB },
  { id: "sounds", suffixes: [".wav", ".ogg", ".mp3", ".flac"], maxMb: 20 },
];
const EVERY_KIND: KindId[] = KINDS.map((kind) => kind.id);

const MB = 1024 * 1024;
// What one request carries, more going in turns: so many files (the server's limit), and so many
// bytes, since a request is one JSON text and a browser holds none much past 500 MB.
const TURN_FILES = 20;
const TURN_BYTES = 128 * MB;
const suffixOf = (name: string): string => (name.includes(".") ? name.slice(name.lastIndexOf(".")).toLowerCase() : "");
const kindOf = (name: string): Kind | undefined => KINDS.find((kind) => kind.suffixes.includes(suffixOf(name)));

// The kinds switched on, as the settings hold them; every kind while they are not read.
export const kindsOn = (settings: { import_kinds?: string[] } | null | undefined): KindId[] => {
  const on = EVERY_KIND.filter((id) => settings?.import_kinds?.includes(id));
  return on.length ? on : EVERY_KIND;
};

// What the file chooser offers: the suffixes of the kinds switched on.
export const acceptOf = (on: KindId[]): string => KINDS.filter((kind) => on.includes(kind.id)).flatMap((kind) => kind.suffixes).join(",");

export const isPicture = (file: File): boolean => kindOf(file.name)?.id === "pictures";

// Why a file is left out before it is read, as the Error the server would answer; null for one to send.
export function refusalOf(file: File, on: KindId[]): Schema<"Error"> | null {
  const name = file.name;
  const kind = kindOf(name);
  const refused = (code: Schema<"Error">["code"], message: string, params: Record<string, unknown> = { name }): Schema<"Error"> =>
    ({ code, message, params, errors: [] });
  if (!kind) return refused("assets.import_not_media", `${name} is not a picture or a sound`);
  if (!on.includes(kind.id)) {
    return kind.id === "pictures"
      ? refused("assets.import_pictures_off", `${name} is a picture, and import takes no pictures (settings › assets)`)
      : refused("assets.import_sounds_off", `${name} is a sound, and import takes no sounds (settings › assets)`);
  }
  if (file.size > kind.maxMb * MB) return refused("library.upload_too_large", `${name} is larger than ${kind.maxMb} MB`, { name, mb: kind.maxMb });
  return null;
}

// A refused file in two or three words, for a badge; the whole sentence is errorText's.
export function refusalWord(error: Schema<"Error"> | undefined): string {
  switch (error?.code) {
    case "assets.import_not_media": return t("not a picture or a sound");
    case "assets.import_not_picture": return t("not a picture");
    case "assets.import_not_sound": return t("not a sound");
    case "assets.import_pictures_off": return t("pictures are switched off");
    case "assets.import_sounds_off": return t("sounds are switched off");
    case "library.upload_too_large": return t("too large");
    default: return t("could not be read");
  }
}

// What a drop takes, for the veil's hint.
export function takesText(on: KindId[]): string {
  const mostOf = (id: KindId) => KINDS.find((kind) => kind.id === id)?.maxMb ?? 0;
  if (on.length > 1) return t("pictures up to {pictures} MB, sounds up to {sounds} MB each", { pictures: mostOf("pictures"), sounds: mostOf("sounds") });
  return on[0] === "sounds" ? t("sounds, up to {mb} MB each", { mb: mostOf("sounds") }) : t("pictures, up to {mb} MB each", { mb: mostOf("pictures") });
}

// The files in the turns they are sent in, in order; one larger than a turn's bytes goes alone.
export function turnsOf<Item extends { size: number }>(files: Item[]): Item[][] {
  const turns: Item[][] = [];
  let bytes = 0;
  for (const file of files) {
    const turn = turns.at(-1);
    if (turn && turn.length < TURN_FILES && bytes + file.size <= TURN_BYTES) {
      turn.push(file);
      bytes += file.size;
    } else {
      turns.push([file]);
      bytes = file.size;
    }
  }
  return turns;
}

// How many refused files a toast names before it says how many more there are.
const NAMED = 3;

// What an import did, as its toasts: what came in and what was there already, and the refused
// files by name (null for a line with nothing to say).
export function saidOf(files: ImportedFile[]): { done: string | null; refused: string | null } {
  const count = (outcome: ImportedFile["outcome"]) => files.filter((file) => file.outcome === outcome).length;
  const [fresh, held] = [count("new"), count("held")];
  const done = joined(
    fresh > 0 && tn(fresh, "{n} imported and kept", "{n} imported and kept"),
    held > 0 && tn(held, "{n} was already here", "{n} were already here"),
  );
  const refused = files.filter((file) => file.outcome === "refused");
  const named = refused.slice(0, NAMED).map((file) => errorText(file.error));
  if (refused.length > NAMED) named.push(tn(refused.length - NAMED, "and {n} more", "and {n} more"));
  return { done: done || null, refused: named.length ? named.join(" · ") : null };
}

// What an import that ended early says of the files it left: stopped, or failed and why; null
// for one that went through.
export function leftText({ failed, isStopped, left }: Sent): string | null {
  if (failed) {
    return tn(left, "the import failed with {n} file left: {why}", "the import failed with {n} files left: {why}", { why: errorText(failed) });
  }
  return isStopped ? tn(left, "the import was stopped with {n} file left", "the import was stopped with {n} files left") : null;
}

// The tags a text field holds, as typed between commas.
export const tagsOf = (text: string): string[] => text.split(",").map((tag) => tag.trim()).filter(Boolean);
