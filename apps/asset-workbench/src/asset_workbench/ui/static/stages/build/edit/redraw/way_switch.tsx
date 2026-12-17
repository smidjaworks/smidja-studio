// The two ways to change the frames, first in the bar over the canvas: *by hand*, the editor with
// its tools, layers and panels, or *with AI*, the words a model redraws them from. One at a time:
// the other way's controls are gone, so a brush is never mistaken for a request. `WayMark` names
// the way where it acts.

import type { JSX } from "preact";
import { IconBrush, IconSparkles } from "../../../../ui/icons.js";
import { Segmented } from "../../../../ui/toggles.js";
import { t, tn } from "../../../../lib/i18n.js";
import type { Way } from "./session.js";

type WayMarkProps = { way: Way; waiting?: number };

// `waiting`: how many new frames wait in the way that is not shown.
export function WayMark({ way, waiting = 0 }: WayMarkProps): JSX.Element {
  const Icon = way === "ai" ? IconSparkles : IconBrush;
  return <span class="way"><Icon size="sm" />{way === "ai" ? t("with AI") : t("by hand")}
    {waiting > 0 && <span class="way-new">{tn(waiting, "{n} new", "{n} new")}</span>}</span>;
}

type WaySwitchProps = { way: Way; onWay: (way: Way) => void; waiting: number };

export function WaySwitch({ way, onWay, waiting }: WaySwitchProps): JSX.Element {
  return (
    <>
      <Segmented className="way-seg" label={t("how you change the frames")} value={way} onChange={onWay}
        options={[{ value: "hand", name: t("by hand"), label: <WayMark way="hand" /> },
          { value: "ai", name: t("with AI"), label: <WayMark way="ai" waiting={way === "hand" ? waiting : 0} /> }]} />
      <span class="vsep"></span>
    </>
  );
}
