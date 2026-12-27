// The offer, once, to fold a set made the old way into the set it came from (sets and characters
// canvas 2026-11-22, A1): a remove-background, resize or normalise used to make a new set
// ("fox-nobg"); now it is the set's next version. The band stands under the set bar while such a
// set is open: *fold into fox as v7* (v7–v9 for a set with versions of its own) copies its versions
// in as those, moves what named it (the catalog's links, its sheets, its scene) to fox, and removes
// it. What cannot come along (hand work not saved, a scene when fox has one) is asked about first,
// in the shared RemoveDialog; with nothing to lose it is one press. *keep it as a set* is
// remembered, and the band is not offered again. The offer is the server's (`fold` on the set's row).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { tx, t, tn, tw, w } from "../../lib/i18n.js";
import type { SetRow } from "./build_setbar.js";

type Left = Answer<"leftByFold">;
type FoldBandProps = { set: SetRow; onDone: () => void };

// What a fold may leave, the labels marked words, drawn with tw().
const LEFT_ROWS: ReadonlyArray<[keyof Left, string]> = [
  ["hand_work", w("frames with hand work not saved")],
  ["scenes", w("composed scene")],
  ["pictures", w("added pictures")],
];

const leftRows = (left: Left): [string, number][] =>
  LEFT_ROWS.filter(([field]) => left[field] > 0).map(([field, label]): [string, number] => [tw(label), left[field]]);

// "v7", or "v7–v9" for more than one.
const versionsText = (first: number, last: number): string => (first === last ? `v${first}` : `v${first}–v${last}`);

// The set folded, once it is: what it says, from what the server did.
async function foldSet(name: string): Promise<string> {
  const { folded } = await api.build.fold(name, "fold");
  if (!folded) return "";
  const { versions } = folded;
  return t("{name} is {versions} of {into} now", { name, versions: versionsText(versions[0], versions[versions.length - 1]), into: folded.set });
}

type FoldAskProps = { name: string; into: string; left: Left; action: string; onFold: () => Promise<void>; onClose: () => void };

// What the fold would remove, before it does.
function FoldAsk({ name, into, left, action, onFold, onClose }: FoldAskProps): JSX.Element {
  const stays = [
    t("Its versions, links, sheets and animations become {into}'s.", { into }),
    left.hand_work > 0 && t("Save the hand work in edit first and it comes along as a version."),
    (left.scenes > 0 || left.pictures > 0) && t("{into} has a scene of its own, which stays.", { into }),
  ].filter(Boolean).join(" ");
  return <RemoveDialog title={t("fold {name} into {into}?", { name, into })} action={action}
    lead={t("What cannot come along is removed with {name}:", { name })} goes={leftRows(left)} stays={stays}
    onConfirm={onFold} onClose={onClose} />;
}

export function FoldBand({ set, onDone }: FoldBandProps): JSX.Element | null {
  const action = useAction();
  const showBanner = useBanner();
  const [left, setLeft] = useState<Left | null>(null);
  const offer = set.fold;
  if (!offer) return null;
  const { into } = offer;
  const versions = versionsText(offer.version, offer.last);
  const label = t("fold into {into} as {versions}", { into, versions });
  const fold = async () => {
    const said = await foldSet(set.name);
    if (said) showBanner(said);
    onDone();
  };
  const handleFold = () => action.run(async () => {
    const found = await api.build.leftByFold(set.name);
    if (leftRows(found).length > 0) setLeft(found);
    else await fold();
  });
  return (
    <>
      <div class="clip-band fold-band" role="status">
        <span class="clip-band-text">{tx("{name} was made from {into} as a set of its own. Fold it into {into} as {version}?",
          { name: <b>{set.name}</b>, into: <b>{into}</b>, version: <span class="mono">{versions}</span> })}</span>
        <button type="button" class="btn tonal small" disabled={action.busy}
          title={tn(offer.last - offer.version + 1, "its frames become {versions} of {into}; its links, sheets and scene follow, and it is removed",
            "its {n} versions become {versions} of {into}; its links, sheets and scene follow, and it is removed", { versions, into })}
          onClick={handleFold}>{label}</button>
        <button type="button" class="btn text small" disabled={action.busy} title={t("not asked again for this set")}
          onClick={() => action.run(() => api.build.fold(set.name, "keep"), { onDone })}>{t("keep it as a set")}</button>
      </div>
      {left && <FoldAsk name={set.name} into={into} left={left} action={label} onFold={fold} onClose={() => setLeft(null)} />}
    </>
  );
}
