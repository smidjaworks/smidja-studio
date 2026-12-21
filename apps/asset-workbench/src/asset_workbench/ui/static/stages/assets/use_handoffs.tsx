// What the assets place hands on: to compose (a frame set built or a clip's frames), the catalog,
// a comparison, an export (its menu's ways), a slot, match size (shared/match_size.tsx); and what a picture can become, which is the make list's
// (shared/make_list.tsx: edit, in the ask bar; colours, a view of the picture's page; sides and
// moves are a character's), the same rows on a tile's menu, the viewer and the selection bar. Each
// hand-off holds the rows it opened a dialog for; the dialogs are assets_dialogs.tsx.

import { useOpen } from "../../lib/hooks.js";
import type { Opened } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { IconChecklist, IconFilm, IconUndo, IconX } from "../../ui/icons.js";
import { saveBlob } from "../../lib/download.js";
import { isPicture, mediaOf } from "../../shared/pipeline_kind.js";
import { countText } from "../../shared/assets_search.js";
import { pickExportFolder } from "../../shared/exportdialog.js";
import type { ContactSheet, ExportWay } from "../../shared/exportdialog.js";
import type { ItemAction } from "../../shared/item_menu.js";
import { makeActions } from "../../shared/make_list.js";
import type { MakeAgain, MakeContext } from "../../shared/make_list.js";
import type { MakeSubject } from "../../shared/make_list.js";
import type { ClipBuildRange } from "../../shared/clip_player.js";
import { makeSubject, pictureSource, whyNotAgain } from "./assets_model.js";
import { useAgain } from "./use_again.js";
import { usePickFromClip } from "./pick_from_clip.js";
import type { ClipToPick } from "./pick_from_clip.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";
import type { States } from "./use_states.js";
import type { Viewer } from "./use_viewer.js";

// A row as the render routes take it (build, compare, edit, the viewer's history): its render's id.
export type RenderRow = Omit<Entry, "id"> & { id: string; src: string; range?: ClipBuildRange };
export const asRender = (item: Entry): RenderRow => ({ ...item, id: item.render_id || "", src: api.library.imageUrl(item.id) });

// One asset's "more like this": its label and words (a track's lyrics too), its picture, the
// pipeline that made it (`workflow`), what it is (`media`), its seed as said, and the asset itself
// (`asset`), whose settings and start picture are asked of the server.
export type MoreLike = {
  label: string; prompt: string; own?: string; lyrics?: string; picture?: { render?: string; library?: string; name?: string } | null;
  workflow?: string | null; media?: string | null; seed?: string; asset?: { render?: string; library?: string };
};
// Where its row will land: the pipeline, and the tab (the viewer's "more like this" tab says it).
export type MoreTo = { pipeline: string; tab: string };

export type AssetsWays = {
  onBuilt?: ((result: { name: string; notes?: string[] }, then: string) => void) | null;
  // `view`: the character's view the catalog opens on; `isNew` false: nothing was made, it is shown.
  onCatalog?: ((made: { kind: string; id: string; name: string; view?: "sides" | "moves"; isNew?: boolean }) => void) | null;
  // "more like this": one row per asset, each to the prompts step of the pipeline that made it.
  onToPrompts?: ((rows: MoreLike[]) => void) | null;
  // Where one asset's row would land, as the viewer says it.
  moreTo?: ((row: MoreLike) => MoreTo) | null;
  // A frame set of the *frame sets* chip opened in edit.
  onOpenSet?: ((opened: { project_path: string; set: string; sheet?: string }) => void) | null;
};

// The dialogs open, each on the rows it was opened for.
type OpenDialogs = {
  // The dialog that builds a frame set: another order, the check they match (*other ways…*).
  building: RenderRow[];
  // The bar in the selection bar's place that builds a frame set of the pictures selected.
  buildingBar: true;
  // Decode frames…: the clip (with the range its player handed over) and its row.
  extracting: ClipToPick;
  makingFor: Entry[];
  comparing: string[];
  // Export's two ways that ask: a contact sheet, and in a browser the folder to copy into.
  contactFor: Entry[];
  folderFor: Entry[];
  assigning: Entry;
  // The ask bar in the selection bar's place: what should change on the pictures selected.
  asking: true;
  // Two pictures in the bar: the one that is the measure, and the one made as tall, by id.
  matchingTwo: [string, string];
  // The pictures matched to one height in the match size dialog, by id.
  matching: string[];
};

export type Dialogs = Opened<OpenDialogs>;

