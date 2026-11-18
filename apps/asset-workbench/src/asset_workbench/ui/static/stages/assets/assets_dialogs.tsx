// The dialogs the assets place opens over itself: export, compare, remove, build a frame set,
// extract a clip's frames, make for the catalog, assign to a slot and match size. What a picture can become
// (edit with a pipeline, change view, make moves) is the shell's to draw (app/session_dialogs.tsx).

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { ExportDialog } from "../../shared/exportdialog.js";
import { RemoveAssets } from "./remove_assets.js";
import { AssignDialog, assignedLine } from "../../shared/assign_dialog.js";
import { BuildSheet } from "../../shared/handoff.js";
import { MakeDialog, fromLibrary, fromRenders } from "../../shared/make_dialog.js";
import { ImportSheet } from "../build/framesource.js";
import { PickFramesDialog } from "./pick_frames.js";
import { CompareView } from "../../shared/compare_view.js";
import { MatchSizeDialog } from "../../shared/match_size.js";
import { t, tn } from "../../lib/i18n.js";
import { asRender } from "./use_handoffs.js";
import type { AssetsWays, Handoffs } from "./use_handoffs.js";
import type { AssetsList } from "./use_assets_list.js";
import type { States } from "./use_states.js";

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
      {removing && <RemoveAssets removing={removing} states={states} />}
    </>
  );
}

// On to compose and the catalog: a frame set, a clip's frames, something made of the pictures, a slot.
function HandoffDialogs({ list, handoffs, ways }: AssetsDialogsProps): JSX.Element {
  const { showBanner, isHere } = list;
  const { building, extracting, picking, makingFor, assigning, matching } = handoffs;
  const onBuilt = ways.onBuilt || (() => {});
  const isHeldRender = (item: AssetsList["all"][number]) => isHere(item) && item.state !== "kept";
  return (
    <>
      {building && <BuildSheet images={building} onClose={() => handoffs.setBuilding(null)}
        onBuilt={(result, then) => { handoffs.setBuilding(null); onBuilt(result, then); }} />}
      {extracting && <ImportSheet render={extracting} onClose={() => handoffs.setExtracting(null)}
        onDone={(result, stage = "pick") => { handoffs.setExtracting(null); onBuilt(result, stage); }} />}
      {picking && <PickFramesDialog render={picking} onClose={() => handoffs.setPicking(null)}
        onDone={(result, then) => { handoffs.setPicking(null); onBuilt(result, then); }} />}
      {makingFor && <MakeDialog pictures={[
          ...fromRenders(makingFor.filter(isHeldRender).map(asRender)),
          ...fromLibrary(makingFor.filter((i) => !isHeldRender(i))),
        ]} onClose={() => handoffs.setMakingFor(null)}
        onMade={(made) => { handoffs.setMakingFor(null); if (ways.onCatalog) ways.onCatalog(made); }} />}
      {assigning && <AssignDialog entry={assigning} onClose={() => handoffs.setAssigning(null)}
        onDone={(slots) => { handoffs.setAssigning(null); showBanner.done(assignedLine(slots)); }} />}
      {matching && <MatchSizeDialog ids={matching} onClose={() => handoffs.setMatching(null)}
        onMatched={(answer) => { showBanner.done(matchedLine(answer)); list.changed(); list.pages.reload(); }} />}
    </>
  );
}

// What a match made, and what was already at the height.
function matchedLine(answer: Answer<"matchPictures">): string {
  const made = tn(answer.made.length, "matched {n} picture", "matched {n} pictures");
  return answer.same.length ? t("{made}; {n} already at the height, left as is", { made, n: answer.same.length }) : made;
}

export function AssetsDialogs(props: AssetsDialogsProps): JSX.Element {
  return (
    <>
      <ChosenDialogs {...props} />
      <HandoffDialogs {...props} />
    </>
  );
}
