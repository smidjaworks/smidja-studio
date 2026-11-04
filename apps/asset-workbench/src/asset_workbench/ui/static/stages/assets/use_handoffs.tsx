// What the assets place hands on: to compose (a frame set built or a clip's frames), the catalog,
// an edit, a comparison, a change of view, moves, an export, a slot. Each holds the rows it opened
// a dialog for; the dialogs are assets_dialogs.tsx.

import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { IconChecklist, IconCompass, IconFilm, IconUndo, IconWand, IconX } from "../../ui/icons.js";
import { saveBlob } from "../../lib/download.js";
import { isPicture, mediaOf } from "../../shared/pipeline_kind.js";
import { countText } from "../../shared/assets_search.js";
import type { ContactSheet } from "../../shared/exportdialog.js";
import type { ItemAction } from "../../shared/item_menu.js";
import type { ClipBuildRange } from "../../shared/clip_player.js";
import { offerPrompt } from "../../state/prompt_offer.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";
import type { States } from "./use_states.js";

// A row as the render routes take it (build, compare, edit, the viewer's history): its render's id.
export type RenderRow = Omit<Entry, "id"> & { id: string; src: string; range?: ClipBuildRange };
export const asRender = (item: Entry): RenderRow => ({ ...item, id: item.render_id || "", src: api.library.imageUrl(item.id) });

export type AssetsWays = {
  onBuilt?: ((result: { name: string; notes?: string[] }, then: string) => void) | null;
  onCatalog?: ((made: { kind: string; id: string; name: string }) => void) | null;
  onToPrompts?: (() => void) | null;
};

// The dialogs open, by the rows they were opened for.
function useDialogs() {
  const [building, setBuilding] = useState<RenderRow[] | null>(null);
  const [extracting, setExtracting] = useState<RenderRow | null>(null);
  const [makingFor, setMakingFor] = useState<Entry[] | null>(null);
  const [editing, setEditing] = useState<RenderRow[] | null>(null);
  const [rotating, setRotating] = useState<Entry | null>(null);
  const [moving, setMoving] = useState<Entry | null>(null);
  const [comparing, setComparing] = useState<string[] | null>(null);
  const [exporting, setExporting] = useState<Entry[] | null>(null);
  const [assigning, setAssigning] = useState<Entry | null>(null);
  return { building, setBuilding, extracting, setExtracting, makingFor, setMakingFor, editing, setEditing, rotating, setRotating,
    moving, setMoving, comparing, setComparing, exporting, setExporting, assigning, setAssigning };
}

export type Dialogs = ReturnType<typeof useDialogs>;

// On to a frame set, the catalog, an edit; each leaves out what it cannot take, saying why.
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
    if (!pictures.length && clips.length === 1) { dialogs.setExtracting(asRender(clips[0])); return true; }
    const taken = only(renders, isPicture, t("a frame set is made of pictures; choose a clip on its own to extract its frames"));
    if (taken.length) dialogs.setBuilding(taken.map(asRender));
    return taken.length > 0;
  };
  const toCatalog = (chosen: Entry[]) => {
    const pictures = only(chosen, isPicture, t("the catalog takes pictures"));
    if (pictures.length) dialogs.setMakingFor(pictures);
    return pictures.length > 0;
  };
  const toEdit = (chosen: Entry[]) => {
    const pictures = only(only(chosen, isHere, t("an edit takes this project's renders")), isPicture, t("an edit takes pictures"));
    if (pictures.length) dialogs.setEditing(pictures.map(asRender));
    return pictures.length > 0;
  };
  return { only, toBuild, toCatalog, toEdit };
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
    offerPrompt({ label: t("More like seed {seed}", { seed: item.seed ?? "" }), prompt: item.prompt });
    if (ways.onToPrompts) ways.onToPrompts();
  };
  const alsoFor = (chosen: Entry[]) => alsoMenu(chosen, list, dialogs, states, { toEdit: takes.toEdit, toCatalog: ways.onCatalog ? takes.toCatalog : null });
  return { ...dialogs, ...takes, ...exports, moreLike, alsoFor, toCompare: (chosen: Entry[]) => dialogs.setComparing(chosen.map((item) => item.id)) };
}

export type Handoffs = ReturnType<typeof useHandoffs>;

type AlsoTakes = { toEdit: (chosen: Entry[]) => boolean; toCatalog: ((chosen: Entry[]) => boolean) | null };

// A tile's and the viewer's further ways: edit, change view, moves, the catalog, a slot, drop.
function alsoMenu(chosen: Entry[], { isHere }: AssetsList, dialogs: Dialogs, states: States, takes: AlsoTakes): ItemAction[] {
  const one = chosen.length === 1 ? chosen[0] : null;
  const isPictureOne = !!one && isPicture(one);
  const toCatalog = takes.toCatalog;
  return [
    ...(chosen.every((i) => isHere(i) && isPicture(i)) ? [{ id: "edit", label: t("edit with a pipeline…"), icon: <IconWand size="md" />, onPick: () => { takes.toEdit(chosen); } }] : []),
    ...(one && isPictureOne ? [{ id: "rotate", label: t("change view…"), icon: <IconCompass size="md" />, onPick: () => dialogs.setRotating(one) }] : []),
    ...(one && isPictureOne ? [{ id: "moves", label: t("make moves…"), icon: <IconFilm size="md" />, onPick: () => dialogs.setMoving(one) }] : []),
    ...(chosen.every(isPicture) && toCatalog ? [{ id: "catalog", label: t("add to the catalog…"), icon: <IconChecklist size="md" />, onPick: () => { toCatalog(chosen); } }] : []),
    ...(one && one.state === "kept" && (one.kind === "sheet" || one.kind === "animation")
      ? [{ id: "assign", label: t("add to catalog…"), icon: <IconChecklist size="md" />, onPick: () => dialogs.setAssigning(one) }] : []),
    ...(one ? [{ id: "drop", label: one.state === "dropped" ? t("restore") : t("drop"),
      icon: one.state === "dropped" ? <IconUndo size="md" /> : <IconX size="md" />, onPick: () => { states.toggleDrop(one); } }] : []),
  ];
}
