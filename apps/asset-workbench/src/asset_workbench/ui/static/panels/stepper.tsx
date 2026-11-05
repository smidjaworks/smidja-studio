// One half of the chain, the steps of the place shown, as numbered steps joined by hairlines:
// the current one filled, a step that has left evidence ticked, the rest numbers. `steps` are the
// half's (app.tsx STEPS), `place` the place that holds them, named at the start. `disabled`
// names steps that cannot be visited yet. Generate ends on a hand-off (`handoff`: its `label`,
// `title` and `note`, what waits there): the renders to review in the assets place.

import type { JSX } from "preact";
import { IconArrowRight, IconCheck, IconGrid } from "../ui/icons.js";
import { t, tw } from "../lib/i18n.js";

type Step = { id: string; name: string };
type Handoff = { label: Children; title: string; note: Children; onClick: () => void };

type StepSlotProps = {
  step: Step;
  index: number;
  isActive: boolean;
  isDone: boolean;
  isDisabled: boolean;
  needsAttention: boolean;
  why: string;
  note?: Children;
  hasLink: boolean;
  onStep: (id: string) => void;
};

// One step: its dot (a number, a tick, or "!"), its name and note, the hairline after it.
function StepSlot({ step, index, isActive, isDone, isDisabled, needsAttention, why, note, hasLink, onStep }: StepSlotProps): JSX.Element {
  return (
    <div class="step-slot">
      <button class={"step" + (isActive ? " on" : "") + (isDone ? " done" : "") + (needsAttention ? " attention" : "")}
        aria-current={isActive ? "step" : undefined}
        title={why}
        disabled={isDisabled} onClick={() => onStep(step.id)}>
        <span class="step-dot">
          {needsAttention ? "!" : isDone && !isActive ? <IconCheck size="sm" /> : index + 1}
        </span>
        <span class="step-text">
          <span class="step-name">{tw(step.name)}</span>
          {note && <span class="step-note">{note}</span>}
        </span>
      </button>
      {hasLink && <span class="step-link"></span>}
    </div>
  );
}

function HandoffButton({ handoff }: { handoff: Handoff }): JSX.Element {
  return (
    <>
      <span class="step-link handoff-link"></span>
      <button class="step-handoff" title={handoff.title} onClick={handoff.onClick}>
        <IconGrid size="md" />
        <span class="step-text">
          <span class="step-name">{handoff.label} <IconArrowRight size="xs" /></span>
          <span class="step-note">{handoff.note}</span>
        </span>
      </button>
    </>
  );
}

type StepperProps = {
  half: string;
  place: string;
  steps: Step[];
  active: string;
  done: ReadonlySet<string>;
  disabled: ReadonlySet<string>;
  onStep: (id: string) => void;
  why?: Record<string, string> | null;
  notes?: Record<string, Children>;
  attention?: ReadonlySet<string>;
  handoff?: Handoff | null;
};

export function Stepper({ half, place, steps, active, done, disabled, onStep, why, notes = {}, attention = new Set(), handoff = null }: StepperProps): JSX.Element {
  return (
    <nav class="stepper" aria-label={t("stages")}>
      <span class={"step-group " + half}><i></i>{tw(place)}</span>
      {steps.map((step, index) => (
        <StepSlot key={step.id} step={step} index={index} isActive={step.id === active} isDone={done.has(step.id)}
          isDisabled={disabled.has(step.id)} needsAttention={attention.has(step.id)}
          why={disabled.has(step.id) ? (why && why[step.id]) || "" : ""} note={notes[step.id]}
          hasLink={index < steps.length - 1} onStep={onStep} />
      ))}
      {handoff && <HandoffButton handoff={handoff} />}
    </nav>
  );
}
