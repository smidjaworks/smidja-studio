// The panel's colours tab (canvas 2026-11-13, F1): the colour work on the open set
// (shared/colour_panel.tsx: the groups, the picked group's knobs, the looks) over the tab's two
// ends: the look laid on this set in place, or on new sets. The canvas shows the look as it goes.

import type { JSX } from "preact";
import { EmptyState } from "../../../ui/empty.js";
import { IconPalette } from "../../../ui/icons.js";
import { Switch } from "../../../ui/toggles.js";
import { ColourPanel } from "../../../shared/colour_panel.js";
import type { OnSample } from "../../../shared/colour_panel.js";
import { checkedOf } from "./inputs.js";
import type { Colours } from "./colours.js";
import { Body } from "./panel_parts.js";
import { t, tn } from "../../../lib/i18n.js";

export type ColoursTabProps = {
  colours: Colours; busy: boolean; frameCount: number; makesSets: boolean; isSampling: boolean;
  palette: () => string[]; sample: OnSample; onHere: () => void; onNewSet: () => void;
};

export function coloursSummary(colours: Colours): string {
  const { table, moved } = colours;
  if (!table) return t("not found yet");
  const count = Object.keys(moved).length;
  return count ? tn(count, "{n} group moved", "{n} groups moved") : tn(table.groups.length, "{n} group", "{n} groups");
}

type FootProps = Pick<ColoursTabProps, "colours" | "busy" | "frameCount" | "makesSets" | "onHere" | "onNewSet">;

function ColoursFoot({ colours, busy, frameCount, makesSets, onHere, onNewSet }: FootProps): JSX.Element {
  const isIdle = busy || !colours.paint;
  return (
    <div class="tab-foot">
      {!colours.paint && <p class="panel-hint">{t("nothing to recolour yet: pick a group above and give it a colour or turn its hue")}</p>}
      <Switch label={t("preview on the canvas")} title={t("hold O for the frame as it is")} checked={colours.isPreviewing}
        onChange={(event) => colours.setPreviewing(checkedOf(event))} />
      <div class="tab-foot pair">
        <button type="button" class="btn tonal" disabled={isIdle} onClick={onHere}
          title={t("recolour all {n} frames of this set in place; one undo step", { n: frameCount })}>{t("on this set")}</button>
        {makesSets && <button type="button" class="btn filled" disabled={isIdle} onClick={onNewSet}
          title={t("a new set of all {n} frames in these colours; this one stays as it is", { n: frameCount })}>{t("recolour · new set…")}</button>}
      </div>
    </div>
  );
}

export function ColoursTab(props: ColoursTabProps): JSX.Element {
  const { colours, busy, palette, sample } = props;
  const { table } = colours;
  const isBusy = busy || colours.isFinding;
  if (!table || !table.groups.length) {
    return (
      <Body className="colours-section">
        <EmptyState inline icon={IconPalette} title={table ? t("no colours in this set") : t("the colours are not found yet")}
          action={<button type="button" class="btn filled small" disabled={isBusy || table === undefined} onClick={() => { colours.find(); }}>
            {colours.isFinding ? t("finding…") : t("find the colours")}</button>}>
          {t("Every frame is read and its colours gathered into groups by hue, so a robe or a skin can change as one.")}
        </EmptyState>
      </Body>
    );
  }
  return (
    <Body className="colours-section">
      <ColourPanel colours={colours} busy={isBusy} palette={palette} sample={sample} isSampling={props.isSampling} />
      <ColoursFoot {...props} busy={isBusy} />
    </Body>
  );
}
