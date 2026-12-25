// One quest as its card (story canvas 2026-10-29, 1D), on the right of the outline: its head (the
// name, renamed in place; its kind; its status, read from the steps; its act, ‹ › to the quests
// before and after it, ⋯ to remove it), its summary, its steps as a table, and what it owes along
// the foot.
//
// A step's row unfolds (2D): clicking a row opens its form right under it (step_form.tsx), two
// columns wide -- goal, where, staging, who; needs, gives, what the step owes -- while the other
// rows stay, so the quest is still readable; one row open at a time, ↑ ↓ unfold the step above or
// below, Escape folds. A field is saved when it is left (a chip at once). A click on a row's pip
// moves the step on: planned → in progress → done. "+ step" adds an empty step and unfolds it; "+ steps
// from writing…" opens the writer (sentence.tsx, 2B). A step's *dialog* field opens its dialog
// page (dialog.tsx, 3E), or writes one.

import type { JSX } from "preact";
import { Fragment } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, w } from "../../lib/i18n.js";
import { defineKeys, useKeymap } from "../../lib/keymap.js";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { placeHref } from "../../lib/route.js";
import { goneOr, refusedBy, useBanner } from "../../ui/banner.js";
import { SelectBox } from "../../ui/select.js";
import { TextArea } from "../../ui/fields.js";
import { Chip, ChipGroup } from "../../ui/chip.js";
import { CouldNotLoad, EmptyState, Loading } from "../../ui/empty.js";
import { IconChevronLeft, IconChevronRight, IconPencil, IconPlus, IconStory } from "../../ui/icons.js";
import { IconButton } from "../../ui/icon_button.js";
import { ItemMenu } from "../../shared/item_menu.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { OwedChip, OwedStrip } from "../../shared/owed.js";
import { QuestStatus, StepRow, StepsHead, WhoChip, stateWords } from "../../shared/story_rows.js";
import { openSteps } from "./sentence.js";
import { STATES, StepForm } from "./step_form.js";
import type { StepPatch } from "./step_form.js";
import { StoryTitle } from "./title.js";
import { kindWords, makeOwed } from "./model.js";
import type { Character, OverviewAct, QuestView, StepView } from "./model.js";

// The unfolded step's keys (settings › keys).
defineKeys("story.step", {
  fold: { keys: ["escape"], label: w("fold the step"), fixed: true },
  up: { keys: ["arrowup"], label: w("the step above") },
  down: { keys: ["arrowdown"], label: w("the step below") },
});

const KINDS: QuestView["quest"]["kind"][] = ["main", "side", "barks"];
type QuestPatch = Omit<BodyOf<"saveQuest">, "id">;

// A step's state as its round pip; a click moves it on.
function StatePip({ state, onNext }: { state: string; onNext: () => void }): JSX.Element {
  const words = stateWords(state);
  return <button type="button" class={"story-pip " + state} title={t("{state} · click to move it on", { state: words })}
    aria-label={t("state: {state}", { state: words })} onClick={(e) => { e.stopPropagation(); onNext(); }}></button>;
}

type QuestCardProps = {
  questId: string;
  version: number;
  acts: OverviewAct[];
  characters: Character[];
  onOpen: (id: string) => void;
  onOpenDialog: (id: string) => void;
  onChanged: () => void;
  onRemoved: () => void;
};

// The quest read from the server, the step unfolded (walked by the keys), and every change.
function useQuest({ questId, version, onOpenDialog, onChanged, onRemoved }: QuestCardProps) {
  const showBanner = useBanner();
  const asked = useAnswer(() => api.story.quest(questId), [questId, version], goneOr(showBanner, onRemoved));
  const { answer: view, reload: load } = asked;
  const [unfolded, setUnfolded] = useState<string | null>(null);
  const steps = view ? view.quest.steps : [];
  const at = steps.findIndex((step) => step.id === unfolded);
  useKeymap("story.step", {
    fold: () => setUnfolded(null),
    down: () => { if (at < steps.length - 1) setUnfolded(steps[at + 1].id); },
    up: () => { if (at > 0) setUnfolded(steps[at - 1].id); },
  }, { typing: "escape", active: at >= 0 });
  const failed = (e: Error): void => { showBanner.error(e); load(); };
  const refused = refusedBy(showBanner);
  return {
    view, problem: asked.error, reread: load, steps, unfolded, setUnfolded,
    saveQuest: (patch: QuestPatch) => api.story.quests.save({ id: questId, ...patch }).then(() => onChanged()).catch(failed),
    saveStep: (id: string, patch: StepPatch) => api.story.steps.save({ id, ...patch }).then(() => onChanged()).catch(failed),
    addStep: () => api.story.steps.save({ quest_id: questId }).then((made) => { setUnfolded(made.id); onChanged(); }).catch(failed),
    writeDialog: (step: StepView) => api.story.dialogs.save({ step_id: step.id }).then((made) => onOpenDialog(made.id)).catch(failed),
    removeStep: (step: StepView) => api.story.steps.remove(step.id).then(() => { if (unfolded === step.id) setUnfolded(null); onChanged(); }).catch(refused),
    removeQuest: (name: string) => api.story.quests.remove(questId).then(() => { showBanner.done(t("removed {name}", { name })); onRemoved(); }).catch(refused),
  };
}

