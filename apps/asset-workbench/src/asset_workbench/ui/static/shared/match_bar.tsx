// Match size in the bar (in the window canvas 2026-12-16, row b): two pictures selected, the first
// one picked is the measure and the other is made as tall, as a new asset. What holds still is the
// one choice; *other ways…* opens the dialog (match_size.tsx), which has the rest: the character's
// standing height, a reference from elsewhere, keeping it in its place.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { errorText, t } from "../lib/i18n.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { SelectBox } from "../ui/select.js";
import { AskFrame } from "./ask_bar.js";
import { AskOn } from "./ask_on.js";
import type { EditPicture } from "./edit_modes.js";
import type { Anchor } from "./match_size_parts.js";

const anchors = (): { value: Anchor; label: string }[] => [
  { value: "feet", label: t("stands on its feet") },
  { value: "centre", label: t("keeps its centre") },
  { value: "top", label: t("keeps its top") },
];

export type Measured = { id: string; picture: EditPicture };
type Matched = Answer<"matchPictures">;
type MatchBarProps = { measure: Measured; other: Measured; onBack: () => void; onMatched: (answer: Matched) => void; onOtherWays: () => void };

type Height = Answer<"measurePictures">["pictures"][number];

// Why there is nothing to make; null when there is.
function whyNot(measure?: Height, other?: Height): string | null {
  const unfound = measure?.error ?? other?.error;
  if (unfound) return errorText(unfound);
  return measure?.height === other?.height ? t("they are the same height already") : null;
}

export function MatchBar({ measure, other, onBack, onMatched, onOtherWays }: MatchBarProps): JSX.Element {
  const showBanner = useBanner();
  const action = useAction();
  const [anchor, setAnchor] = useState<Anchor>("feet");
  const [answer] = useAnswer(() => api.assets.measure([measure.id, other.id]), [measure.id, other.id],
    { empty: null, onError: (error) => showBanner.error(error) });
  const measuredOf = (id: string) => answer?.pictures.find((one) => one.id === id);
  const target = measuredOf(measure.id)?.height ?? 0;
  const why = answer ? whyNot(measuredOf(measure.id), measuredOf(other.id)) : null;
  const tall = target ? t("{name} · {n} px", { name: measure.picture.label || t("this picture"), n: target }) : measure.picture.label;
  const match = () => action.run(() => api.assets.match({ library_ids: [other.id], target, anchor, resample: "nearest", keep: "new" }),
    { onDone: (made: Matched) => { onMatched(made); onBack(); } });
  return (
    <AskFrame pictures={[other.picture]} onBack={onBack}>
      <span class="hint">{t("as tall as")}</span>
      <AskOn pictures={[{ ...measure.picture, label: tall }]} />
      <span class="grow"></span>
      {why && <span class="hint" role="status">{why}</span>}
      <SelectBox variant="chip" label={t("what holds still")} value={anchor} options={anchors()} onChange={(event) => setAnchor(event.currentTarget.value as Anchor)} />
      <button type="button" class="btn text" onClick={onOtherWays}>{t("other ways…")}</button>
      <button type="button" class="btn filled" disabled={!target || !!why || action.busy} aria-busy={action.busy} onClick={match}>
        {target ? t("make it {n} px", { n: target }) : t("match size")}</button>
    </AskFrame>
  );
}
