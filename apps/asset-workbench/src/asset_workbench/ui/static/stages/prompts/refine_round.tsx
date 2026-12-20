// The refine panel's left pane (refine_panel.tsx): the round being shown, with the prompt it used,
// its renders beside what the model saw in them, and the proposal for the next round; and, while a
// round runs, its steps.

import type { JSX } from "preact";
import { TextArea } from "../../ui/fields.js";
import { Thumb, renderRef } from "../../shared/thumb.js";
import { DiffWords, Seen } from "./refine_parts.js";
import { STEPS, progressOf, stepIndex, stepText } from "./refine_model.js";
import type { RefineJob, RefineRound } from "./refine_model.js";
import { t, tw } from "../../lib/i18n.js";

type RoundStepsProps = { step: string; isWaiting: boolean; job: RefineJob | null };

// The three steps of a running round, the one going now with what it is doing.
export function RoundSteps({ step, isWaiting, job }: RoundStepsProps): JSX.Element {
  const now = stepIndex(step);
  return <div class="rf-steps" role="status">
    {STEPS.map(([id, text], k) => <div key={id} class={"rf-step" + (step === id ? " now" : now > k ? " done" : "")}>
      <span class="rf-bar"></span><span>{tw(text)}</span>
      {step === id && <span class="hint">{isWaiting && id === "render" ? t("waiting for the render queue") : job && job.phase ? job.phase : stepText(id) + "…"}{progressOf(job)}</span>}
    </div>)}
  </div>;
}

type RoundCardProps = {
  round: RefineRound;
  isLast: boolean;
  isBusy: boolean;
  isEditing: boolean;
  isGone: boolean;
  onGone: () => void;
  proposalText: string;
  keep: ReadonlyArray<string>;
  onKeep: (line: string) => void;
  onEditing: (editing: boolean) => void;
  onProposal: (text: string) => void;
  onAskAgain: () => void;
  onUse: (text: string) => void;
};

type RoundRendersProps = { round: RefineRound; isGone: boolean; onGone: () => void };

// The round's renders, or one line when a restart did not keep them.
function RoundRenders({ round, isGone, onGone }: RoundRendersProps): JSX.Element {
  if (isGone) return <div class="rf-thumbs"><span class="hint">{t("these renders are no longer held")}</span></div>;
  return <div class="rf-thumbs">{round.ids.map((id) => <Thumb key={id} item={renderRef(id)} alt={t("a render from round {n}", { n: round.n })} lazy={false}
    onError={onGone} />)}</div>;
}

// The proposal: its words against the prompt used (or a field while it is edited), and why.
function Proposal({ round, isEditing, isLast, proposalText, onProposal }: Pick<RoundCardProps, "round" | "isEditing" | "isLast" | "proposalText" | "onProposal">): JSX.Element {
  if (isEditing && isLast) {
    return <TextArea bare className="rf-edit" rows="3" label={t("the proposal")} value={proposalText}
      onInput={(event) => onProposal(event.currentTarget.value)} />;
  }
  return <div class="rf-prop"><DiffWords from={round.prompt} to={proposalText} />
    {round.unchanged && <div class="hint">{t("the writer would not change it: nothing differs, or it could not tell")}</div>}
    {round.reason && <div class="rf-why"><b>{t("why:")}</b> {round.reason}</div>}</div>;
}

export function RoundCard({ round, isLast, isBusy, isEditing, isGone, onGone, proposalText, keep, onKeep, onEditing, onProposal, onAskAgain, onUse }: RoundCardProps): JSX.Element {
  return <div class="rf-card stack gap-10" aria-label={t("round {n}", { n: round.n })}>
    <div class="field-cap">{t("round {n} · prompt used", { n: round.n })}</div>
    <div class="rf-used">{round.prompt}</div>
    <div class="rf-pair">
      <RoundRenders round={round} isGone={isGone} onGone={onGone} />
      <div class="rf-seenwrap">
        <Seen round={round} keep={keep} onKeep={onKeep} /></div>
    </div>
    {round.note && <p class="note-warn" role="note">{t("note: {note}.", { note: round.note })}</p>}
    <div class="field-cap">{t("proposed for round {n}", { n: round.n + 1 })}</div>
    <Proposal round={round} isEditing={isEditing} isLast={isLast} proposalText={proposalText} onProposal={onProposal} />
    {isLast && <div class="actions">
      <button type="button" class="btn tonal small" disabled={isBusy} onClick={() => onEditing(!isEditing)}>{isEditing ? t("done editing") : t("edit the proposal")}</button>
      <button type="button" class="btn tonal small" disabled={isBusy} onClick={onAskAgain}>{t("ask again")}</button>
      <button type="button" class="btn text small" disabled={isBusy}
        onClick={() => onUse(proposalText)}>{t("use this proposal without rendering it")}</button>
    </div>}
  </div>;
}
