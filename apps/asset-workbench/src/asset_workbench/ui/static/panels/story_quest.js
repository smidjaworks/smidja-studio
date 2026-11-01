"use strict";

// One quest as its card (story canvas 2026-10-29, 1D), on the right of the outline: its head (the
// name, renamed in place; its kind; its status, read from the steps; its act, ‹ › to the quests
// before and after it, ⋯ to remove it), its summary, its steps as a table, and what it owes along
// the foot.
//
// A step's row unfolds (2D): clicking a row opens its form right under it, two columns wide --
// goal, where, staging, who; needs, gives, what the step owes -- while the other rows stay, so
// the quest is still readable; one row open at a time, ↑ ↓ unfold the step above or below, Escape
// folds. A field is saved when it is left (a chip at once). A click on a row's pip moves the step
// on: to do → begun → done. "+ step" adds an empty step and unfolds it; "+ steps from writing…"
// opens the writer (story_sentence.js, 2B). A step's *dialog* field opens its dialog page
// (story_dialog.js, 3E), or writes one.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t, tn, w } from "../lib/i18n.js";
import { defineKeys, useKeymap } from "../lib/keymap.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Segmented } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { TextArea, TextField } from "../ui/fields.js";
import { MenuButton } from "../ui/menus.js";
import { Chip, ChipGroup } from "../ui/chip.js";
import { EmptyState, GoTo, Loading } from "../ui/empty.js";
import { IconChevronLeft, IconChevronRight, IconPencil, IconPlus, IconQuote, IconStory } from "../ui/icons.js";
import { ItemMenu } from "../shared/item_menu.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { Avatar } from "../shared/catalog_status.js";
import { OwedChip, OwedStrip } from "../shared/owed.js";
import { StepsDialog } from "./story_sentence.js";

// A control under its caption (the catalog's Field is a stage's; a panel keeps its own knob).
function Labelled({ label, hint = "", children }) {
  return html`<div class="knob story-field"><span class="knob-label">${label}${hint && html` <span class="hint">${hint}</span>`}</span>${children}</div>`;
}

// The unfolded step's keys (settings › keys).
defineKeys("story.step", {
  fold: { keys: ["escape"], label: w("fold the step"), fixed: true },
  up: { keys: ["arrowup"], label: w("the step above") },
  down: { keys: ["arrowdown"], label: w("the step below") },
});

const STATES = ["todo", "begun", "done"];
const STATE_WORDS = { todo: () => t("to do"), begun: () => t("begun"), done: () => t("done") };
const STATUS = { planned: { cls: "planned", words: () => t("planned") }, in_progress: { cls: "wip", words: () => t("in progress") }, done: { cls: "done", words: () => t("done") } };
const STAGINGS = () => [["overlay", t("overlay")], ["in_world", t("in the world")], ["bark", t("bark")]];
const KINDS = () => [["main", t("main")], ["side", t("side")], ["barks", t("barks")]];

// Where *make…* goes for an owed thing: a background is made in levels (an area that is not there
// yet too), a portrait or a character in the catalog; a flag or a dialog is only named.
export function makeOwed(item) {
  if (item.kind === "background") location.hash = `#/levels?level=${encodeURIComponent(item.id)}`;
  else if (item.kind === "area") location.hash = "#/levels";
  else if (item.kind === "portrait" || item.kind === "character") location.hash = "#/catalog";
}

const portraitUrl = (who) => (who.portrait && who.portrait.ok && who.portrait.kind === "library" ? `/library/image/${who.portrait.ref}?w=64` : "");

// A step's state as its round pip; a click moves it on.
function StatePip({ state, onNext }) {
  const words = STATE_WORDS[state] ? STATE_WORDS[state]() : state;
  return html`<button type="button" class=${"story-pip " + state} title=${t("{state} · click to move it on", { state: words })}
    aria-label=${t("state: {state}", { state: words })} onClick=${(e) => { e.stopPropagation(); onNext(); }}></button>`;
}