type QuestState = ReturnType<typeof useQuest>;

type QuestHeadProps = { view: QuestView; acts: OverviewAct[]; quest: QuestState; onOpen: (id: string) => void; onRemove: () => void };

function QuestHead({ view, acts, quest, onOpen, onRemove }: QuestHeadProps): JSX.Element {
  const [isRenaming, setRenaming] = useState(false);
  const { name, kind } = view.quest;
  const actOptions = acts.map((act, index) => ({ value: act.id, label: act.name, detail: t("act {n}", { n: index + 1 }) }));
  return (
    <div class="story-card-head row gap-10">
      <StoryTitle name={name} label={t("quest name")} onRename={(renamed) => quest.saveQuest({ name: renamed })} isRenaming={isRenaming} onRenaming={setRenaming} />
      <ChipGroup label={t("kind")} value={kind} options={KINDS.map((each) => [each, kindWords(each)])} onChange={(next) => quest.saveQuest({ kind: next })} className="story-kind" />
      <QuestStatus status={view.quest.status} />
      <span class="grow"></span>
      <SelectBox label={t("act")} variant="chip" value={view.quest.act_id} options={actOptions} onChange={(e) => quest.saveQuest({ act_id: e.currentTarget.value })} />
      <IconButton icon={IconChevronLeft} label={t("the quest before")} disabled={!view.prev} onClick={() => view.prev && onOpen(view.prev)} />
      <IconButton icon={IconChevronRight} label={t("the quest after")} disabled={!view.next} onClick={() => view.next && onOpen(view.next)} />
      <ItemMenu label={t("more for {name}", { name })} items={[{ id: "rename", label: t("rename…"), icon: <IconPencil size="md" />, onPick: () => setRenaming(true) }]} onRemove={onRemove} />
    </div>
  );
}

type FlagLink = { flag: string; quests: Schema<"NamedRef">[] };

// The flags the quest needs (and from which quests) or gives (and to which), as chips and links.
function FlagLines({ label, flags, arrow, onOpen }: { label: string; flags: FlagLink[]; arrow: string; onOpen: (id: string) => void }): JSX.Element {
  return (
    <>
      <span class="micro">{label}</span>
      {flags.map(({ flag, quests }) => <span key={flag} class="story-flag-line"><Chip className="info" label={flag}>{flag}</Chip>
        {quests.length > 0 && <span class="hint">{arrow} {quests.map((other) => <a key={other.id} href={placeHref("story", { quest: other.id })} onClick={(e) => { e.preventDefault(); onOpen(other.id); }}>{other.name}</a>)
          .reduce<Children[]>((list, link, index) => (index ? [...list, ", ", link] : [link]), [])}</span>}</span>)}
    </>
  );
}

// The quest's summary, saved when the field is left.
function Summary({ view, quest }: { view: QuestView; quest: QuestState }): JSX.Element {
  const [summary, setSummary] = useState<string | null>(null);
  return (
    <TextArea bare className="notes-box story-summary" rows="2" label={t("summary")} placeholder={t("what the quest is about, in a sentence or two")}
      value={summary ?? view.quest.summary} onInput={(e) => setSummary(e.currentTarget.value)}
      onBlur={() => { if (summary !== null && summary !== view.quest.summary) quest.saveQuest({ summary }); setSummary(null); }} />
  );
}

type StepLineProps = { step: StepView; index: number; isUnfolded: boolean; onFold: () => void; onNext: () => void };

// A step's row in the card: the shared row, its pip moving the step on, a click unfolding it.
function StepLine({ step, index, isUnfolded, onFold, onNext }: StepLineProps): JSX.Element {
  return (
    <StepRow n={index + 1} goal={step.goal} where={step.where ? step.where.name : null} dialog={step.dialog ? step.dialog.name : null}
      className={isUnfolded ? "lit" : ""} isUnfolded={isUnfolded} onClick={onFold}
      pip={<StatePip state={step.state} onNext={onNext} />}
      who={step.who.length ? step.who.map((inStep) => <WhoChip key={inStep.id} who={inStep} />) : <span class="hint">—</span>}
      tail={<OwedChip count={step.owed.length} />} />
  );
}

