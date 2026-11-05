// The row under the strip while a run is chosen: which frames it is, how often it plays (×2, ×3,
// ×4, or until the game says), "play the end" while a loop until the game says plays, "take the
// run off", and what the save makes of it (the engines get it written out, or three parts).

import type { JSX } from "preact";
import { IconRepeat } from "../../../ui/icons.js";
import { Segmented } from "../../../ui/toggles.js";
import { plural } from "../../../lib/format.js";
import { runLabel } from "./animate_model.js";
import type { Run } from "./animate_model.js";
import type { Runs } from "./animate_runs.js";
import { t } from "../../../lib/i18n.js";

// The times a run may play: 2 to 4 (or more, as typed), and until the game says unless another
// run already does or the animation plays turned round.
function timesOptions(chosen: Run, hasUntil: boolean, turned: boolean): Segment[] {
  return [
    ...[2, 3, 4, ...(chosen.times > 4 ? [chosen.times] : [])].map((n): Segment => [n, `×${n}`]),
    { value: 0, label: <span class="strip-run-until"><IconRepeat size="xs" /> {t("until the game says")}</span>,
      title: hasUntil && chosen.times !== 0 ? t("another run already loops until the game says")
        : turned ? t("turn reverse and boomerang off first") : t("until the game says"),
      disabled: chosen.times !== 0 && (hasUntil || turned) },
  ];
}

type RunRowProps = {
  r: Runs;
  chosen: Run;
  turned: boolean;
  playing: boolean;
  // The animation's name as the parts would be named, "name" while it has none.
  stem: string;
  onEnd: () => void;
};

export function RunRow({ r, chosen, turned, playing, stem, onEnd }: RunRowProps): JSX.Element {
  const label = runLabel(chosen.from, chosen.to);
  return (
    <div class="strip-run-row" role="group" aria-label={t("the run")}>
      <span class="hint">{chosen.times === 0 ? "loop" : "run"} <b class="mono">{label}</b>
        {" "}· {plural(r.at(chosen.to) - r.at(chosen.from) + 1, "frame")}</span>
      <Segmented label={t("how often the run plays")} value={chosen.times} options={timesOptions(chosen, r.hasUntil, turned)} onChange={r.setTimes} />
      {chosen.times === 0 && <button type="button" class="btn tonal small" disabled={!playing}
        title={t("leave the loop and play the end, as the game does when it moves on")}
        onClick={onEnd}>{t("play the end")}</button>}
      <button type="button" class="btn text small" onClick={() => r.takeOff(chosen)}>
        {t("take the run off")}</button>
      <span class="grow"></span>
      <span class="hint">{chosen.times === 0
        ? <>{t("splits on save:")} <span class="mono">{stem}_start</span> · <span class="mono">{stem}_loop</span> · <span class="mono">{stem}_end</span></>
        : t("the engines get {run} written out {n} times · the sheet does not grow", { run: label, n: chosen.times })}</span>
    </div>
  );
}