// Chips of flag names with a field to add one; `all` offers the story's other flags under "known".
function FlagChips({ label, flags, all, onChange, hint }) {
  const [typed, setTyped] = useState("");
  const add = (name) => { const clean = name.trim(); if (clean && !flags.includes(clean)) onChange([...flags, clean]); setTyped(""); };
  const known = all.filter((f) => !flags.includes(f));
  return html`<${Labelled} label=${label} hint=${hint}>
    <div class="cat-chips story-flags">
      ${flags.map((f) => html`<${Chip} key=${f} className="info" label=${f} removeLabel=${t("take {name} out", { name: f })} onRemove=${() => onChange(flags.filter((x) => x !== f))}>${f}<//>`)}
      <${TextField} bare=${true} className="story-flag-input" label=${t("add a flag to {list}", { list: label })} value=${typed} placeholder=${t("+ flag, Enter adds")}
        maxLength=${60} onInput=${(e) => setTyped(e.currentTarget.value)} onEnter=${() => add(typed)} onBlur=${() => typed.trim() && add(typed)} />
      ${known.length > 0 && html`<${MenuButton} label=${t("known")} caret=${true} className="small" title=${t("a flag the story already uses")}
        items=${known.map((f) => ({ id: f, label: f }))} onPick=${add} />`}
    </div>
  <//>`;
}

// The characters in a step as chips, and a menu to add one the catalog has.
function WhoChips({ who, characters, onChange }) {
  const left = characters.filter((c) => !who.some((w) => w.id === c.id));
  return html`<${Labelled} label=${t("who")}>
    <div class="cat-chips">
      ${who.map((w) => html`<${Chip} key=${w.id} label=${w.name} removeLabel=${t("take {name} out", { name: w.name })} onRemove=${() => onChange(who.filter((x) => x.id !== w.id).map((x) => x.id))}>
        <${Avatar} name=${w.name} size="s" src=${portraitUrl(w)} /> ${w.name}<//>`)}
      ${characters.length === 0
        ? html`<span class="hint">${t("no characters in the catalog yet")} <${GoTo} href="#/catalog">${t("make one in the catalog")}<//></span>`
        : html`<${MenuButton} label=${t("+ a character…")} className="small" disabled=${left.length === 0} title=${left.length ? t("a character of the catalog") : t("every character is in it")}
            items=${left.map((c) => ({ id: c.id, label: c.name }))} onPick=${(id) => onChange([...who.map((w) => w.id), id])} />`}
    </div>
  <//>`;
}

