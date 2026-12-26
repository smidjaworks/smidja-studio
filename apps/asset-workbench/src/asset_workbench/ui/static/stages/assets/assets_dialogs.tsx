// The dialogs the assets place opens over itself: export, compare, remove, build a frame set,
// extract a clip's frames, make for the catalog, assign to a slot and match size. What a picture can become
// (edit with a pipeline, change view, make moves) is the shell's to draw (app/session_dialogs.tsx).

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { ContactSheetDialog } from "../../shared/contact_sheet.js";
import { FolderDialog } from "../../shared/exportdialog.js";
import { RemoveAssets } from "./remove_assets.js";
import { AssignDialog, assignedLine } from "../../shared/assign_dialog.js";
import { BuildSheet } from "../../shared/handoff.js";
import { MakeDialog, fromLibrary, fromRenders } from "../../shared/make_dialog.js";
import { ImportSheet } from "../build/framesource.js";
import { CompareView } from "../../shared/compare_view.js";
import { MatchSizeDialog } from "../../shared/match_size.js";
import { assetWhat } from "../../shared/asset_tile.js";
import { t, tn } from "../../lib/i18n.js";
import { asRender } from "./use_handoffs.js";
import { holdDecoded } from "./pick_from_clip.js";
import type { AssetsWays, Handoffs } from "./use_handoffs.js";
import type { AssetsList } from "./use_assets_list.js";
import type { States } from "./use_states.js";

type AssetsDialogsProps = { list: AssetsList; states: States; handoffs: Handoffs; ways: AssetsWays };

// Export, compare and remove: what is chosen, taken somewhere or let go.
function ChosenDialogs({ list, states, handoffs }: AssetsDialogsProps): JSX.Element {
  const { all } = list;
  const { contactFor, folderFor, comparing } = handoffs.is;
  const { removing } = states;
  return (
    <>
      {contactFor && <ContactSheetDialog onClose={() => handoffs.close("contactFor")} onContact={(knobs) => handoffs.exportContact(contactFor, knobs)}
        pictures={contactFor.map((item) => ({ id: item.id, render: item.render_id || "", name: item.label || assetWhat(item) }))} />}
      {folderFor && <FolderDialog count={folderFor.length} onClose={() => handoffs.close("folderFor")}
        onFolder={(to) => handoffs.exportFolder(folderFor, to)} />}
      {comparing && <CompareView items={all.filter((item) => comparing.includes(item.id)).map((item) => ({ ...item, src: api.library.imageUrl(item.id) }))}
        kept={new Set(all.filter((item) => item.state === "kept").map((item) => item.id))} onClose={() => handoffs.close("comparing")}
        onKeep={(item, keep) => { states.setStateOf(all.filter((one) => one.id === item.id), keep ? "kept" : "to_review"); }}
        onStar={(item) => { states.toggleStar(all.filter((one) => one.id === item.id)); }} />}
      {removing && <RemoveAssets removing={removing} states={states} />}
    </>
  );
}

// On to compose and the catalog: a frame set, a clip's frames, something made of the pictures, a slot.
function HandoffDialogs({ list, handoffs, ways }: AssetsDialogsProps): JSX.Element {
  const { showBanner, isHere } = list;
  const { building, extracting, makingFor, assigning, matching } = handoffs.is;
  const onBuilt = ways.onBuilt || (() => {});
  const isHeldRender = (item: AssetsList["all"][number]) => isHere(item) && item.state !== "kept";
  return (
    <>
      {building && <BuildSheet images={building} onClose={() => handoffs.close("building")}
        onBuilt={(result, then) => { handoffs.close("building"); onBuilt(result, then); }} />}
      {extracting && <ImportSheet render={extracting.render} onClose={() => handoffs.close("extracting")}
        onDone={(result, stage = "pick", start) => {
          handoffs.close("extracting");
          // Decoded on to pick (not the lane), the pick opens under the band that says what was
          // made, on the frames asked for.
          const held = start ? holdDecoded(extracting, result, start === "every") : Promise.resolve();
          held.catch(showBanner.error).finally(() => onBuilt(result, stage));
        }} />}
      {makingFor && <MakeDialog pictures={[
          ...fromRenders(makingFor.filter(isHeldRender).map(asRender)),
          ...fromLibrary(makingFor.filter((i) => !isHeldRender(i))),
        ]} onClose={() => handoffs.close("makingFor")}
        onMade={(made) => { handoffs.close("makingFor"); if (ways.onCatalog) ways.onCatalog(made); }} />}
      {assigning && <AssignDialog entry={assigning} onClose={() => handoffs.close("assigning")}
        onDone={(slots) => { handoffs.close("assigning"); showBanner.done(assignedLine(slots)); }} />}
      {matching && <MatchSizeDialog ids={matching} onClose={() => handoffs.close("matching")}
        onMatched={(answer) => matched(list, answer)} />}
    </>
  );
}

// What a match made, and what was already at the height.
function matchedLine(answer: Answer<"matchPictures">): string {
  const made = tn(answer.made.length, "matched {n} picture", "matched {n} pictures");
  return answer.same.length ? t("{made}; {n} already at the height, left as is", { made, n: answer.same.length }) : made;
}

// A match done: said, and what it made is in the list.
export function matched(list: AssetsList, answer: Answer<"matchPictures">): void {
  list.showBanner.done(matchedLine(answer));
  list.refresh();
}

export function AssetsDialogs(props: AssetsDialogsProps): JSX.Element {
  return (
    <>
      <ChosenDialogs {...props} />
      <HandoffDialogs {...props} />
    </>
  );
}