type StepsTableProps = { view: QuestView; characters: Character[]; quest: QuestState; onOpenDialog: (id: string) => void; onRemove: (step: StepView) => void };

// The steps as rows, the unfolded one with its form under it.
function StepsTable({ view, characters, quest, onOpenDialog, onRemove }: StepsTableProps): JSX.Element {
  const { steps, unfolded, setUnfolded } = quest;
  // The quest's characters, with the portraits the overview knows.
  const withPortraits = view.characters.map((character) => ({ ...character, portrait: characters.find((known) => known.id === character.id)?.portrait ?? null }));
  const nextState = (step: StepView): StepView["state"] => STATES[(STATES.indexOf(step.state) + 1) % STATES.length];
  return (
    <div class="story-steps" role="table" aria-label={t("steps")}>
      <StepsHead tail={t("owed")} />
      {steps.length === 0 && <div role="row"><div role="cell">
        <EmptyState inline icon={IconStory} title={t("no steps yet")}>{t("A step is one beat: where it happens, who is in it, what it needs and gives.")}</EmptyState></div></div>}
      {steps.map((step, index) => <Fragment key={step.id}>
        <StepLine step={step} index={index} isUnfolded={step.id === unfolded} onFold={() => setUnfolded(step.id === unfolded ? null : step.id)}
          onNext={() => quest.saveStep(step.id, { state: nextState(step) })} />
        {step.id === unfolded && <div role="row"><div role="cell"><StepForm step={step} areas={view.areas} characters={withPortraits}
          flags={view.flags} save={(patch) => quest.saveStep(step.id, patch)} onRemove={() => onRemove(step)}
          onOpenDialog={onOpenDialog} onWriteDialog={() => quest.writeDialog(step)} /></div></div>}
      </Fragment>)}
    </div>
  );
}

export function QuestCard(props: QuestCardProps): JSX.Element {
  const quest = useQuest(props);
  const [removing, setRemoving] = useState<"quest" | StepView | null>(null);
  const { view, steps } = quest;
  if (view === null && quest.problem) {
    return <div class="story-card"><CouldNotLoad title={t("the quest could not be read")} error={quest.problem} onRetry={quest.reread} /></div>;
  }
  if (view === null) return <div class="story-card"><Loading>{t("reading the quest…")}</Loading></div>;
  const { name } = view.quest;
  return (
    <div class="story-card" aria-label={name}>
      <QuestHead view={view} acts={props.acts} quest={quest} onOpen={props.onOpen} onRemove={() => setRemoving("quest")} />
      <Summary view={view} quest={quest} />
      {(view.needs.length > 0 || view.gives.length > 0) && <div class="story-flag-lines">
        {view.needs.length > 0 && <FlagLines label={t("needs")} arrow="←" onOpen={props.onOpen} flags={view.needs.map((need) => ({ flag: need.flag, quests: need.from }))} />}
        {view.gives.length > 0 && <FlagLines label={t("gives")} arrow="→" onOpen={props.onOpen} flags={view.gives.map((give) => ({ flag: give.flag, quests: give.to }))} />}
      </div>}
      <StepsTable view={view} characters={props.characters} quest={quest} onOpenDialog={props.onOpenDialog} onRemove={setRemoving} />
      <div class="cat-row">
        <button type="button" class="btn tonal small" onClick={quest.addStep}><IconPlus size="md" /> {t("step")}</button>
        <button type="button" class="btn tonal small" onClick={() => openSteps(view.quest, { onAdded: props.onChanged })}><IconPlus size="md" /> {t("steps from writing…")}</button>
        <span class="hint">{t("a step opens under its row; ↑ ↓ walk the steps")}</span>
      </div>
      <OwedStrip items={view.owed} onMake={makeOwed} />
      {removing === "quest" && <RemoveDialog what={name} kind={t("quest")} goes={[[t("steps"), steps.length]]}
        stays={t("The catalog's characters, areas and pictures stay.")} onConfirm={() => quest.removeQuest(name)} onClose={() => setRemoving(null)} />}
      {removing && removing !== "quest" && <RemoveDialog what={removing.goal || t("untitled step")} kind={t("step")}
        onConfirm={() => quest.removeStep(removing)} onClose={() => setRemoving(null)} />}
    </div>
  );
}
