// What a run made so far (recipes canvas, V2's right column): a card per step that answered,
// saying its answer in a line or two, with what opens it (the tab it wrote prompts into, the
// assets place). The band under the strip while the run waits for you.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { Thumb } from "../../shared/thumb.js";
import { EmptyState } from "../../ui/empty.js";
import { IconRepeat } from "../../ui/icons.js";
import { WaitBand, isRoundWait, parkedDetail } from "../../shared/run_ask.js";
import { t, tn } from "../../lib/i18n.js";
import { answerOf, stepLabel } from "./model.js";
import type { Run, StepDesc, StripStep } from "./model.js";

type Opens = { onOpenTab: (id: string) => void; onAssets: () => void };

type Answer = Record<string, unknown>;

// A step's answer in words, by what it gives.
function said(gives: string, answer: Answer): string {
  if (gives === "reading") return String(answer.text || "").split("\n").filter(Boolean).slice(1, 4).join(" · ");
  if (gives === "notes") { const notes = (answer.notes as { name: string; text: string }[]) || []; return notes.length ? notes.map((n) => `${n.name}: ${n.text}`).join(" · ") : t("no pictures to describe"); }
  if (gives === "prompts") { const prompts = (answer.prompts as { prompt: string }[]) || []; return tn(prompts.length, "{n} prompt", "{n} prompts") + (prompts[0] ? ` · ${prompts[0].prompt}` : ""); }
  if (gives === "renders") return tn(((answer.ids as string[]) || []).length, "{n} render", "{n} renders");
  if (gives === "kept") return tn(((answer.kept as string[]) || []).length, "kept {n}", "kept {n}");
  return "";
}

type MadeCardProps = { step: StripStep; desc: StepDesc | undefined; answer: Answer } & Opens;

function MadeCard({ step, desc, answer, onOpenTab, onAssets }: MadeCardProps): JSX.Element {
  const gives = desc?.gives || "";
  const ids = gives === "renders" ? ((answer.ids as string[]) || []) : gives === "kept" ? ((answer.kept as string[]) || []) : [];
  const tab = typeof answer.tab === "string" ? answer.tab : null;
  return (
    <div class="rc-made">
      <span class="hint">{stepLabel(desc, step.step)}</span>
      <span class="rc-made-text">{said(gives, answer)}</span>
      {ids.length > 0 && <div class="rl-thumbs">{ids.slice(0, 8).map((id) => <Thumb key={id} src={api.generate.thumbUrl(id, 68)} className="rl-thumb" />)}</div>}
      <span class="rc-made-open">
        {tab && gives === "prompts" && <button type="button" class="btn text small" onClick={() => onOpenTab(tab)}>{t("open the tab →")}</button>}
        {ids.length > 0 && <button type="button" class="btn text small" onClick={onAssets}>{t("open assets →")}</button>}
      </span>
    </div>
  );
}

type MadeProps = { run: Run | null; steps: StripStep[]; descs: Record<string, StepDesc> } & Opens;

export function Made({ run, steps, descs, onOpenTab, onAssets }: MadeProps): JSX.Element {
  const made = steps.map((step) => [step, answerOf(run, step.id)] as const).filter((pair): pair is readonly [StripStep, Answer] => pair[1] !== null);
  return (
    <div class="rc-side">
      <span class="card-label">{t("made so far")}</span>
      {made.length === 0 && <EmptyState inline icon={IconRepeat} title={run ? t("nothing yet") : t("nothing run yet")}>{t("each step's answer lands here as it runs")}</EmptyState>}
      {made.map(([step, answer]) => <MadeCard key={step.id} step={step} desc={descs[step.step]} answer={answer} onOpenTab={onOpenTab} onAssets={onAssets} />)}
    </div>
  );
}

type ParkedBandProps = { run: Run; descs: Record<string, StepDesc>; steps: StripStep[]; isBusy: boolean; onGoOn: () => void; onFinish: () => void } & Pick<Opens, "onAssets">;

// The run waits for you, under the steps: which step, why, and go on (waiting while it is asked);
// after a loop's round, go on is another round and *finish the loop* ends it there.
export function ParkedBand({ run, descs, steps, isBusy, onGoOn, onFinish, onAssets }: ParkedBandProps): JSX.Element {
  const parked = (run.parked || {}) as { at?: string; renders?: string[] };
  const at = (parked.at || "").replace(/:after$/, "");
  const step = steps.find((s) => s.id === at);
  const label = step ? stepLabel(descs[step.step], step.step) : at;
  const isRound = isRoundWait(run);
  return (
    <WaitBand className="rc-parked" title={t("step {step} waits for you", { step: label })} detail={parkedDetail(run)}>
      {parked.renders && <button type="button" class="btn text small" onClick={onAssets}>{t("open assets →")}</button>}
      {isRound && <button type="button" class="btn text small" disabled={isBusy} onClick={onFinish}>{t("finish the loop")}</button>}
      <button type="button" class="btn filled small" disabled={isBusy} aria-busy={isBusy} onClick={onGoOn}>{isRound ? t("another round") : t("go on")}</button>
    </WaitBand>
  );
}
