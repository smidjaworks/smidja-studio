// Replacing a frame set under its name takes what the build steps made of the old frames with it:
// its picks, its cutouts and the hand work edit keeps beside them. They address frames the set
// will no longer have, so the server drops them (Studio._reset_set); this asks first, with the
// counts from the footprint route, wherever a set can be replaced (import frames, build sprites,
// a mirrored copy). A set with none of the three is replaced without a question, as before.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { RemoveDialog } from "./remove_dialog.js";
import type { GoesRow } from "./remove_dialog.js";
import { t } from "../lib/i18n.js";

type Footprint = Answer<"frameSetFootprint">;
type Asked = { found: Footprint; go: () => void };

const goesAlong = (found: Footprint): boolean => found.versions + found.cutouts + found.hand_work > 0;

// The question itself: what goes with the old frames, and what stays although it was made of them.
function ReplaceSetDialog({ asked, onClose }: { asked: Asked; onClose: () => void }): JSX.Element {
  const { found, go } = asked;
  const goes: GoesRow[] = [
    [t("versions"), found.versions],
    [t("cutouts"), found.cutouts],
    [t("frames with hand work in edit"), found.hand_work],
  ];
  const kept = found.sheets + found.animations > 0
    ? t("The sheet, its animations and the scenes saved from {name} stay, but they were made from the old frames: pack the sheet again to make them of the new ones.", { name: found.name })
    : t("Sheets and animations already kept in assets stay.");
  return <RemoveDialog title={t("replace {name}?", { name: found.name })} action={t("replace set")}
    lead={t("Made from the frames it has now, and gone with them:")}
    goes={goes} stays={kept} onConfirm={go} onClose={onClose} />;
}

export type ReplaceAsk = { ask: (name: string, go: () => void) => void; dialog: JSX.Element | null };

// `ask(name, go)` runs `go` once the person agrees to lose what was made of `name`'s frames, or at
// once when nothing was; `dialog` is the question while it is asked, drawn beside the caller's own.
export function useReplaceAsk(): ReplaceAsk {
  const showBanner = useBanner();
  const [asked, setAsked] = useState<Asked | null>(null);
  const ask = (name: string, go: () => void) => {
    api.build.footprint(name)
      .then((found) => (goesAlong(found) ? setAsked({ found, go }) : go()))
      .catch((error: Error) => showBanner.error(error));
  };
  return { ask, dialog: asked && <ReplaceSetDialog asked={asked} onClose={() => setAsked(null)} /> };
}
