// What the assets place hands on: to compose (a frame set built or a clip's frames), the catalog,
// a comparison, an export, a slot, match size (shared/match_size.tsx); and what a picture can become, which is the make list's
// (shared/make_list.tsx: edit with a pipeline, change view, make moves), the same rows on a
// tile's menu, the viewer and the selection bar. Each hand-off holds the rows it opened a dialog
// for; the dialogs are assets_dialogs.tsx (the make list's are the shell's).

import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { IconChecklist, IconFilm, IconUndo, IconX } from "../../ui/icons.js";
import { saveBlob } from "../../lib/download.js";
import { isPicture, mediaOf } from "../../shared/pipeline_kind.js";
import { countText } from "../../shared/assets_search.js";
import type { ContactSheet } from "../../shared/exportdialog.js";
import type { ItemAction } from "../../shared/item_menu.js";
import { makeActions } from "../../shared/make_list.js";
import type { MakeContext } from "../../shared/make_list.js";
import type { MakeSubject } from "../../shared/make_list.js";
import type { ClipBuildRange } from "../../shared/clip_player.js";
import { makeSubject, pictureSource } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";
import type { States } from "./use_states.js";

// A row as the render routes take it (build, compare, edit, the viewer's history): its render's id.
export type RenderRow = Omit<Entry, "id"> & { id: string; src: string; range?: ClipBuildRange };
export const asRender = (item: Entry): RenderRow => ({ ...item, id: item.render_id || "", src: api.library.imageUrl(item.id) });

export type MoreLike = { label: string; prompt: string; own?: string; picture?: { render?: string; library?: string; name?: string } | null };

export type AssetsWays = {
  onBuilt?: ((result: { name: string; notes?: string[] }, then: string) => void) | null;
  onCatalog?: ((made: { kind: string; id: string; name: string }) => void) | null;
  // "more like this": the prompt, and the picture when it is one, handed to the prompts step.
  onToPrompts?: ((row: MoreLike) => void) | null;
  // A frame set of the *frame sets* chip opened in edit.
  onOpenSet?: ((opened: { project_path: string; set: string; sheet?: string }) => void) | null;
};

// The dialogs open, by the rows they were opened for.
function useDialogs() {
  const [building, setBuilding] = useState<RenderRow[] | null>(null);
  const [extracting, setExtracting] = useState<RenderRow | null>(null);
  // A clip whose frames are picked in the pick frames… dialog (pick_frames.tsx).
  const [picking, setPicking] = useState<RenderRow | null>(null);
  const [makingFor, setMakingFor] = useState<Entry[] | null>(null);
  const [comparing, setComparing] = useState<string[] | null>(null);
  const [exporting, setExporting] = useState<Entry[] | null>(null);
  const [assigning, setAssigning] = useState<Entry | null>(null);
  // The pictures matched to one height in the match size dialog, by id.
  const [matching, setMatching] = useState<string[] | null>(null);
  return { building, setBuilding, extracting, setExtracting, picking, setPicking, makingFor, setMakingFor, comparing, setComparing, exporting, setExporting,
    assigning, setAssigning, matching, setMatching };
}

export type Dialogs = ReturnType<typeof useDialogs>;

// On to a frame set or the catalog; each leaves out what it cannot take, saying why.
function useTakes(list: AssetsList, dialogs: Dialogs) {
  const { showBanner, isHere } = list;
  // Leaves out what `ok` refuses, saying why in the banner; the rest goes on, or nothing does.
  const only = (chosen: Entry[], ok: (item: Entry) => boolean, why: string) => {
    const taken = chosen.filter(ok);
    const left = chosen.length - taken.length;
    if (left) showBanner(taken.length ? tn(left, "{n} left out: {why}", "{n} left out: {why}", { why }) : why);
    return taken;
  };
  const toBuild = (chosen: Entry[]) => {
    const renders = only(chosen, isHere, t("only this project's renders build a frame set"));
    const pictures = renders.filter(isPicture);
    const clips = renders.filter((item) => mediaOf(item) === "video");
    if (!pictures.length && clips.length === 1) { dialogs.setPicking(asRender(clips[0])); return true; }
    const taken = only(renders, isPicture, t("a frame set is made of pictures; choose a clip on its own to extract its frames"));
    if (taken.length) dialogs.setBuilding(taken.map(asRender));
    return taken.length > 0;
  };
  const toCatalog = (chosen: Entry[]) => {
    const pictures = only(chosen, isPicture, t("the catalog takes pictures"));
    if (pictures.length) dialogs.setMakingFor(pictures);
    return pictures.length > 0;
  };
  const toMatch = (chosen: Entry[]) => {
    const pictures = only(chosen, isPicture, t("match size takes pictures"));
    if (pictures.length) dialogs.setMatching(pictures.map((item) => item.id));
  };
  return { only, toBuild, toCatalog, toMatch };
}

