// "+ steps from writing…" (story canvas 2026-10-29, 2B): the second way into a quest's steps,
// beside the unfolding row. A few sentences about the quest go in; the writer's model answers
// steps, listed first with what it named: a place or a character the catalog has is a green chip,
// one it made up an amber one (the step is still added, without it). Each step is ticked to land;
// what lands is saved after the quest's steps, and the card then shows them to change like any
// other. The text stays, so "write again" asks once more. Nothing is added that was not ticked.
// Until then what was written waits on this page: a reload asks first.
//
// A session dialog (state/dialog_sessions.ts): the place opens it with `openSteps`, and while the
// writer works it can be closed. The jobs pill then holds it and opens it again on what was written.

import type { JSX } from "preact";
import { t, tn } from "../../lib/i18n.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { Check } from "../../ui/toggles.js";
import { toggled } from "../../lib/collections.js";
import { TextArea } from "../../ui/fields.js";
import { allSessions, openDialog, useSessionState } from "../../state/dialog_sessions.js";
import { useTask } from "../../state/dialog_tasks.js";
import { guardUnload } from "../../lib/unsaved.js";
import { ModelOffline } from "../../shared/model_status.js";

export const STEPS = "story-steps";
export type StepsOpen = { quest: { id: string; name: string } };
export type StepsLive = { onAdded: (count: number) => void };

export function openSteps(quest: StepsOpen["quest"], live: StepsLive): void {
  openDialog(STEPS, quest.id, { quest: { id: quest.id, name: quest.name } }, live);
}

const MAX = 2000;

type Written = Answer<"stepsFromSentence">;
type WrittenStep = Written["steps"][number];

function Named({ isKnown, children }: { isKnown: boolean; children: Children }): JSX.Element {
  return <span class={"chip " + (isKnown ? "ok" : "warn")} title={isKnown ? t("in the catalog") : t("not in the catalog; the step is added without it")}>{children}</span>;
}

// Where the dialog had got: the text, what the writer wrote, and which of its steps are unticked.
type StepsState = { text: string; wrote: Written | null; off: number[] };

// What the writer wrote lives on this page until it is added (closing the dialog keeps it, a
// reload would not): the browser asks before a reload while some is waiting (lib/unsaved.ts).
guardUnload(() => allSessions().some((session) => session.kind === STEPS && !!(session.state as StepsState | null)?.wrote));

// Writing (a task: the dialog may be closed under it), and adding what is ticked.
function useStepsWriter(sessionId: string, questId: string, onAdded: (count: number) => void) {
  const { state, update } = useSessionState<StepsState>(sessionId, () => ({ text: "", wrote: null, off: [] }));
  const task = useTask(sessionId);
  const adding = useAction({ inline: true });
  const { text, wrote } = state;
  const off = new Set(state.off);
  const clean = text.trim();
  const kept = wrote ? wrote.steps.filter((_, index) => !off.has(index)) : [];
  const write = () => task.start(t("the writer"), (report) => api.story.steps.fromSentence({ quest_id: questId, sentence: clean }, report.signal),
    (answer: Written) => update({ wrote: answer, off: [] }));
  const add = () => adding.run(async () => {
    for (const step of kept) {
      await api.story.steps.save({ quest_id: questId, goal: step.goal, area_id: step.area_id, who: step.who_ids, needs: step.needs, gives: step.gives });
    }
    return kept.length;
  }, { onDone: (count: number) => onAdded(count) });
  const flip = (index: number): void => update((now) => ({ off: [...toggled(new Set(now.off), index)] }));
  return {
    text, setText: (next: string) => update({ text: next }), wrote, off, clean, kept, write, add, flip,
    isWriting: task.busy, isAdding: adding.busy, busy: task.busy || adding.busy, problem: task.problem || adding.problem,
  };
}

type WrittenRowProps = { step: WrittenStep; isOff: boolean; isBusy: boolean; onFlip: () => void };

