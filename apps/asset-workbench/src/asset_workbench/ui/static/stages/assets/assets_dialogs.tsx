// The dialogs the assets place opens over itself: export, compare, remove, build a frame set,
// extract a clip's frames, make for the catalog, edit, assign to a slot, change view and moves.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { ExportDialog } from "../../shared/exportdialog.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { AssignDialog } from "../../shared/assign_dialog.js";
import { BuildSheet } from "../../shared/handoff.js";
import { MakeDialog, fromLibrary, fromRenders } from "../../shared/make_dialog.js";
import { RotateDialog } from "../../shared/rotate_dialog.js";
import type { RotateSource } from "../../shared/rotate_model.js";
import { EditPicturesDialog } from "../../shared/edit_pictures.js";
import { ImportSheet } from "../build/framesource.js";
import { MovesDialog } from "../build/moves.js";
import { CompareView } from "../gallery_compare.js";
import { pictureSource } from "./assets_model.js";
import { removeWhat } from "./use_states.js";
import { asRender } from "./use_handoffs.js";
import type { AssetsWays, Handoffs, RenderRow } from "./use_handoffs.js";
import type { AssetsList } from "./use_assets_list.js";
import type { States } from "./use_states.js";

type BuiltResult = { name: string; notes?: string[] };
// build/framesource.js and build/moves.js are still JavaScript: their defaults (`render = null`,
// `onOpen = null`) read as null, so their props are named here.
type ImportSheetProps = { render: RenderRow; onClose: () => void; onDone: (result: BuiltResult, stage?: string) => void };
type MovesProps = { source: RotateSource; onClose: () => void; onOpen: ((result: BuiltResult, stage: string) => void) | null };
const Extract = ImportSheet as unknown as (props: ImportSheetProps) => JSX.Element;
const Moves = MovesDialog as unknown as (props: MovesProps) => JSX.Element;

type AssetsDialogsProps = { list: AssetsList; states: States; handoffs: Handoffs; ways: AssetsWays };

// Export, compare and remove: what is chosen, taken somewhere or let go.
function ChosenDialogs({ list, states, handoffs, ways }: AssetsDialogsProps): JSX.Element {
  const { all, marked } = list;
  const { exporting, comparing } = handoffs;
  const { removing } = states;
  return (
    <>
      {exporting && <ExportDialog count={exporting.length} onClose={() => handoffs.setExporting(null)}
        onZip={() => handoffs.exportZip(exporting)} onFolder={(to) => handoffs.exportFolder(exporting, to)}
        onContact={(knobs) => handoffs.exportContact(exporting, knobs)}
        onBuild={ways.onBuilt ? () => handoffs.toBuild(exporting) : undefined} />}
      {comparing && <CompareView items={all.filter((item) => comparing.includes(item.id)).map((item) => ({ ...item, src: api.library.imageUrl(item.id) }))}
        kept={new Set(all.filter((item) => item.state === "kept").map((item) => item.id))} onClose={() => handoffs.setComparing(null)}
        onKeep={(item, keep) => { states.setStateOf(all.filter((one) => one.id === item.id), keep ? "kept" : "to_review"); }}
        onStar={(item) => marked.apply([item.id], { starred: !item.starred })} />}
      {removing && <RemoveDialog
        what={removeWhat(removing)}
        action={removing.length === 1 ? t("remove for good") : t("remove {n} for good", { n: removing.length })}
        stays={t("A render's file is deleted from the game's renders folder. A file kept from elsewhere stays on disk; only the list forgets it.")}
        onConfirm={() => states.remove(removing)} onClose={() => states.setRemoving(null)} />}
    </>
  );
}

// On to compose and the catalog: a frame set, a clip's frames, something made of the pictures, a slot.
function HandoffDialogs({ list, handoffs, ways }: AssetsDialogsProps): JSX.Element {
  const { showBanner, isHere } = list;
  const { building, extracting, makingFor, editing, assigning } = handoffs;
  const onBuilt = ways.onBuilt || (() => {});
  const isHeldRender = (item: AssetsList["all"][number]) => isHere(item) && item.state !== "kept";
  return (
    <>
      {building && <BuildSheet images={building} onClose={() => handoffs.setBuilding(null)}
        onBuilt={(result, then) => { handoffs.setBuilding(null); onBuilt(result, then); }} />}
      {extracting && <Extract render={extracting} onClose={() => handoffs.setExtracting(null)}
        onDone={(result, stage = "pick") => { handoffs.setExtracting(null); onBuilt(result, stage); }} />}
      {makingFor && <MakeDialog pictures={[
          ...fromRenders(makingFor.filter(isHeldRender).map(asRender)),
          ...fromLibrary(makingFor.filter((i) => !isHeldRender(i))),
        ]} onClose={() => handoffs.setMakingFor(null)}
        onMade={(made) => { handoffs.setMakingFor(null); if (ways.onCatalog) ways.onCatalog(made); }} />}
      {editing && <EditPicturesDialog pictures={editing} onClose={() => handoffs.setEditing(null)} />}
      {assigning && <AssignDialog entry={assigning} onClose={() => handoffs.setAssigning(null)}
        onDone={(slots) => { handoffs.setAssigning(null); showBanner.done(tn(slots.length, "assigned to {n} slot in the catalog", "assigned to {n} slots in the catalog")); }} />}
    </>
  );
}

// More from one picture: its other views, and its moves.
function PictureDialogs({ list, handoffs, ways }: AssetsDialogsProps): JSX.Element {
  const { rotating, moving } = handoffs;
  const { onBuilt } = ways;
  return (
    <>
      {rotating && <RotateDialog onClose={() => handoffs.setRotating(null)} source={pictureSource(rotating, list.isHere(rotating))} />}
      {moving && <Moves onClose={() => handoffs.setMoving(null)}
        onOpen={onBuilt ? (result, stage) => { handoffs.setMoving(null); onBuilt({ notes: [], ...result }, stage); } : null}
        source={pictureSource(moving, list.isHere(moving))} />}
    </>
  );
}

export function AssetsDialogs(props: AssetsDialogsProps): JSX.Element {
  return (
    <>
      <ChosenDialogs {...props} />
      <HandoffDialogs {...props} />
      <PictureDialogs {...props} />
    </>
  );
}
