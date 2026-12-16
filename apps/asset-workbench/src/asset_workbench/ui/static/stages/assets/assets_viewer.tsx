// An asset opened in the window (shared/viewer_page.tsx): the lightbox as a page over the rows in
// the order they are laid out, with keep, more like this, remove, history, the editor, marks, a
// clip's frames and a frame saved; under a picture its edits, and the bar that asks for one more.
// Its sides (picture_sides.tsx), its moves (picture_moves.tsx) and its colours (picture_colours.tsx)
// are views of the same page.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { clamp } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { handle } from "../../lib/keymap.js";
import { setHashParams } from "../../lib/route.js";
import { Segmented } from "../../ui/toggles.js";
import { AskBar } from "../../shared/ask_bar.js";
import { assetWhat } from "../../shared/asset_tile.js";
import { Lightbox } from "../../shared/lightbox.js";
import type { LightboxPage } from "../../shared/lightbox.js";
import { KeepButton } from "../../shared/lightbox_details.js";
import { editPicture } from "../../shared/make_list.js";
import { Thumb } from "../../shared/thumb.js";
import { useViewerKeys } from "../../shared/viewer_shell.js";
import type { MarkChange } from "../../shared/lightbox_details.js";
import type { ClipBuildRange } from "../../shared/clip_player.js";
import type { ItemAction } from "../../shared/item_menu.js";
import type { KeptPicture, TurnTarget } from "../../shared/use_turn.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import { tagsOf } from "../../shared/filter_bar.js";
import { historyOf } from "./use_viewer.js";
import type { PictureView, Viewer, ViewerItem } from "./use_viewer.js";
import { makeSubject } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import { forgetAsk, noteAsk } from "./beside.js";
import { ColoursView } from "./picture_colours.js";
import { MovesView } from "./picture_moves.js";
import { countMoves } from "./picture_moves_model.js";
import { SidesView } from "./picture_sides.js";
import { countSides } from "./picture_sides_model.js";
import { usePicturePage } from "./use_picture_page.js";
import type { PicturePage } from "./use_picture_page.js";
import { asRender, clipOf } from "./use_handoffs.js";
import type { AssetsWays, Handoffs } from "./use_handoffs.js";
import type { AssetsList } from "./use_assets_list.js";
import type { States } from "./use_states.js";

type LightboxProps = Parameters<typeof Lightbox>[0];
// The viewer hands back the items it was given: the assets' rows with their src (their `created`
// is the server's date text where the viewer's type says a number, which it only shows).
type AssetsLightboxProps = Omit<LightboxProps, "items" | "onKeep" | "onMore" | "onDelete" | "historyOf" | "editorOf" | "alsoOf" | "turnOf" | "onMark" | "suggestOf" | "onBuildClip" | "onImportClip"> & {
  items: ViewerItem[];
  onKeep: (item: ViewerItem) => void;
  onMore: (item: ViewerItem) => void;
  onDelete: (item: ViewerItem) => void;
  historyOf: (item: ViewerItem) => ReturnType<typeof historyOf>;
  editorOf: (item: ViewerItem) => { kind: string; id: string };
  alsoOf: (item: ViewerItem) => ItemAction[];
  turnOf: (item: ViewerItem) => TurnTarget | null;
  onMark: (item: ViewerItem, change: MarkChange) => void;
  suggestOf: (item: ViewerItem) => { library_id: string };
  onBuildClip: (item: ViewerItem, range: ClipBuildRange) => void;
  onImportClip: (item: ViewerItem, range: ClipBuildRange) => void;
};
const AssetsLightbox = Lightbox as unknown as (props: AssetsLightboxProps) => JSX.Element;

type AssetsViewerProps = { list: AssetsList; viewer: Viewer; states: States; handoffs: Handoffs; onBuilt: AssetsWays["onBuilt"] };

const isStill = (item: ViewerItem): boolean => isPicture(item) && (!item.kind || item.kind === "still");

