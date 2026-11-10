// The planner band at the foot of the recipes place (recipes canvas, V2, the board chat pinned):
// say what to make, or how to change the plan, and the model writes the steps (POST
// /recipes/plan; nothing runs). Each call it made is a row, drawn as the board chat draws them
// (shared/agent_log.tsx); the plan it wrote becomes the place's draft, to run, change by hand or
// save as a recipe. The exchange lives on the page while the place is open; the plan is what is
// kept. A plan that answers after another recipe was chosen is told, but no longer made the draft.

import type { JSX } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { IconAlert } from "../../ui/icons.js";
import { AgentCallRow, AgentCalls, AgentCompose, AgentMessage } from "../../shared/agent_log.js";
import { errorText, t } from "../../lib/i18n.js";
import { stepLabel } from "./model.js";
import type { PlanStep, RunTarget, StepDesc } from "./model.js";

type Planned = Answer<"planRecipe">;
type Call = Planned["calls"][number] & { tool?: string; status?: string; result?: { step?: string }; error?: Schema<"Error"> };
type Exchange = { you: string; planned: Planned | null; failed: string | null };

// One call the planner made: the step it planned, or why it was refused.
function CallRow({ call, descs }: { call: Call; descs: Record<string, StepDesc> }): JSX.Element {
  const isRefused = call.status === "refused";
  const label = stepLabel(descs[call.tool || ""], call.tool || "");
  return <AgentCallRow status={isRefused ? "refused" : "done"} text={isRefused ? label : t("planned {step} as {id}", { step: label, id: call.result?.step || "" })}
    hint={isRefused && call.error ? errorText(call.error) : null} />;
}

function ExchangeView({ exchange, descs }: { exchange: Exchange; descs: Record<string, StepDesc> }): JSX.Element {
  const { you, planned, failed } = exchange;
  return (
    <>
      <AgentMessage isYou>{you}</AgentMessage>
      {planned && planned.calls.length > 0 && <AgentCalls>{(planned.calls as Call[]).map((call, at) => <CallRow key={at} call={call} descs={descs} />)}</AgentCalls>}
      {planned?.said && <AgentMessage>{planned.said}</AgentMessage>}
      {planned && planned.problems.length > 0 && (
        <div class="note-warn"><IconAlert size="sm" /> {t("the plan cannot run yet:")} {planned.problems.map((p) => errorText(p as Schema<"Error">)).join("; ")}</div>
      )}
      {failed && <div class="note-error">{failed}</div>}
      {planned && !planned.said && planned.calls.length === 0 && !failed && <AgentMessage isHint>{t("the model planned nothing")}</AgentMessage>}
    </>
  );
}

export type Planner = { exchanges: Exchange[]; isBusy: boolean; ask: (text: string, steps: PlanStep[] | null) => void };

// The planner's exchange while the place is open: what was asked, and what the model planned. The
// start page and the band at the foot ask through the same one, so a plan asked for on the start
// page is still told in the band once the place opens on it. `choice` is the recipe the place is
// on when a plan is asked; a plan that answers once it is on another is told but not made the draft.
export function usePlanner(on: RunTarget, choice: string | null, onPlanned: (steps: PlanStep[]) => void): Planner {
  const showBanner = useBanner();
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [isBusy, setBusy] = useState(false);
  const chosen = useRef(choice);
  chosen.current = choice;
  const ask = (text: string, steps: PlanStep[] | null) => {
    if (!text.trim() || isBusy) return;
    setBusy(true);
    const asked: Exchange = { you: text.trim(), planned: null, failed: null };
    const askedOn = choice;
    setExchanges((before) => [...before, asked]);
    api.recipes.plan({ text: asked.you, on, steps: steps && steps.length ? steps : null })
      .then((planned) => {
        setExchanges((before) => before.map((e) => (e === asked ? { ...e, planned } : e)));
        if (planned.steps.length && chosen.current === askedOn) onPlanned(planned.steps);
      })
      .catch((e) => { setExchanges((before) => before.map((x) => (x === asked ? { ...x, failed: errorText(e) } : x))); showBanner.error(e); })
      .finally(() => setBusy(false));
  };
  return { exchanges, isBusy, ask };
}

type PlannerBandProps = { planner: Planner; steps: PlanStep[] | null; descs: Record<string, StepDesc> };

export function PlannerBand({ planner, steps, descs }: PlannerBandProps): JSX.Element {
  const [line, setLine] = useState("");
  const ask = () => { if (line.trim() && !planner.isBusy) { planner.ask(line, steps); setLine(""); } };
  return (
    <div class="rc-planner" role="region" aria-label={t("the planner")}>
      <div class="rc-planner-log agent-log">
        <div class="rc-planner-head"><span class="card-label">{t("the planner")}</span><span class="hint">{t("change a step, or say what to make instead")}</span></div>
        {planner.exchanges.slice(-3).map((exchange, at) => <ExchangeView key={at} exchange={exchange} descs={descs} />)}
      </div>
      <div class="rc-planner-compose">
        <AgentCompose rows={3} label={t("tell the planner")} value={line} placeholder={t("say what to make, or change a step…")}
          onLine={setLine} onSend={ask} disabled={planner.isBusy} />
        <div class="rc-planner-foot"><span class="hint grow">{planner.isBusy ? t("planning…") : t("enter sends · shift+enter a new line")}</span>
          <button type="button" class="btn tonal small" disabled={planner.isBusy || !line.trim()} onClick={ask}>{t("plan it")}</button></div>
      </div>
    </div>
  );
}