// The exports: a zip, a folder, or a contact sheet of this project's rendered pictures.
function useExports(list: AssetsList, only: ReturnType<typeof useTakes>["only"]) {
  const { showBanner, fail, isHere } = list;
  const exportZip = (chosen: Entry[]) => api.library.exportZip(chosen.map((item) => item.id))
    .then((blob) => { saveBlob(blob, "assets.zip"); showBanner.done(t("exported {what} as assets.zip", { what: countText(chosen.length) })); return true; })
    .catch((e) => { fail(e); return false; });
  const exportFolder = (chosen: Entry[], to: string) => api.library.exportFolder(chosen.map((item) => item.id), to)
    .then((r) => { showBanner.done(t("copied {what} to {folder}", { what: countText(r.written), folder: r.folder })); return true; })
    .catch((e) => { fail(e); return false; });
  // A contact sheet is drawn from this project's rendered pictures; the rest is left out.
  const exportContact = (chosen: Entry[], knobs: ContactSheet) => {
    const pictures = only(only(chosen, isHere, t("a contact sheet takes this project's renders")), isPicture, t("a contact sheet takes pictures"));
    if (!pictures.length) return Promise.resolve(false);
    // The dialog's captions are the server's (auto, name, prompt, seed, none).
    return api.generate.exportContact(pictures.map((item) => item.render_id || ""), knobs as Omit<BodyOf<"exportContactSheet">, "ids">)
      .then((blob) => {
        saveBlob(blob, "contact-sheet.png");
        showBanner.done(t("saved contact-sheet.png with {what}", { what: tn(pictures.length, "{n} image", "{n} images") }));
        return true;
      })
      .catch((e) => { fail(e); return false; });
  };
  return { exportZip, exportFolder, exportContact };
}

export function useHandoffs(list: AssetsList, states: States, ways: AssetsWays) {
  const dialogs = useDialogs();
  const takes = useTakes(list, dialogs);
  const exports = useExports(list, takes.only);
  const moreLike = (item: Entry) => {
    if (!item.prompt) { list.showBanner.error(t("this image has no recorded prompt to render again")); return; }
    // The picture goes along as the row's source, for a tab whose pipeline takes one.
    const { render, library, name } = pictureSource(item, list.isHere(item));
    ways.onToPrompts?.({ label: t("More like seed {seed}", { seed: item.seed ?? "" }), prompt: item.prompt, own: item.prompt,
      picture: isPicture(item) ? { render, library, name } : null });
  };
  const toCatalog = ways.onCatalog ? takes.toCatalog : null;
  // The rows as the make list reads them, and a row's keep lines.
  const subjectsOf = (chosen: Entry[]): MakeSubject[] => chosen.map((item) => makeSubject(item, list.isHere(item)));
  const keepFor = (chosen: Entry[]) => keepMenu(chosen, dialogs, states, toCatalog);
  // What the make list hears back: a recoloured picture is a new entry, so the list reads again.
  const madeContext: MakeContext = { recolour: { onMade: () => { list.changed(); list.pages.reload(); } } };
  // A tile's ⋯ menu: what the picture can become, then the keep lines.
  const alsoFor = (chosen: Entry[]): ItemAction[] => [
    ...(ways.onBuilt ? clipMenu(chosen.filter(list.isHere), dialogs) : []),
    ...makeActions(subjectsOf(chosen), madeContext, list.fail), ...keepFor(chosen)];
  return { ...dialogs, ...takes, ...exports, moreLike, alsoFor, keepFor, subjectsOf, madeContext, canCatalog: !!toCatalog,
    toCompare: (chosen: Entry[]) => dialogs.setComparing(chosen.map((item) => item.id)) };
}

export type Handoffs = ReturnType<typeof useHandoffs>;

// One clip of this project's: its frames picked into a frame set, or every frame taken as one.
function clipMenu(chosen: Entry[], dialogs: Dialogs): ItemAction[] {
  const clip = chosen.length === 1 && mediaOf(chosen[0]) === "video" ? chosen[0] : null;
  if (!clip) return [];
  const group = t("make from this clip");
  return [
    { id: "pick-frames", group, label: t("pick frames…"), desc: t("choose the frames worth keeping; they become a frame set"),
      icon: <IconFilm size="md" />, onPick: () => dialogs.setPicking(asRender(clip)) },
    { id: "every-frame", group, label: t("every frame as a set…"), desc: t("the clip's frames as they are, no picking"),
      icon: <IconFilm size="md" />, onPick: () => dialogs.setExtracting(asRender(clip)) },
  ];
}

// A tile's and the viewer's keep lines, under their head: the catalog (something made of the
// picture, or a kept sheet or animation assigned to a slot), and drop or restore.
function keepMenu(chosen: Entry[], dialogs: Dialogs, states: States, toCatalog: ((chosen: Entry[]) => boolean) | null): ItemAction[] {
  const one = chosen.length === 1 ? chosen[0] : null;
  const group = t("keep");
  return [
    ...(chosen.every(isPicture) && toCatalog ? [{ id: "catalog", group, label: t("add to the catalog…"), icon: <IconChecklist size="md" />, onPick: () => { toCatalog(chosen); } }] : []),
    ...(one && one.state === "kept" && (one.kind === "sheet" || one.kind === "animation")
      ? [{ id: "assign", group, label: t("assign to catalog…"), icon: <IconChecklist size="md" />, onPick: () => dialogs.setAssigning(one) }] : []),
    ...(one ? [{ id: "drop", group, label: one.state === "dropped" ? t("restore") : t("drop"),
      icon: one.state === "dropped" ? <IconUndo size="md" /> : <IconX size="md" />, onPick: () => { states.toggleDrop(one); } }] : []),
  ];
}
