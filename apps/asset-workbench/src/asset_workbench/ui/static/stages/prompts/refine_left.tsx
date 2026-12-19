// The refine dialog's left pane (refine_panel.tsx), what you look at (approved 2026-12-19, D23):
// before round 1 the prompt on the row and what a round does; then the rounds at its head and the
// round shown under them, scrolling on its own.

import type { JSX } from "preact";
import { EmptySlot } from "../../ui/empty.js";
import { PaneBar } from "../../ui/two_pane.js";
import { STEPS, stillOff } from "./refine_model.js";
import { differing } from "../../state/refine.js";
import type { RefineRound } from "./refine_model.js";
import { t, tn, tw } from "../../lib/i18n.js";

// What each step of a round does, said before the first one runs.
function stepHint(id: string, prompt: string, per: number): string {
  if (id === "render") return tn(per, "“{prompt}”, {n} time", "“{prompt}”, {n} times", { prompt });
  if (id === "describe") return t("a vision model says what it sees in the pictures");
  return t("the writer proposes one closer to what you want");
}

// Before round 1: the prompt the rounds start from, the three steps of a round, and where round 1 will show.
export function RefineIntro({ prompt, per }: { prompt: string; per: number }): JSX.Element {
  return <>
    <div class="field-col rf-intro">
      <span class="field-cap">{t("the prompt on the row")}</span>
      <div class="rf-used">{prompt}</div>
    </div>
    <div class="field-col rf-intro">
      <span class="field-cap">{t("a round")}</span>
      <div class="rf-steps">{STEPS.map(([id, text]) => <div key={id} class="rf-step">
        <span class="rf-bar"></span><span>{tw(text)}</span><span class="hint">{stepHint(id, prompt, per)}</span>
      </div>)}</div>
    </div>
    <EmptySlot icon={null} className="rf-slot">{t("round 1 shows here: its renders beside what the model saw in them, and the prompt it proposes")}</EmptySlot>
  </>;
}

type RoundsBarProps = { rounds: RefineRound[]; shown: RefineRound | null; last: RefineRound | null; onView: (n: number) => void };

// The head of the left pane once a round ran: each round with how many lines differ, and what is still off.
export function RoundsBar({ rounds, shown, last, onView }: RoundsBarProps): JSX.Element {
  const off = last ? stillOff(last) : [];
  return <PaneBar>
    <span class="field-cap">{t("rounds")}</span>
    <div class="rf-rounds" role="group" aria-label={t("rounds")}>
      {rounds.map((round) => <button type="button" key={round.n} class={"rf-hist" + (shown && shown.n === round.n ? " on" : "")}
        aria-pressed={!!shown && shown.n === round.n} title={t("show round {n}", { n: round.n })} onClick={() => onView(round.n)}>
        <span class="rf-n">{round.n}</span>{round.lines.length ? t("{n} of {count} differ", { n: differing(round.lines), count: round.lines.length }) : t("no verdicts")}</button>)}
      {last && <span class={"rf-still" + (off.length ? "" : " ok")}>{
        !last.lines.length ? "" : off.length ? t("{lines} still off", { lines: off.slice(0, 2).join(", ") }) : t("everything matches")}</span>}
    </div>
  </PaneBar>;
}
