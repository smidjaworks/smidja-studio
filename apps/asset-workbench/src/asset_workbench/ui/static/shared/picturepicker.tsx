// Choose one picture to work from: a render held in the project, an image kept in
// the library, or a file from disk, in the shared picker (picker.tsx), with the pictures
// used last time on top. It only picks: the caller holds the choice (onPick) and decides
// when it is final (onUse).

import type { ComponentChildren, JSX } from "preact";
import { useBanner } from "../ui/banner.js";
import { pipelineOf, runLabel, runOf } from "./gallery_scope.js";
import { isPicture, mediaOf } from "./pipeline_kind.js";
import { pref, setPref } from "../lib/prefs.js";
import { PickerBody, readImageFile } from "./picker.js";
import type { PickerItem } from "./picker.js";
import { isSendable, keyOf, sourceOf } from "./sources.js";
import { dayText, folderName } from "../lib/format.js";
import { indexById } from "../lib/collections.js";
import { t } from "../lib/i18n.js";

// The picture chosen: a render or a library file by its id, or a file from disk by its bytes.
export type PictureChoice = { kind: string; id?: string; name: string; detail: string; preview: string; data?: string };
// What the picker needs to know of the choice it shows, and what is remembered of one used.
type PictureRef = { kind: string; id?: string | number | null };
type RecentPicture = { kind: string; id: string };

// A shared preference, as the library's pictures are; a render's id is only found in its own project.
const RECENT_PREF = "picture_picker.recent";
const RECENT_MAX = 6;

function readRecent(): RecentPicture[] {
  const list = pref<unknown>(RECENT_PREF, []);
  return Array.isArray(list)
    ? list.filter((recent): recent is RecentPicture => !!recent && typeof recent.id === "string" && isSendable(recent.kind))
    : [];
}

// Called by the caller once a picture has actually been used, not when it was only looked at.
export function rememberPicture(picked: PictureRef | null | undefined): void {
  if (!picked || !isSendable(picked.kind)) return;
  const rest = readRecent().filter((recent) => !(recent.kind === picked.kind && recent.id === picked.id));
  setPref(RECENT_PREF, [{ kind: picked.kind, id: picked.id }, ...rest].slice(0, RECENT_MAX), { scope: "global" });
}

function choiceOf(item: PickerItem): PictureChoice {
  const kind = item.from;
  const preview = sourceOf(kind).thumbUrl(item, 200);
  if (kind === "render") {
    const detail = ["renders", pipelineOf(item), runLabel(runOf(item)), item.seed != null ? "seed " + item.seed : null].filter(Boolean);
    return { kind, id: item.id, name: folderName(item.file) || item.id, detail: detail.join(" · "), preview };
  }
  const made = dayText(item.created, { year: true }) || null;
  return { kind, id: item.id, name: folderName(item.file) || item.id, detail: ["assets", item.project, made].filter(Boolean).join(" · "), preview };
}

const EMPTY = {
  renders: t("no renders held in this game yet; render something, or pick from assets"),
  library: t("nothing kept in assets yet; keep some renders there first"),
};

// Only pictures: a clip or a track is not something the workflow can load as one, and an animation
// is not a single picture either (a sheet is fine to describe).
const isPictureItem = (item: PickerItem): boolean => isPicture(item) && item.kind !== "animation";

// The pictures used before that the open place holds.
function recentIn(tab: string, all: PickerItem[]): PickerItem[] {
  const from = tab === "renders" ? "render" : "library";
  const byId = indexById(all);
  return readRecent().filter((recent) => recent.kind === from && byId.has(recent.id)).map((recent) => byId.get(recent.id) as PickerItem);
}

const EMPTY_TRACKS = { library: t("no sounds kept in assets yet; keep a track made on an audio pipeline, or add sound files there") };
const isTrackItem = (item: PickerItem): boolean => mediaOf(item) === "audio";

// `moving`: the place takes what moves too, so the library's animation files are offered beside
// its pictures and sheets (the board plays them).
// `tracks`: the place takes a sound, not a picture: only the tracks kept in assets are offered
// (the board's sounds), and nothing from disk or the renders.
// `panes`: the picker is a dialog's whole body, in two panes (D18, approved 2026-12-19: the sheet,
// the board and the levels): the bar in two plain lines, "from disk…" a button, and the picture
// chosen with its prompt in the right column, `aside` under it (the dialog's error).
type PicturePickerProps = {
  moving?: boolean;
  tracks?: boolean;
  panes?: boolean;
  aside?: ComponentChildren;
  picked: PictureRef | null;
  onPick: (choice: PictureChoice) => void;
  onUse: (choice: PictureChoice) => void;
};

export function PicturePicker({ moving = false, tracks = false, panes = false, aside = null, picked, onPick, onUse }: PicturePickerProps): JSX.Element {
  const showBanner = useBanner();
  const handleTake = (file: File) => {
    if (!file) return;
    readImageFile(file).then((read) => onUse({ kind: "upload", name: read.name, data: read.data, preview: read.preview, detail: t("from disk") }))
      .catch((error: Error) => showBanner.error(error));
  };
  const chosen = picked ? [keyOf({ kind: picked.kind, id: picked.id })] : [];
  if (tracks) {
    return <PickerBody places={["library"]} keep={isTrackItem} empty={EMPTY_TRACKS} chosen={chosen} lines={panes} aside={aside}
      onClick={(item) => onPick(choiceOf(item))} onUse={(item) => onUse(choiceOf(item))} />;
  }
  return (
    <PickerBody places={["renders", "library", "disk"]} keep={moving ? isPicture : isPictureItem} recent={recentIn} empty={EMPTY}
      chosen={chosen} lines={panes} aside={aside}
      onClick={(item) => onPick(choiceOf(item))} onUse={(item) => onUse(choiceOf(item))} onTake={handleTake} />
  );
}
