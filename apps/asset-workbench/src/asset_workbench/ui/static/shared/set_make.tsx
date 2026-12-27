// What a frame set and one of its frames can become (gaps canvas 2026-11-15, row 8). The make
// list (make_list.tsx) reads pictures; a set is not one, and a frame is in neither assets nor the
// renders. So: a frame is a picture of the list that is kept in assets first (`frameSubject`), and
// a set has rows of its own under the same kind of head, said the same on its tile and in compose
// (`setMakeActions`): edit with a pipeline, a mirrored copy, and moves from its first frame.

import { IconColumns, IconFilm, IconWand } from "../ui/icons.js";
import { t } from "../lib/i18n.js";
import { isPlace } from "../lib/route.js";
import * as api from "../lib/api.js";
import { openDialog } from "../state/dialog_sessions.js";
import { runMake } from "./make_list.js";
import type { MakeSubject } from "./make_list.js";
import type { ItemAction } from "./item_menu.js";
import { freeName } from "./replace_set.js";

// A frame set's edit with a pipeline among the dialog sessions (stages/build/frame_edit.tsx draws it).
export const FRAME_EDIT = "frame-edit";
// What it is opened with: the set, how many frames its current version has, the set names in use,
// and the frame it starts on.
export type FrameEditOpen = { set: string; count: number; taken: string[]; frame?: number };
type MadeSet = Answer<"buildFrameSet">;
export type FrameEditLive = { onMade: (built: MadeSet) => void };

export function openFrameEdit(open: FrameEditOpen, live: FrameEditLive | null = null): void {
  openDialog(FRAME_EDIT, open.set, open, live);
}

// One frame of a set as the make list reads a picture: kept in assets when a make starts from it.
// It is the current version's unless `version` names the one its number counts in.
export function frameSubject(set: string, index: number, { project = null, version = null }: { project?: string | null; version?: number | null } = {}): MakeSubject {
  return {
    key: `frame:${set}:${version ?? "current"}:${index}`, name: t("{set} · frame {n}", { set, n: index + 1 }), seed: null, isPicture: true,
    thumb: api.framesets.thumbUrl(project, set, 320, index, version),
    keep: () => api.library.keepFrames([version === null ? { set, index } : { set, index, version }]).then((answer) => answer.ids[0]),
  };
}

const setMakeGroup = (): string => t("make from this set");

// The two rows compose's "this set ▾" and a set's tile share beside the makes: said once, here.
export const duplicateRow = (set: string | null, external: boolean) =>
  ({ id: "duplicate", label: t("duplicate"), desc: external ? t("import the folder first") : t("{set}-copy, the same frames", { set }), disabled: external });
// "rename set…" (canvas 2026-11-16, NA): the set bar's "this set ▾" and a set's tile say it alike.
export const renameRow = (external: boolean) =>
  ({ id: "rename", label: t("rename set…"), desc: external ? t("a folder of yours; it keeps its name") : t("its frames, versions, cutouts, sheet and catalog links move with it"), disabled: external });
const assignRow = () =>
  ({ id: "assign", label: t("assign to catalog…"), desc: t("this set's saved sheet as a character's anim type") });
// None while the catalog is off: a hand-off into a place that is not there is not offered.
export const assignRows = () => (isPlace("catalog") ? [assignRow()] : []);

// The first free "<set>-copy" among the names taken.
const copyName = (set: string, taken: ReadonlyArray<string>): string => freeName(`${set}-copy`, new Set(taken));

// The newest sheet saved from `set` that assets still hold, which "assign to catalog…" offers.
function savedSheetOf(set: string, kind: string): Promise<Schema<"LibraryEntry"> | undefined> {
  return api.library.list().then((answer) => answer.entries
    .filter((entry) => entry.kind === kind && entry.exists !== false && (entry.provenance || {}).set === set)
    .sort((a, b) => String(b.created).localeCompare(String(a.created)))[0]);
}

// "duplicate": an unchanged copy of `set`, named after it and the first free number among `taken`.
// Answers what the host says once it is made; the host reads its list again.
export function duplicateSet(set: string, taken: ReadonlyArray<string>): Promise<string> {
  return api.build.duplicate({ name: copyName(set, taken), source: set })
    .then((built) => t("made {name}: a copy of {from}; {from} is unchanged", { name: built.name, from: set }));
}

// "assign to catalog…": the saved sheet (or animation, `kind`) the assign dialog opens on, or,
// when assets hold none from `set`, the line that says so.
type SavedSheet = { saved: Schema<"LibraryEntry"> } | { saved: null; missing: string };

export function assignSavedSheet(set: string, kind = "sheet"): Promise<SavedSheet> {
  return savedSheetOf(set, kind).then((saved): SavedSheet => (saved ? { saved }
    : { saved: null, missing: t("save the sheet first: nothing from {set} is in assets yet", { set }) }));
}

// A set as its rows read it (`count` its current version's frames), and what the place does for them: `onMirror` opens its mirror sheet,
// `onMade` hears a set made from it, `onError` a frame that could not be kept.
type SetMake = {
  set: { name: string; count: number; project?: string | null };
  taken: string[];
  onMirror: () => void;
  onMade: (built: MadeSet) => void;
  onError: (error: unknown) => void;
};

// The rows, in the order every place shows them.
export function setMakeActions({ set, taken, onMirror, onMade, onError }: SetMake): ItemAction[] {
  const group = setMakeGroup();
  const first = [frameSubject(set.name, 0, { project: set.project })];
  return [
    { id: "set:edit", group, label: t("edit with a pipeline…"), icon: <IconWand size="md" />, desc: t("an instruction for one frame or all of them, as a new set"),
      onPick: () => openFrameEdit({ set: set.name, count: set.count, taken }, { onMade }) },
    { id: "set:mirror", group, label: t("mirrored copy…"), icon: <IconColumns size="md" />, desc: t("every frame flipped, as a set of its own"), onPick: onMirror },
    { id: "set:moves", group, label: t("make moves…"), icon: <IconFilm size="md" />, desc: t("from its first frame: a clip per move, on a sheet"),
      disabled: set.count === 0, onPick: () => { runMake("make:moves", first).catch(onError); } },
  ];
}
