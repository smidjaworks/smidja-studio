// The form a quest's step row unfolds into (story canvas 2026-10-29, 2D), two columns wide:
// goal, where, staging, who and its dialog; needs, gives, its state and what it owes. A field is
// saved when it is left (a chip at once). Drawn by the quest's card (quest.tsx).

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { MenuButton } from "../../ui/menus.js";
import { Chip } from "../../ui/chip.js";
import { GoTo } from "../../ui/empty.js";
import { IconQuote } from "../../ui/icons.js";
import { Avatar } from "../../shared/catalog_status.js";
import { OwedChip, OwedStrip } from "../../shared/owed.js";
import { makeOwed, portraitUrl } from "./model.js";
import type { Character, StepView } from "./model.js";

type StepState = StepView["state"];
export type StepPatch = Omit<BodyOf<"saveQuestStep">, "id" | "quest_id">;

export const STATES: StepState[] = ["todo", "begun", "done"];
const STATE_WORDS: Record<string, () => string> = { todo: () => t("to do"), begun: () => t("begun"), done: () => t("done") };
export const stateWords = (state: string): string => (STATE_WORDS[state] ? STATE_WORDS[state]() : state);
const STAGINGS = (): [StepView["staging"], string][] => [["overlay", t("overlay")], ["in_world", t("in the world")], ["bark", t("bark")]];

type LabelledProps = { label: Children; hint?: string; children: Children };

// A control under its caption (the catalog's Field is a stage's; a panel keeps its own knob).
function Labelled({ label, hint = "", children }: LabelledProps): JSX.Element {
  return <div class="knob story-field"><span class="knob-label">{label}{hint && <> <span class="hint">{hint}</span></>}</span>{children}</div>;
}

type FlagChipsProps = { label: string; flags: string[]; all: string[]; onChange: (flags: string[]) => void; hint: string };

// Chips of flag names with a field to add one; `all` offers the story's other flags under "known".
function FlagChips({ label, flags, all, onChange, hint }: FlagChipsProps): JSX.Element {
  const [typed, setTyped] = useState("");
  const add = (name: string): void => { const clean = name.trim(); if (clean && !flags.includes(clean)) onChange([...flags, clean]); setTyped(""); };
  const known = all.filter((flag) => !flags.includes(flag));
  return (
    <Labelled label={label} hint={hint}>
      <div class="cat-chips story-flags">
        {flags.map((flag) => <Chip key={flag} className="info" label={flag} removeLabel={t("take {name} out", { name: flag })} onRemove={() => onChange(flags.filter((other) => other !== flag))}>{flag}</Chip>)}
        <TextField bare={true} className="story-flag-input" label={t("add a flag to {list}", { list: label })} value={typed} placeholder={t("+ flag, Enter adds")}
          maxLength={60} onInput={(e) => setTyped(e.currentTarget.value)} onEnter={() => add(typed)} onBlur={() => typed.trim() && add(typed)} />
        {known.length > 0 && <MenuButton label={t("known")} caret={true} className="small" title={t("a flag the story already uses")}
          items={known.map((flag) => ({ id: flag, label: flag }))} onPick={add} />}
      </div>
    </Labelled>
  );
}

type WhoChipsProps = { who: StepView["who"]; characters: Character[]; onChange: (ids: string[]) => void };

// The characters in a step as chips, and a menu to add one the catalog has.
function WhoChips({ who, characters, onChange }: WhoChipsProps): JSX.Element {
  const left = characters.filter((character) => !who.some((inStep) => inStep.id === character.id));
  return (
    <Labelled label={t("who")}>
      <div class="cat-chips">
        {who.map((inStep) => <Chip key={inStep.id} label={inStep.name} removeLabel={t("take {name} out", { name: inStep.name })} onRemove={() => onChange(who.filter((other) => other.id !== inStep.id).map((other) => other.id))}>
          <Avatar name={inStep.name} size="s" src={portraitUrl(inStep)} /> {inStep.name}</Chip>)}
        {characters.length === 0
          ? <span class="hint">{t("no characters in the catalog yet")} <GoTo href="#/catalog">{t("make one in the catalog")}</GoTo></span>
          : <MenuButton label={t("+ a character…")} className="small" disabled={left.length === 0} title={left.length ? t("a character of the catalog") : t("every character is in it")}
            items={left.map((character) => ({ id: character.id, label: character.name }))} onPick={(id: string) => onChange([...who.map((inStep) => inStep.id), id])} />}
      </div>
    </Labelled>
  );
}

type StepDialogFieldProps = { dialog: StepView["dialog"]; onOpenDialog: (id: string) => void; onWriteDialog: () => void };

