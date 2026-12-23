// A side's or a move's results, one to pick (change view, make moves; the missing directions share
// its words and its one-result rule): the head with its state and the compare, the tiles to pick
// from, and what was asked. And where a clip lands once it is asked for.

import type { ComponentChildren, JSX } from "preact";
import { useEffect } from "../vendor/hooks.module.js";
import { EditTiles, RunCompare } from "./edit_tiles.js";
import type { EditRunState } from "./edit_render.js";
import { t } from "../lib/i18n.js";

// A run of one result has nothing to choose between: it is picked as it lands.
export function useOnlyResult(run: EditRunState | null, chosen: string | null, onPick: (imageId: string) => void): void {
  const only = run && run.done && run.ids.length === 1 ? run.ids[0] : null;
  useEffect(() => { if (only && !chosen) onPick(only); }, [only]);
}

// Where picking from a run has got.
export function pickState(run: EditRunState, isPicked: boolean): string {
  if (run.failed) return t("failed: {why}", { why: run.failed });
  if (isPicked) return t("picked");
  return run.done ? t("pick one") : t("{done} of {total}", { done: run.ids.length, total: run.total });
}

type PickColumnProps = {
  label: string;
  title: string;
  note?: string | number | null;
  run: EditRunState | null;
  chosen: string | null;
  onPick: (imageId: string) => void;
  instruction: string;
  over?: ComponentChildren;
  under?: ComponentChildren;
};

// One column: `label` names it, `note` stands by its title (a seed, "loops"), `over` and `under`
// go before and after the tiles.
export function PickColumn({ label, title, note = null, run, chosen, onPick, instruction, over = null, under = null }: PickColumnProps): JSX.Element {
  useOnlyResult(run, chosen, onPick);
  return (
    <section class="rot-col" aria-label={label}>
      <div class="rot-col-head"><h4>{title}</h4>{note != null && <span class="mono hint">{note}</span>}<span class="grow"></span>
        {run && <span class={"hint" + (chosen ? " rot-ok" : "")}>{pickState(run, !!chosen)}</span>}
        {run && <RunCompare run={run} />}</div>
      {over}
      {run ? <EditTiles run={run} chosen={chosen} onChoose={onPick} />
        : <p class="hint">{t("no longer on the render line; what it made is in assets")}</p>}
      {under}
      <span class="hint one-line" title={instruction}>{instruction}</span>
    </section>
  );
}

// A run nothing is picked from: what it made, and that it is in assets.
export function LandedRun({ run }: { run: EditRunState }): JSX.Element {
  return (
    <>
      <EditTiles run={run} />
      <span class="hint">{run.failed ? t("failed: {why}", { why: run.failed }) : run.done ? t("in assets") : t("rendering…")}</span>
    </>
  );
}