// The form a row unfolds into. `save(patch)` posts and reads again; text is saved when left.
function StepForm({ step, areas, characters, flags, save, onRemove, onOpenDialog, onWriteDialog }) {
  const [goal, setGoal] = useState(step.goal);
  useEffect(() => setGoal(step.goal), [step.goal]);
  const areaOptions = [{ value: "", label: t("not said") }, ...areas.map((a) => ({ value: a.id, label: a.name }))];
  return html`<div class="story-unfold" role="region" aria-label=${t("step {n}", { n: step.position + 1 })}>
    <div class="story-unfold-col">
      <${Labelled} label=${t("goal")}>
        <${TextArea} bare className="cat-notes story-goal" rows="3" label=${t("goal")} value=${goal} placeholder=${t("what the player does here, in a sentence")}
          onInput=${(e) => setGoal(e.currentTarget.value)} onBlur=${() => goal !== step.goal && save({ goal })} />
      <//>
      <div class="story-unfold-row">
        <${Labelled} label=${t("where")}>
          <${SelectBox} label=${t("where")} value=${step.area_id || ""} options=${areaOptions} searchable=${areas.length > 6}
            onChange=${(e) => save({ area_id: e.currentTarget.value || null })} />
          ${areas.length === 0 && html`<span class="hint">${t("no areas yet")} <${GoTo} href="#/levels">${t("make a level")}<//></span>`}
        <//>
        <${Labelled} label=${t("staging")} hint=${t("how the beat is shown")}>
          <${Segmented} label=${t("staging")} value=${step.staging} options=${STAGINGS()} onChange=${(v) => save({ staging: v })} />
        <//>
      </div>
      <${WhoChips} who=${step.who} characters=${characters} onChange=${(ids) => save({ who: ids })} />
      <${Labelled} label=${t("dialog")} hint=${t("what is said in this step")}>
        <div class="cat-chips">
          ${step.dialog
            ? html`<button type="button" class="btn tonal small" onClick=${() => onOpenDialog(step.dialog.id)}><${IconQuote} size="sm" /> ${step.dialog.name}</button>
                <span class="hint">${tn(step.dialog.lines, "{n} line", "{n} lines")}</span><${OwedChip} count=${step.dialog.owed} />`
            : html`<span class="hint">${t("none")}</span><button type="button" class="btn tonal small" onClick=${onWriteDialog}><${IconQuote} size="sm" /> ${t("write one…")}</button>`}
        </div>
      <//>
    </div>
    <div class="story-unfold-col">
      <${FlagChips} label=${t("needs")} hint=${t("flags set before this step can start")} flags=${step.needs} all=${flags} onChange=${(list) => save({ needs: list })} />
      <${FlagChips} label=${t("gives")} hint=${t("flags this step sets when done")} flags=${step.gives} all=${flags} onChange=${(list) => save({ gives: list })} />
      <${Labelled} label=${t("state")}>
        <${Segmented} label=${t("state")} value=${step.state} options=${STATES.map((s) => [s, STATE_WORDS[s]()])} onChange=${(v) => save({ state: v })} />
      <//>
      ${step.owed.length > 0 && html`<${Labelled} label=${tn(step.owed.length, "owed · {n}", "owed · {n}")}>
        <${OwedStrip} items=${step.owed} onMake=${makeOwed} label=${t("what this step owes")} showLabel=${false} />
      <//>`}
    </div>
    <div class="story-unfold-foot">
      <span class="hint">${t("saved when a field is left · ↑ ↓ unfold the step above or below · Esc folds")}</span>
      <span class="grow"></span>
      <button type="button" class="btn text remove" onClick=${onRemove}>${t("remove step…")}</button>
    </div>
  </div>`;
}

export function QuestCard({ questId, version, acts, characters, onOpen, onOpenDialog, onChanged, onRemoved }) {
  const showBanner = useBanner();
  const [data, , load] = useAnswer(() => api.story.quest(questId), [questId, version], {
    onError: (e) => { showBanner.error(e); if (e && e.status === 404) onRemoved(); },
  });
  const [unfolded, setUnfolded] = useState(null);
  const [renaming, setRenaming] = useState(false);
  const [name, setName] = useState("");
  const [summary, setSummary] = useState(null);
  const [removing, setRemoving] = useState(null); // "quest" | a step
  const [writing, setWriting] = useState(false);
  const nameBox = useRef(null);
  useEffect(() => { if (renaming) nameBox.current?.focus(); }, [renaming]);

  const quest = data ? data.quest : null;
  const steps = quest ? quest.steps : [];
  const at = steps.findIndex((s) => s.id === unfolded);
  useKeymap("story.step", {
    fold: () => setUnfolded(null),
    down: () => { if (at < steps.length - 1) setUnfolded(steps[at + 1].id); },
    up: () => { if (at > 0) setUnfolded(steps[at - 1].id); },
  }, { typing: "escape", active: at >= 0 });

  const failed = (e) => { showBanner.error(e); load(); };
  const saveQuest = (patch) => api.story.quests.save({ id: questId, ...patch }).then(() => onChanged()).catch(failed);
  const saveStep = (id, patch) => api.story.steps.save({ id, ...patch }).then(() => onChanged()).catch(failed);
  const addStep = () => api.story.steps.save({ quest_id: questId }).then((made) => { setUnfolded(made.id); onChanged(); }).catch(failed);
  const writeDialog = (step) => api.story.dialogs.save({ step_id: step.id }).then((made) => onOpenDialog(made.id)).catch(failed);
  const removeStep = (step) => api.story.steps.remove(step.id).then(() => { if (unfolded === step.id) setUnfolded(null); onChanged(); }).catch((e) => { showBanner.error(e); return false; });
  const removeQuest = () => api.story.quests.remove(questId).then(() => { showBanner.done(t("removed {name}", { name: quest.name })); onRemoved(); }).catch((e) => { showBanner.error(e); return false; });
  const rename = () => { setRenaming(false); const clean = name.trim(); if (clean && clean !== quest.name) saveQuest({ name: clean }); };

  if (data === null) return html`<div class="story-card"><${Loading}>${t("reading the quest…")}<//></div>`;
  const status = STATUS[quest.status] || STATUS.planned;
  const actOptions = acts.map((a, i) => ({ value: a.id, label: a.name, detail: t("act {n}", { n: i + 1 }) }));
  const flagWords = (list, key, arrow) => list.map((f) => html`<span key=${f.flag} class="story-flag-line"><${Chip} className="info" label=${f.flag}>${f.flag}<//>
    ${f[key].length > 0 && html`<span class="hint">${arrow} ${f[key].map((q) => html`<a key=${q.id} href=${`#/story?quest=${q.id}`} onClick=${(e) => { e.preventDefault(); onOpen(q.id); }}>${q.name}</a>`).reduce((acc, el, i) => (i ? [...acc, ", ", el] : [el]), [])}</span>`}</span>`);

  return html`<div class="story-card" aria-label=${quest.name}>
    <div class="story-card-head">
      ${renaming
        ? html`<${TextField} bare=${true} className="story-rename" label=${t("quest name")} value=${name} maxLength=${120} inputRef=${nameBox}
            onInput=${(e) => setName(e.currentTarget.value)} onEnter=${rename} onBlur=${rename} onKeyDown=${(e) => e.key === "Escape" && setRenaming(false)} />`
        : html`<button type="button" class="story-title" title=${t("rename")} onClick=${() => { setName(quest.name); setRenaming(true); }}><h3>${quest.name}</h3><${IconPencil} size="xs" /></button>`}
      <${ChipGroup} label=${t("kind")} value=${quest.kind} options=${KINDS()} onChange=${(v) => saveQuest({ kind: v })} className="story-kind" />
      <span class=${"st " + status.cls}>${status.words()}</span>
      <span class="grow"></span>
      <${SelectBox} label=${t("act")} variant="chip" value=${quest.act_id} options=${actOptions} onChange=${(e) => saveQuest({ act_id: e.currentTarget.value })} />
      <button type="button" class="icon-btn" title=${t("the quest before")} aria-label=${t("the quest before")} disabled=${!data.prev} onClick=${() => onOpen(data.prev)}><${IconChevronLeft} size="md" /></button>
      <button type="button" class="icon-btn" title=${t("the quest after")} aria-label=${t("the quest after")} disabled=${!data.next} onClick=${() => onOpen(data.next)}><${IconChevronRight} size="md" /></button>
      <${ItemMenu} label=${t("more for {name}", { name: quest.name })} items=${[{ id: "rename", label: t("rename…"), icon: html`<${IconPencil} size="md" />`, onPick: () => { setName(quest.name); setRenaming(true); } }]} onRemove=${() => setRemoving("quest")} />
    </div>
    <${TextArea} bare className="cat-notes story-summary" rows="2" label=${t("summary")} placeholder=${t("what the quest is about, in a sentence or two")}
      value=${summary ?? quest.summary} onInput=${(e) => setSummary(e.currentTarget.value)}
      onBlur=${() => { if (summary !== null && summary !== quest.summary) saveQuest({ summary }); setSummary(null); }} />
    ${(data.needs.length > 0 || data.gives.length > 0) && html`<div class="story-flag-lines">
      ${data.needs.length > 0 && html`<span class="micro">${t("needs")}</span>${flagWords(data.needs, "from", "←")}`}
      ${data.gives.length > 0 && html`<span class="micro">${t("gives")}</span>${flagWords(data.gives, "to", "→")}`}
    </div>`}
    <div class="story-steps" role="table" aria-label=${t("steps")}>
      <div class="story-step head" role="row">
        <span></span><span class="micro">${t("step")}</span><span class="micro">${t("where")}</span><span class="micro">${t("who")}</span><span class="micro">${t("owed")}</span>
      </div>
      ${steps.length === 0 && html`<${EmptyState} inline icon=${IconStory} title=${t("no steps yet")}>${t("A step is one beat: where it happens, who is in it, what it needs and gives.")}<//>`}
      ${steps.map((step, i) => html`<div key=${step.id}>
        <div class=${"story-step" + (step.id === unfolded ? " lit" : "")} role="row" aria-expanded=${step.id === unfolded}
          onClick=${() => setUnfolded(step.id === unfolded ? null : step.id)}>
          <span class="mono hint">${i + 1}</span>
          <span class="story-step-goal"><${StatePip} state=${step.state} onNext=${() => saveStep(step.id, { state: STATES[(STATES.indexOf(step.state) + 1) % STATES.length] })} />
            ${step.goal ? html`<span>${step.goal}</span>` : html`<span class="hint">${t("untitled step")}</span>`}
            ${step.dialog && html`<span class="story-step-dialog" title=${step.dialog.name}><${IconQuote} size="xs" /></span>`}</span>
          <span class="hint">${step.where ? step.where.name : "—"}</span>
          <span class="cat-chips">${step.who.length ? step.who.map((w) => html`<span key=${w.id} class="chip"><${Avatar} name=${w.name} size="s" src=${portraitUrl(w)} /> ${w.name}</span>`) : html`<span class="hint">—</span>`}</span>
          <${OwedChip} count=${step.owed.length} />
        </div>
        ${step.id === unfolded && html`<${StepForm} step=${step} areas=${data.areas} characters=${data.characters.map((c) => ({ ...c, portrait: (characters.find((x) => x.id === c.id) || {}).portrait }))}
          flags=${data.flags} save=${(patch) => saveStep(step.id, patch)} onRemove=${() => setRemoving(step)}
          onOpenDialog=${onOpenDialog} onWriteDialog=${() => writeDialog(step)} />`}
      </div>`)}
    </div>
    <div class="cat-row">
      <button type="button" class="btn tonal small" onClick=${addStep}><${IconPlus} size="md" /> ${t("step")}</button>
      <button type="button" class="btn tonal small" onClick=${() => setWriting(true)}><${IconPlus} size="md" /> ${t("steps from writing…")}</button>
      <span class="hint">${t("a step opens under its row; drag is not here yet, ↑ ↓ walk the steps")}</span>
    </div>
    <${OwedStrip} items=${data.owed} onMake=${makeOwed} />
    ${removing === "quest" && html`<${RemoveDialog} what=${quest.name} kind=${t("quest")} goes=${[[t("steps"), steps.length]]}
      stays=${t("The catalog's characters, areas and pictures stay.")} onConfirm=${removeQuest} onClose=${() => setRemoving(null)} />`}
    ${removing && removing !== "quest" && html`<${RemoveDialog} what=${removing.goal || t("untitled step")} kind=${t("step")}
      onConfirm=${() => removeStep(removing)} onClose=${() => setRemoving(null)} />`}
    ${writing && html`<${StepsDialog} quest=${quest} onAdded=${() => { setWriting(false); onChanged(); }} onClose=${() => setWriting(false)} />`}
  </div>`;
}