// A still is turned on the stage (the quick turn); only a kept one is replaced in its place.
function turnTarget(item: ViewerItem, onKept: (kept: KeptPicture) => void): TurnTarget | null {
  if (!isStill(item)) return null;
  return {
    id: item.id, label: item.label || t("this picture"), onKept,
    replaceWhy: item.state === "kept" ? null : t("only a kept asset is replaced; keep it first, or save as a new asset"),
  };
}

// The views of a picture, each with how many it has.
function PictureViews({ view, page, onView }: { view: PictureView; page: PicturePage; onView: (view: PictureView) => void }): JSX.Element {
  const counted = (name: string, count: number): Children => <>{name}{count > 0 && <span class="n"> {count}</span>}</>;
  const options: [PictureView, Children][] = [["picture", t("picture")], ["sides", counted(t("sides"), page.data ? countSides(page.data) : 0)],
    ["moves", counted(t("moves"), page.data ? countMoves(page.data) : 0)], ["colours", t("colours")]];
  return <Segmented label={t("the picture's views")} className="cat-views" value={view} options={options} onChange={onView} />;
}

// What the picture is an edit of and its edits, the one shown marked, with what is on its way.
function EditsLine({ page, onOpen }: { page: PicturePage; onOpen: (entry: Entry) => void }): JSX.Element | null {
  const { item, data } = page;
  const coming = page.coming.filter((one) => !one.side && !one.move);
  const edits = data?.edits ?? [];
  if (!data || (!edits.length && !coming.length)) return null;
  const first = data.source ?? data.picture;
  const row = [first, ...edits.filter((edit) => edit.id !== first.id)];
  return (
    <div class="takes-line" role="group" aria-label={t("its edits")}>
      {row.map((one) => <button type="button" key={one.id} class={"pic-take" + (one.id === item.id ? " on" : "")} aria-pressed={one.id === item.id}
        aria-label={one.id === first.id ? t("the picture the edits are of") : assetWhat(one)} title={one.prompt || undefined} onClick={() => onOpen(one)}>
        <Thumb src={api.library.thumbUrl(one.id, 160)} alt="" /></button>)}
      {coming.map((one) => <span key={one.key} class="pic-take wait" role="status">{one.status === "running" ? t("rendering") : t("waiting")}</span>)}
      <span class="hint">{tn(edits.length, "{n} edit", "{n} edits")}{data.source && " · " + t("hold space to compare")}</span>
    </div>
  );
}

// The bar of the picture view: what should change on it.
function PictureAsk({ list, item }: { list: AssetsList; item: Entry }): JSX.Element {
  const picture = editPicture(makeSubject(item, list.isHere(item)));
  return <AskBar key={item.id} pictures={[picture]} onBack={null}
    heard={{ onAsked: (id, total) => noteAsk({ id, sources: [item.id], total }), onMade: () => {}, onGone: forgetAsk }} />;
}

// The other views' keys: back, the next picture, keep and the star.
function usePageKeys({ viewer, states }: AssetsViewerProps, item: ViewerItem, isActive: boolean): void {
  const own = handle("viewer", { keep: () => { states.toggleKeep(item); }, star: () => { states.toggleStar([item]); } });
  const go = (by: number) => viewer.setOpen(clamp(viewer.at + by, 0, viewer.items.length - 1));
  useViewerKeys({ onClose: () => viewer.setOpen(null), step: go, active: isActive, inPlace: true, keys: own });
}