// A clip's frames picked: decoded into a new set, which the pick step opens on (pick_from_clip.ts).
type PickClip = (clip: ClipToPick) => void;
// The clip a row is: its render (with the range its player handed over), and the row, to open again.
export const clipOf = (item: Entry, range?: ClipBuildRange): ClipToPick => ({ render: { ...asRender(item), range }, entry: item.id });

// The pictures the build bar makes a frame set of: this project's pictures selected, in the order
// they were selected (the order the frames arrive in, numbered on their tiles).
export function buildOrder(list: AssetsList): Entry[] {
  const byId = new Map(list.marked.bulk.items.map((item) => [item.id, item]));
  return [...list.marked.selected].flatMap((id) => byId.get(id) ?? []).filter((item) => list.isHere(item) && isPicture(item));
}

// Selected first, in the order they were, then the rest as given.
function inPickOrder(chosen: Entry[], selected: ReadonlySet<string>): Entry[] {
  const order = [...selected];
  const at = (item: Entry) => { const index = order.indexOf(item.id); return index < 0 ? order.length : index; };
  return [...chosen].sort((a, b) => at(a) - at(b));
}

// On to a frame set or the catalog; each leaves out what it cannot take, saying why.
function useTakes(list: AssetsList, dialogs: Dialogs, pickClip: PickClip) {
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
    if (!pictures.length && clips.length === 1) { pickClip(clipOf(clips[0])); return true; }
    const taken = only(renders, isPicture, t("a frame set is made of pictures; choose a clip on its own to extract its frames"));
    // They are selected, so the bar builds them (shared/build_bar.tsx) in the order they were.
    if (taken.length) {
      list.marked.selectOnly(inPickOrder(taken, list.marked.selected).map((item) => item.id));
      dialogs.close("asking");
      dialogs.open("buildingBar", true);
    }
    return taken.length > 0;
  };
  const toCatalog = (chosen: Entry[]) => {
    const pictures = only(chosen, isPicture, t("the catalog takes pictures"));
    if (pictures.length) dialogs.open("makingFor", pictures);
    return pictures.length > 0;
  };
  const toMatch = (chosen: Entry[]) => {
    const pictures = only(chosen, isPicture, t("match size takes pictures"));
    // Two are matched in the bar: the first one picked is the measure.
    const picked = [...list.marked.selected].filter((id) => pictures.some((item) => item.id === id));
    if (pictures.length === 2 && picked.length === 2) { dialogs.open("matchingTwo", [picked[0], picked[1]]); return; }
    if (pictures.length) dialogs.open("matching", pictures.map((item) => item.id));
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

// Export's menu (shared/exportdialog.tsx): a zip at once, a folder from the system's window (typed in
// a browser), a contact sheet through its dialog.
function useExportWays(exports: ReturnType<typeof useExports>, dialogs: Dialogs) {
  const exportAs = (way: ExportWay, chosen: Entry[]) => {
    if (way === "zip") { void exports.exportZip(chosen); return; }
    if (way === "contact") { dialogs.open("contactFor", chosen); return; }
    const picked = pickExportFolder();
    if (!picked) { dialogs.open("folderFor", chosen); return; }
    void picked.then((folder) => (folder ? exports.exportFolder(chosen, folder) : null));
  };
  return exportAs;
}

export function useHandoffs(list: AssetsList, viewer: Viewer, states: States, ways: AssetsWays) {
  const dialogs = useOpen<OpenDialogs>();
  const pickClip = usePickFromClip(ways.onBuilt, list.showBanner);
  const takes = useTakes(list, dialogs, pickClip);
  const exports = useExports(list, takes.only);
  const exportAs = useExportWays(exports, dialogs);
  // One row per asset with words; those without are left out, saying why.
  const moreLike = (chosen: Entry | Entry[]) => {
    const rows = takes.only([chosen].flat(), (item) => !!item.prompt, t("no recorded prompt to make more of"));
    if (rows.length) ways.onToPrompts?.(rows.map((item) => moreLikeOf(item, list.isHere(item))));
  };
  const moreTo = (item: Entry) => (ways.moreTo && item.prompt ? ways.moreTo(moreLikeOf(item, list.isHere(item))) : null);
  const toCatalog = ways.onCatalog ? takes.toCatalog : null;
  // The rows as the make list reads them, and a row's keep lines.
  const subjectsOf = (chosen: Entry[]): MakeSubject[] => chosen.map((item) => makeSubject(item, list.isHere(item)));
  const keepFor = (chosen: Entry[]) => keepMenu(chosen, dialogs, states, toCatalog);
  // What the make list hears back: a recoloured picture is a new entry, so the list reads again.
  // The pictures an edit is asked of are the selection, so the menu, the viewer and the bar agree.
  const again = useAgain(list);
  const rowsOf = (subjects: MakeSubject[]): Entry[] => {
    const keys = new Set(subjects.map((subject) => subject.key));
    return list.all.filter((item) => keys.has(subjectsOf([item])[0].key));
  };
  const ask = (subjects: MakeSubject[]) => {
    list.marked.selectOnly(rowsOf(subjects).map((item) => item.id));
    dialogs.close("buildingBar");
    dialogs.open("asking", true);
  };
  // Its colours are a view of the picture's page; its sides and moves are a character's (plain).
  const colours = (subject: MakeSubject) => rowsOf([subject]).slice(0, 1).forEach((item) => viewer.openView(item, "colours"));
  const madeContext: MakeContext = { edit: ask, colours, plain: true };
  // One more of a row, asked as it was: from the menu, its key and the viewer.
  const againOf = (item: Entry): MakeAgain => ({ why: whyNotAgain(item), open: () => { again(item); }, words: (prompt) => { again(item, prompt); } });
  // What a tile's menu says the rows can become (asset_menu.tsx).
  const makesFor = (chosen: Entry[]): ItemAction[] => [
    ...(ways.onBuilt ? clipMenu(chosen.filter(list.isHere), dialogs) : []),
    ...makeActions(subjectsOf(chosen), madeContext, list.fail)];
  return { ...dialogs, ...takes, ...exports, exportAs, pickClip, moreLike, moreTo, canMoreLike: !!ways.onToPrompts, makesFor, keepFor, subjectsOf, againOf, madeContext, canCatalog: !!toCatalog, canBuild: !!ways.onBuilt,
    toCompare: (chosen: Entry[]) => dialogs.open("comparing", chosen.map((item) => item.id)) };
}

export type Handoffs = ReturnType<typeof useHandoffs>;

// An asset's "more like this": its words, and the picture as the row's source for a pipeline that
// takes one. Its seed stays behind: another seed is what "more like" is.
function moreLikeOf(item: Entry, isHere: boolean): MoreLike {
  const { render, library, name } = pictureSource(item, isHere);
  const params = item.params || {};
  const sung = (item as { lyrics?: unknown }).lyrics;
  const lyrics = typeof sung === "string" && sung ? sung : undefined;
  const seed = item.seed != null ? t("seed {seed}", { seed: item.seed }) : undefined;
  return { label: t("More like seed {seed}", { seed: item.seed ?? "" }), prompt: item.prompt || "", own: item.prompt || "", lyrics,
    picture: isPicture(item) ? { render, library, name } : null, workflow: (params.workflow as string | undefined) ?? null, media: mediaOf(item), seed,
    asset: render ? { render } : { library } };
}

// One clip of this project's: decode frames… (TODO canvas 2026-12-19, item 5), one entry in place
// of pick frames… and every frame as a set…; its dialog asks which frames the pick starts with.
function clipMenu(chosen: Entry[], dialogs: Dialogs): ItemAction[] {
  const clip = chosen.length === 1 && mediaOf(chosen[0]) === "video" ? chosen[0] : null;
  if (!clip) return [];
  return [{ id: "decode-frames", group: t("make from this clip"), label: t("decode frames…"),
    desc: t("the clip's frames into a frame set, then on to pick"),
    icon: <IconFilm size="md" />, onPick: () => dialogs.open("extracting", clipOf(clip)) }];
}

// A tile's and the viewer's keep lines, under their head: the catalog (something made of the
// picture, or a kept sheet or animation assigned to a slot), and drop or restore.
function keepMenu(chosen: Entry[], dialogs: Dialogs, states: States, toCatalog: ((chosen: Entry[]) => boolean) | null): ItemAction[] {
  const one = chosen.length === 1 ? chosen[0] : null;
  const group = t("keep");
  return [
    ...(chosen.every(isPicture) && toCatalog ? [{ id: "catalog", group, label: t("add to the catalog…"), icon: <IconChecklist size="md" />, onPick: () => { toCatalog(chosen); } }] : []),
    ...(one && one.state === "kept" && (one.kind === "sheet" || one.kind === "animation")
      ? [{ id: "assign", group, label: t("assign to catalog…"), icon: <IconChecklist size="md" />, onPick: () => dialogs.open("assigning", one) }] : []),
    ...(one ? [{ id: "drop", group, label: one.state === "dropped" ? t("restore") : t("drop"),
      icon: one.state === "dropped" ? <IconUndo size="md" /> : <IconX size="md" />, onPick: () => { states.toggleDrop(one); } }] : []),
  ];
}