// One written step, ticked to land: its goal, then where, who and the flags as chips.
function WrittenRow({ step, isOff, isBusy, onFlip }: WrittenRowProps): JSX.Element {
  return (
    <li class={"story-start-row" + (isOff ? " off" : "")}>
      <Check checked={!isOff} disabled={isBusy} ariaLabel={step.goal} onChange={onFlip}
        label={<span class="story-start-text"><b>{step.goal}</b>
          <span class="cat-chips">
            {step.where && <Named isKnown={!!step.area_id}>{step.where}</Named>}
            {step.who.map((name, index) => <Named key={index} isKnown={!step.who_missing.includes(name)}>{name}</Named>)}
            {step.needs.map((flag) => <span key={"n" + flag} class="chip info">{t("needs {flag}", { flag })}</span>)}
            {step.gives.map((flag) => <span key={"g" + flag} class="chip info">{t("gives {flag}", { flag })}</span>)}
          </span></span>} />
    </li>
  );
}

type WriterState = ReturnType<typeof useStepsWriter>;

function WrittenList({ writer }: { writer: WriterState }): JSX.Element {
  if (!writer.wrote) {
    return <span class="hint">{t("The writer breaks it into steps, each with where, who, and the flags it needs and gives, listed here first: tick what should land. Ctrl+Enter writes.")}</span>;
  }
  return (
    <div class="handoff-field"><span class="field-cap">{t("what lands in the quest")}</span>
      <ul class="story-start-list story-write-list" aria-label={t("what the writer wrote")}>
        {writer.wrote.steps.map((step, index) => <WrittenRow key={index} step={step} isOff={writer.off.has(index)} isBusy={writer.busy} onFlip={() => writer.flip(index)} />)}
      </ul>
      <span class="hint">{t("What is ticked is added after the quest's steps. Change or remove any of it there.")}</span>
    </div>
  );
}

function WriterFooter({ writer, onClose }: { writer: WriterState; onClose: () => void }): JSX.Element {
  const { busy, isWriting, isAdding, wrote, clean, kept } = writer;
  return (
    <div class="dialog-footer">
      <span class="hint grow">{isWriting ? t("writing… close this and it goes on; the title bar says when it is ready")
        : wrote ? tn(wrote.steps.length, "the writer wrote {n} step", "the writer wrote {n} steps") : ""}</span>
      <button type="button" class="btn text" disabled={isAdding} onClick={onClose}>{isWriting ? t("close") : t("cancel")}</button>
      {wrote && <button type="button" class="btn tonal" disabled={busy || !clean} onClick={writer.write}>{t("write again")}</button>}
      <button type="button" class="btn filled" disabled={busy || !clean || (!!wrote && kept.length === 0)} onClick={wrote ? writer.add : writer.write}>
        {wrote ? tn(kept.length, "add {n} step", "add {n} steps") : t("write steps")}</button>
    </div>
  );
}

type StepsDialogProps = { sessionId: string; quest: { id: string; name: string }; onAdded: (count: number) => void; onClose: () => void };

export function StepsDialog({ sessionId, quest, onAdded, onClose }: StepsDialogProps): JSX.Element {
  const writer = useStepsWriter(sessionId, quest.id, onAdded);
  const { text, busy } = writer;
  return (
    <Dialog label={t("steps from writing")} className="story-write" locked={writer.isAdding} onClose={onClose}>
      <DialogHeader title={t("steps from writing")} step={quest.name} disabled={writer.isAdding} onClose={onClose} />
      <div class="dialog-body story-write-body">
        <ModelOffline what={t("writing steps")} />
        <label class="handoff-field"><span class="field-cap">{t("what happens in the quest?")}</span>
          <TextArea bare className="notes-box story-write-text" rows="4" label={t("what happens in the quest")} value={text} maxLength={MAX} autoFocus disabled={busy}
            placeholder={t("Fox Girl asks the miller for the sluice key; he will not give it up until the imps are gone from the millrace. She clears them, he softens, and she opens the sluice.")}
            onInput={(e) => writer.setText(e.currentTarget.value)}
            onSubmit={() => writer.clean && writer.write()} />
          <span class="story-count mono">{text.length} / {MAX}</span></label>
        <WrittenList writer={writer} />
        <DialogError error={writer.problem} />
      </div>
      <WriterFooter writer={writer} onClose={onClose} />
    </Dialog>
  );
}