// The step's dialog, to open, or a way to write one.
function StepDialogField({ dialog, onOpenDialog, onWriteDialog }: StepDialogFieldProps): JSX.Element {
  return (
    <Labelled label={t("dialog")} hint={t("what is said in this step")}>
      <div class="cat-chips">
        {dialog
          ? <><button type="button" class="btn tonal small" onClick={() => onOpenDialog(dialog.id)}><IconQuote size="sm" /> {dialog.name}</button>
            <span class="hint">{tn(dialog.lines, "{n} line", "{n} lines")}</span><OwedChip count={dialog.owed} /></>
          : <><span class="hint">{t("none")}</span><button type="button" class="btn tonal small" onClick={onWriteDialog}><IconQuote size="sm" /> {t("write one…")}</button></>}
      </div>
    </Labelled>
  );
}

type StepFormProps = {
  step: StepView;
  areas: Schema<"NamedRef">[];
  characters: Character[];
  flags: string[];
  save: (patch: StepPatch) => unknown;
  onRemove: () => void;
  onOpenDialog: (id: string) => void;
  onWriteDialog: () => void;
};

// Goal, where, staging, who and the dialog.
function StepFirstColumn({ step, areas, characters, save, onOpenDialog, onWriteDialog }: StepFormProps): JSX.Element {
  const [goal, setGoal] = useState(step.goal);
  useEffect(() => setGoal(step.goal), [step.goal]);
  const areaOptions = [{ value: "", label: t("not said") }, ...areas.map((area) => ({ value: area.id, label: area.name }))];
  return (
    <div class="story-unfold-col">
      <Labelled label={t("goal")}>
        <TextArea bare className="cat-notes story-goal" rows="3" label={t("goal")} value={goal} placeholder={t("what the player does here, in a sentence")}
          onInput={(e) => setGoal(e.currentTarget.value)} onBlur={() => goal !== step.goal && save({ goal })} />
      </Labelled>
      <div class="story-unfold-row">
        <Labelled label={t("where")}>
          <SelectBox label={t("where")} value={step.area_id || ""} options={areaOptions} searchable={areas.length > 6}
            onChange={(e) => save({ area_id: e.currentTarget.value || null })} />
          {areas.length === 0 && <span class="hint">{t("no areas yet")} <GoTo href="#/levels">{t("make a level")}</GoTo></span>}
        </Labelled>
        <Labelled label={t("staging")} hint={t("how the beat is shown")}>
          <Segmented label={t("staging")} value={step.staging} options={STAGINGS()} onChange={(staging) => save({ staging })} />
        </Labelled>
      </div>
      <WhoChips who={step.who} characters={characters} onChange={(ids) => save({ who: ids })} />
      <StepDialogField dialog={step.dialog} onOpenDialog={onOpenDialog} onWriteDialog={onWriteDialog} />
    </div>
  );
}

// Needs, gives, its state and what it owes.
function StepSecondColumn({ step, flags, save }: Pick<StepFormProps, "step" | "flags" | "save">): JSX.Element {
  return (
    <div class="story-unfold-col">
      <FlagChips label={t("needs")} hint={t("flags set before this step can start")} flags={step.needs} all={flags} onChange={(list) => save({ needs: list })} />
      <FlagChips label={t("gives")} hint={t("flags this step sets when done")} flags={step.gives} all={flags} onChange={(list) => save({ gives: list })} />
      <Labelled label={t("state")}>
        <Segmented label={t("state")} value={step.state} options={STATES.map((state) => [state, stateWords(state)])} onChange={(state) => save({ state })} />
      </Labelled>
      {step.owed.length > 0 && <Labelled label={tn(step.owed.length, "owed · {n}", "owed · {n}")}>
        <OwedStrip items={step.owed} onMake={makeOwed} label={t("what this step owes")} showLabel={false} />
      </Labelled>}
    </div>
  );
}

// The form a row unfolds into. `save(patch)` posts and reads again; text is saved when left.
export function StepForm(props: StepFormProps): JSX.Element {
  return (
    <div class="story-unfold" role="region" aria-label={t("step {n}", { n: props.step.position + 1 })}>
      <StepFirstColumn {...props} />
      <StepSecondColumn step={props.step} flags={props.flags} save={props.save} />
      <div class="story-unfold-foot">
        <span class="hint">{t("saved when a field is left · ↑ ↓ unfold the step above or below · Esc folds")}</span>
        <span class="grow"></span>
        <button type="button" class="btn text remove" onClick={props.onRemove}>{t("remove step…")}</button>
      </div>
    </div>
  );
}