// The picture opened in the window: its views, in the assets' place (in the window canvas
// 2026-12-16, row p). A clip, a track or a sheet has the first view alone, and no bar.
export function AssetsViewer(props: AssetsViewerProps): JSX.Element {
  const { list, viewer, states, handoffs, onBuilt } = props;
  const item = viewer.items[viewer.at];
  const isPage = isStill(item);
  const view: PictureView = isPage ? viewer.view : "picture";
  const page = usePicturePage(list, viewer, item, isPage);
  usePageKeys(props, item, view !== "picture");
  const onClose = () => viewer.setOpen(null);
  const onEditor = () => editPage(item);
  // A clip has no views, so its own page is opened on the first.
  const openClip = (clip: Entry) => { viewer.openEntry(clip); setHashParams({ view: null }); };
  const title = item.label || assetWhat(item);
  const views = isPage && <PictureViews view={view} page={page} onView={(next) => viewer.openView(item, next)} />;
  const actions = <>
    <KeepButton isKept={item.state === "kept"} onKeep={() => { states.toggleKeep(item); }} />
    {isPage && <button type="button" class="btn text" onClick={onEditor}>{t("open in the editor →")}</button>}
  </>;
  const count = t("{n} of {count}", { n: viewer.at + 1, count: viewer.items.length });
  const frame = { label: t("image details"), title, count, views, actions, onBack: onClose };
  if (view === "sides") return <SidesView key={item.id} list={list} page={page} frame={frame} onOpen={viewer.openEntry} />;
  if (view === "moves") return <MovesView key={item.id} list={list} page={page} frame={frame} onOpen={onBuilt ?? null} onClip={openClip} />;
  if (view === "colours") return <ColoursView key={item.id} list={list} item={item} frame={frame} />;
  return <PictureStage list={list} viewer={viewer} states={states} handoffs={handoffs} parts={{
    title, views, actions, again: handoffs.againOf(item),
    under: isPage && <EditsLine page={page} onOpen={viewer.openEntry} />, foot: isPage && <PictureAsk list={list} item={item} />,
  }} />;
}

// The edit page of one picture takes the place, the picture's address left as it is, so going
// back (or Back) finds it open again.
const editPage = (item: Entry) => { setHashParams({ edit: item.id }, { push: true }); };

function PictureStage({ list, viewer, states, handoffs, parts }: Omit<AssetsViewerProps, "onBuilt"> & { parts: LightboxPage }): JSX.Element {
  const { showBanner, isHere, marked, counts, all, pages, changed } = list;
  const { items, at } = viewer;
  const knownTags = [...new Set([...counts.tags.map(([tag]) => tag), ...all.flatMap(tagsOf)])];
  // A clip's frames picked (pick frames…, which takes the address while the viewer is still open
  // on the clip), or every frame taken as a set (the import sheet).
  const clipTo = (isPicking: boolean) => (item: ViewerItem, range: ClipBuildRange) => {
    if (!isHere(item)) { showBanner(t("only this project's renders build a frame set")); return; }
    if (isPicking) handoffs.pickClip(clipOf(item, range));
    viewer.setOpen(null);
    if (!isPicking) handoffs.open("extracting", { ...asRender(item), range });
  };
  // A picture kept as a new asset, or replaced: the list reads again (the viewer stays on what it shows).
  const turned = () => { changed(); pages.reload(); };
  return (
    <AssetsLightbox items={items} index={at} place="assets" page={parts}
      onIndex={viewer.setOpen} onClose={() => viewer.setOpen(null)}
      onKeep={(item) => { states.toggleKeep(item); }} kept={items[at].state === "kept"}
      onMore={handoffs.moreLike}
      onDelete={(item) => states.setRemoving([item])}
      historyOf={(item) => historyOf(item, isHere(item))}
      editorOf={(item) => ({ kind: "library", id: item.id })}
      alsoOf={(item) => handoffs.keepFor([item])}
      turnOf={(item) => turnTarget(item, turned)}
      onMark={(item, change) => marked.apply([item.id], change)}
      suggestOf={(item) => ({ library_id: item.id })}
      onBuildClip={clipTo(true)} onImportClip={clipTo(false)}
      onFrameSaved={() => { showBanner.done(t("saved the frame; it waits for review")); changed(); pages.reload(); }}
      knownTags={knownTags} />
  );
}
