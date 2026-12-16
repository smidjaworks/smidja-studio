// The assets' viewer: the lightbox over the rows in the order they are laid out, with keep, more
// like this, remove, history, the editor, what the picture can become (the make list, in its menu
// and its "make from this" block), the keep lines, marks, a clip's frames and a frame saved.

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { setHashParams } from "../../lib/route.js";
import { Lightbox } from "../../shared/lightbox.js";
import type { MarkChange } from "../../shared/lightbox_details.js";
import type { ClipBuildRange } from "../../shared/clip_player.js";
import type { ItemAction } from "../../shared/item_menu.js";
import type { MakeOffer } from "../../shared/make_block.js";
import type { KeptPicture, TurnTarget } from "../../shared/use_turn.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import { tagsOf } from "../../shared/filter_bar.js";
import { historyOf } from "./use_viewer.js";
import type { Viewer, ViewerItem } from "./use_viewer.js";
import { asRender, clipOf } from "./use_handoffs.js";
import type { Handoffs } from "./use_handoffs.js";
import type { AssetsList } from "./use_assets_list.js";
import type { States } from "./use_states.js";

type LightboxProps = Parameters<typeof Lightbox>[0];
// The viewer hands back the items it was given: the assets' rows with their src (their `created`
// is the server's date text where the viewer's type says a number, which it only shows).
type AssetsLightboxProps = Omit<LightboxProps, "items" | "onKeep" | "onMore" | "onDelete" | "historyOf" | "editorOf" | "alsoOf" | "makeOf" | "turnOf" | "onMark" | "suggestOf" | "onBuildClip" | "onImportClip"> & {
  items: ViewerItem[];
  onKeep: (item: ViewerItem) => void;
  onMore: (item: ViewerItem) => void;
  onDelete: (item: ViewerItem) => void;
  historyOf: (item: ViewerItem) => ReturnType<typeof historyOf>;
  editorOf: (item: ViewerItem) => { kind: string; id: string };
  alsoOf: (item: ViewerItem) => ItemAction[];
  makeOf: (item: ViewerItem) => MakeOffer;
  turnOf: (item: ViewerItem) => TurnTarget | null;
  onMark: (item: ViewerItem, change: MarkChange) => void;
  suggestOf: (item: ViewerItem) => { library_id: string };
  onBuildClip: (item: ViewerItem, range: ClipBuildRange) => void;
  onImportClip: (item: ViewerItem, range: ClipBuildRange) => void;
};
const AssetsLightbox = Lightbox as unknown as (props: AssetsLightboxProps) => JSX.Element;

type AssetsViewerProps = { list: AssetsList; viewer: Viewer; states: States; handoffs: Handoffs };

const isStill = (item: ViewerItem): boolean => isPicture(item) && (!item.kind || item.kind === "still");

// A still is turned on the stage (the quick turn); only a kept one is replaced in its place.
function turnTarget(item: ViewerItem, onKept: (kept: KeptPicture) => void, onEditor: () => void): TurnTarget | null {
  if (!isStill(item)) return null;
  return {
    id: item.id, label: item.label || t("this picture"), onKept, onEditor,
    replaceWhy: item.state === "kept" ? null : t("only a kept asset is replaced; keep it first, or save as a new asset"),
  };
}

export function AssetsViewer({ list, viewer, states, handoffs }: AssetsViewerProps): JSX.Element {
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
  // The edit page of one picture takes the place, the viewer's address left as it is, so going
  // back (or Back) finds the viewer open on the picture again.
  const editPage = (item: ViewerItem) => { setHashParams({ edit: item.id }, { push: true }); };
  return (
    <AssetsLightbox items={items} index={at} place="assets"
      onIndex={viewer.setOpen} onClose={() => viewer.setOpen(null)}
      onKeep={(item) => { states.toggleKeep(item); }} kept={items[at].state === "kept"}
      onMore={handoffs.moreLike}
      onDelete={(item) => states.setRemoving([item])}
      historyOf={(item) => historyOf(item, isHere(item))}
      editorOf={(item) => ({ kind: "library", id: item.id })}
      alsoOf={(item) => handoffs.keepFor([item]).filter((action) => action.id !== "catalog")}
      makeOf={(item) => ({
        subjects: handoffs.subjectsOf([item]),
        context: { ...handoffs.madeContext, again: handoffs.againOf(item) },
        onCatalog: handoffs.canCatalog && isPicture(item) ? () => { handoffs.toCatalog([item]); } : null,
        onEdit: isStill(item) ? () => editPage(item) : null,
      })}
      turnOf={(item) => turnTarget(item, turned, () => editPage(item))}
      onMark={(item, change) => marked.apply([item.id], change)}
      suggestOf={(item) => ({ library_id: item.id })}
      onBuildClip={clipTo(true)} onImportClip={clipTo(false)}
      onFrameSaved={() => { showBanner.done(t("saved the frame; it waits for review")); changed(); pages.reload(); }}
      knownTags={knownTags} />
  );
}
