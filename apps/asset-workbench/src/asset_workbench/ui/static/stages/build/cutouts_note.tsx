// The cutouts were made from earlier picks: said above edit and the sheet step, with the way out.
// Picks saved again leave the cutouts behind them (`stages.edit.cutouts` is "behind"); until they
// are cut out again the sheet packs the picks as they are. Cutting out again is edit's save with
// nothing sent: the server lays the kept hand work over the frames picked now, so work on a frame
// still picked goes into its cutout, a frame newly picked is cut out as it is, and work on a
// frame no longer picked stays on disk for when it is picked again.

import type { JSX } from "preact";
import { useBanner } from "../../ui/banner.js";
import { useAction } from "../../ui/action.js";
import { WaitBand } from "../../shared/run_ask.js";
import { t, tn } from "../../lib/i18n.js";
import { edit } from "./api.js";

type CutoutsNoteProps = { step: string; revision: string; onDone: () => void };

// `step` is the open step, `revision` the edit stage's (a save on other frames is refused),
// `onDone` hears the cutouts saved.
export function CutoutsNote({ step, revision, onDone }: CutoutsNoteProps): JSX.Element {
  const showBanner = useBanner();
  const { busy, run } = useAction();
  const again = () => run(() => edit.again(revision), {
    onDone: (saved) => {
      showBanner.done(tn(saved.written, "{n} frame cut out again", "{n} frames cut out again"));
      onDone();
    },
  });
  const detail = step === "pack"
    ? t("until they are cut out again the sheet packs the picks as they are, without edit's hand work")
    : t("the sheet packs the picks as they are until they are cut out again; hand work on frames still picked is kept");
  return (
    <WaitBand className="cutouts-note" title={t("the cutouts were made from earlier picks")} detail={detail}>
      <button type="button" class="btn filled small" disabled={busy} title={t("save the cutouts from the picks as they are now, with the hand work kept for them")}
        onClick={again}>{busy ? t("cutting out…") : t("cut out again")}</button>
    </WaitBand>
  );
}
