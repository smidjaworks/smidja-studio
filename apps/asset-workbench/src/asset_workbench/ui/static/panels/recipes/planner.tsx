// The planner band at the foot of the recipes place (recipes canvas, V2, the board chat pinned):
// say what to make, or how to change the plan, and the model writes the steps (POST
// /recipes/plan; nothing runs). Each call it made is a row, as the board chat shows them; the
// plan it wrote becomes the place's draft, to run, change by hand or save as a recipe. The
// exchange lives on the page while the place is open; the plan is what is kept.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { TextArea } from "../../ui/fields.js";
import { IconAlert, IconCheck, IconX } from "../../ui/icons.js";
import { errorText, t } from "../../lib/i18n.js";
import { stepLabel } from "./model.js";
import type { PlanStep, StepDesc } from "./model.js";

type Planned = Answer<"planRecipe">;
type Call = Planned["calls"][number] & { tool?: string; status?: string; result?: { step?: string }; error?: Schema<"Error"> };
type Exchange = { you: string; planned: Planned | null; failed: string | null };

type PlanTarget = { board?: string | null; group?: string | null };

// One call the planner made: the step it planned, or why it was refused.
function CallRow({ call, descs }: { call: Call; descs: Record<string, StepDesc> }): JSX.Element {
  const refused = call.status === "refused";
  const label = stepLabel(descs[call.tool || ""], call.tool || "");
  return (
    <li class={"bd-chat-call " + (refused ? "refused" : "done")}>
      <span class="bd-chat-mark">{refused ? <IconX size="sm" /> : <IconCheck size="sm" />}</span>
      <span class="bd-chat-what"><span>{refused ? label : t("planned {step} as {id}", { step: label, id: call.result?.step || "" })}</span>
        {refused && call.error && <span class="hint">{errorText(call.error)}</span>}</span>
    </li>
  );
}

function ExchangeView({ exchange, descs }: { exchange: Exchange; descs: Record<string, StepDesc> }): JSX.Element {
  const { you, planned, failed } = exchange;
  return (
    <>
      <div class="bd-chat-msg you">{you}</div>
      {planned && planned.calls.length > 0 && <ul class="bd-chat-calls">{(planned.calls as Call[]).map((call, at) => <CallRow key={at} call={call} descs={descs} />)}</ul>}
      {planned?.said && <div class="bd-chat-msg">{planned.said}</div>}
      {planned && planned.problems.length > 0 && (
        <div class="note-warn"><IconAlert size="sm" /> {t("the plan cannot run yet:")} {planned.problems.map((p) => errorText(p as Schema<"Error">)).join("; ")}</div>
      )}
      {failed && <div class="note-error">{failed}</div>}
      {planned && !planned.said && planned.calls.length === 0 && !failed && <div class="bd-chat-msg hint">{t("the model planned nothing")}</div>}
    </>
  );
}

export type Planner = { exchanges: Exchange[]; isAsking: boolean; ask: (text: string, steps: PlanStep[] | null) => void };

// The planner's exchange while the place is open: what was asked, and what the model planned. The
// start page and the band at the foot ask through the same one, so a plan asked for on the start
// page is still told in the band once the place opens on it.
export function usePlanner(on: PlanTarget, onPlanned: (steps: PlanStep[]) => void): Planner {
  const showBanner = useBanner();
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [isAsking, setAsking] = useState(false);
  const ask = (text: string, steps: PlanStep[] | null) => {
    if (!text.trim() || isAsking) return;
    setAsking(true);
    const asked: Exchange = { you: text.trim(), planned: null, failed: null };
    setExchanges((before) => [...before, asked]);
    api.recipes.plan({ text: asked.you, on, steps: steps && steps.length ? steps : null })
      .then((planned) => { setExchanges((before) => before.map((e) => (e === asked ? { ...e, planned } : e))); if (planned.steps.length) onPlanned(planned.steps); })
      .catch((e) => { setExchanges((before) => before.map((x) => (x === asked ? { ...x, failed: errorText(e) } : x))); showBanner.error(e); })
      .finally(() => setAsking(false));
  };
  return { exchanges, isAsking, ask };
}

type PlannerBandProps = { planner: Planner; steps: PlanStep[] | null; descs: Record<string, StepDesc> };

export function PlannerBand({ planner, steps, descs }: PlannerBandProps): JSX.Element {
  const [line, setLine] = useState("");
  const ask = () => { if (line.trim() && !planner.isAsking) { planner.ask(line, steps); setLine(""); } };
  return (
    <div class="rc-planner" role="region" aria-label={t("the planner")}>
      <div class="rc-planner-log bd-chat-log">
        <div class="rc-planner-head"><span class="card-label">{t("the planner")}</span><span class="hint">{t("change a step, or say what to make instead")}</span></div>
        {planner.exchanges.slice(-3).map((exchange, at) => <ExchangeView key={at} exchange={exchange} descs={descs} />)}
      </div>
      <div class="rc-planner-compose">
        <TextArea bare className="cat-notes" rows={3} value={line} placeholder={t("say what to make, or change a step…")} ariaLabel={t("tell the planner")}
          onInput={(event) => setLine((event.target as HTMLTextAreaElement).value)} onSubmit={ask} disabled={planner.isAsking} />
        <div class="rc-planner-foot"><span class="hint grow">{planner.isAsking ? t("planning…") : t("ctrl+enter sends")}</span>
          <button type="button" class="btn tonal small" disabled={planner.isAsking || !line.trim()} onClick={ask}>{t("send")}</button></div>
      </div>
    </div>
  );
}
