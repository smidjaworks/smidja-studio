"use strict";

// A step's dialog page (story canvas 2026-10-29, 3E with 3F beside it): the screenplay is where
// the lines are written, the flow (story_flow.js) is read from it. Opened from a step's unfolded
// row (`?dialog=<id>`); the crumb goes back to the quest.
//
// The script is a column of rows, one line each, drawn by its kind: a character's words under
// the speaker's name with the expression and cue as chips; a state change on a rule (▣ ♪ 🔊); a
// choice's option in the choice colour with where it goes; a label as a rule across the column; a
// jump; the end with what it gives. What a row owes rides on it as a warn chip (a speaker the
// catalog has no character for, no portrait, a background with no picture, an area or a dialog
// the catalog lacks). A click on a row turns it into its text (`Name (expression) [cue]: words`
// and the rest of the grammar; services/dialog_script.py reads it): Enter keeps it and opens a
// new row under it, Escape leaves it, leaving the field keeps a change. The row at the foot adds
// lines at the end; × on a row takes it out. The flow view is the Segmented *script · flow* (kept
// in the address, `?view=flow`); *flow beside* keeps the flow at the script's side, the block
// under the row being edited lit in both, a click on a block landing in the script.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t, tn } from "../lib/i18n.js";
import { setHashParams, useHashParam } from "../lib/route.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Segmented } from "../ui/toggles.js";
import { Chip } from "../ui/chip.js";
import { TextField } from "../ui/fields.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { IconLink, IconPencil, IconQuote, IconX } from "../ui/icons.js";
import { ItemMenu } from "../shared/item_menu.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { Avatar } from "../shared/catalog_status.js";
import { OwedChip, OwedStrip } from "../shared/owed.js";
import { makeOwed } from "./story_quest.js";
import { DialogFlow, GLYPH } from "./story_flow.js";

const STAGING = { overlay: () => t("overlay"), in_world: () => t("in the world"), bark: () => t("bark") };
const WHAT = { background: () => t("background"), music: () => t("music"), sound: () => t("sound") };
const OWED_WORDS = {
  character: () => t("no such character"),
  portrait: () => t("no portrait"),
  background: () => t("no picture"),
  area: () => t("no such area"),
  dialog: () => t("no such dialog"),
};

const portraitUrl = (who) => (who && who.portrait && who.portrait.ok && who.portrait.kind === "library" ? `/library/image/${who.portrait.ref}?w=64` : "");

// Which block each row is in: the block whose starting row came last before it.
function blocksOf(data) {
  const anchors = new Map(data.flow.nodes.filter((n) => n.kind === "block").map((n) => [n.line_id, n.id]));
  const out = new Map();
  let current = null;
  data.lines.forEach((line) => { if (anchors.has(line.id)) current = anchors.get(line.id); out.set(line.id, current); });
  return out;
}

// A row's text as it is written (the grammar), kept with Enter or on leaving, left with Escape.
function LineInput({ value, label, placeholder, onKeep, onLeave, autoFocus = true }) {
  const [text, setText] = useState(value);
  const box = useRef(null);
  // Enter kept the text already: the blur that follows must not keep it again.
  const kept = useRef(false);
  useEffect(() => { if (autoFocus) box.current?.focus(); }, []);
  const enter = () => { const clean = text.trim(); if (!clean) return; kept.current = true; onKeep(clean); setText(""); };
  const blur = () => {
    if (kept.current) { kept.current = false; return; }
    const clean = text.trim();
    if (clean && clean !== value) onKeep(clean);
    else onLeave();
  };
  return html`<${TextField} bare=${true} className="script-input mono" label=${label} value=${text} placeholder=${placeholder} inputRef=${box} maxLength=${2200}
    onInput=${(e) => setText(e.currentTarget.value)} onEnter=${enter}
    onKeyDown=${(e) => { if (e.key === "Escape") { e.preventDefault(); kept.current = true; onLeave(); } }} onBlur=${blur} />`;
}

// One row of the script, drawn by its kind; a click edits it.
function Row({ line, lit, editing, onEdit, onKeep, onLeave, onRemove, onOpenDialog, dialogs }) {
  const owed = line.owed.map((o) => html`<span key=${o.kind + o.id} class="chip warn" title=${o.name}>${OWED_WORDS[o.kind] ? OWED_WORDS[o.kind]() : o.kind}</span>`);
  let body;
  if (editing) {
    body = html`<${LineInput} value=${line.text_line} label=${t("line {n}", { n: line.position + 1 })} onKeep=${onKeep} onLeave=${onLeave} />`;
  } else if (line.kind === "say") {
    body = html`<span class="script-speaker">
        ${line.who ? html`<${Avatar} name=${line.who.name} size="s" src=${portraitUrl(line.who)} />` : null}
        <b>${line.speaker}</b>
        ${line.expression && html`<span class="chip">${line.expression}</span>`}
        ${line.cue && html`<span class="chip">🔊 ${line.cue}</span>`}
        ${owed}
      </span>
      <span class="script-words">${line.text || html`<span class="hint">${t("(no words yet)")}</span>`}</span>`;
  } else if (line.kind === "state") {
    body = html`<span class="script-state"><span class="mono">${GLYPH[line.what]}</span><span class="micro">${WHAT[line.what] ? WHAT[line.what]() : line.what}</span><b>${line.text}</b>${owed}</span>`;
  } else if (line.kind === "choice") {
    body = html`<span class="script-choice">‣ “${line.text}”
      ${line.target && html`<span class="hint">→ ${line.target}</span>`}
      ${line.condition && html`<i class="hint">${t("if {condition}", { condition: line.condition })}</i>`}</span>`;
  } else if (line.kind === "label") {
    body = html`<span class="script-label"><b class="mono">== ${line.text}</b></span>`;
  } else if (line.kind === "jump") {
    const target = dialogs.find((d) => d.id === line.target);
    body = html`<span class="script-jump">→ <b>${line.text}</b>
      ${line.condition && html`<i class="hint">${t("if {condition}", { condition: line.condition })}</i>`}
      ${target ? html`<button type="button" class="btn text small" onClick=${(e) => { e.stopPropagation(); onOpenDialog(target.id); }}>${t("open")}</button>` : owed}</span>`;
  } else {
    body = html`<span class="script-end"><b>${t("ends")}</b>${line.gives.length > 0 && html`<span class="hint">· ${t("gives {flags}", { flags: line.gives.join(", ") })}</span>`}</span>`;
  }
  return html`<div id=${"line-" + line.id} class=${"script-row " + line.kind + (lit ? " lit" : "") + (editing ? " editing" : "")} role="listitem"
    aria-label=${t("line {n}", { n: line.position + 1 })} onClick=${editing ? undefined : onEdit}>
    <span class="script-n mono hint">${line.position + 1}</span>
    <span class="script-body">${body}</span>
    ${!editing && html`<button type="button" class="icon-btn script-x" title=${t("take the line out")} aria-label=${t("take line {n} out", { n: line.position + 1 })}
      onClick=${(e) => { e.stopPropagation(); onRemove(); }}><${IconX} size="xs" /></button>`}
  </div>`;
}

export function DialogPage({ dialogId, version, onChanged, onBack, onOpenQuest, onOpenDialog }) {
  const showBanner = useBanner();
  const view = useHashParam("view") === "flow" ? "flow" : "script";
  const [data, , load] = useAnswer(() => api.story.dialog(dialogId), [dialogId, version], {
    onError: (e) => { showBanner.error(e); if (e && e.status === 404) onBack(); },
  });
  const [editing, setEditing] = useState(null); // a line id
  const [adding, setAdding] = useState(null); // {after: line id}: a new row opened under a line
  const [picked, setPicked] = useState(null); // the lit block (a node id)
  const [beside, setBeside] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [name, setName] = useState("");
  const [removing, setRemoving] = useState(false);
  const nameBox = useRef(null);
  useEffect(() => { if (renaming) nameBox.current?.focus(); }, [renaming]);

  const failed = (e) => { showBanner.error(e); load(); };
  const keepLine = (id, text) => api.story.lines.save({ id, text }).then(() => { setEditing(null); setAdding({ after: id }); onChanged(); }).catch((e) => showBanner.error(e));
  const addLine = (text, after) => api.story.lines.save({ dialog_id: dialogId, text, ...(after ? { after } : {}) })
    .then((made) => { setAdding(after ? { after: made.id } : null); onChanged(); }).catch((e) => showBanner.error(e));
  const removeLine = (line) => api.story.lines.remove(line.id).then(() => { if (editing === line.id) setEditing(null); onChanged(); }).catch(failed);
  const rename = () => { setRenaming(false); const clean = name.trim(); if (clean && data && clean !== data.dialog.name) api.story.dialogs.save({ id: dialogId, name: clean }).then(() => onChanged()).catch(failed); };
  const removeDialog = () => api.story.dialogs.remove(dialogId).then(() => { showBanner.done(t("removed the dialog")); onBack(); }).catch((e) => { showBanner.error(e); return false; });
  const landAt = (lineId, blockId) => {
    setPicked(blockId);
    setEditing(null);
    requestAnimationFrame(() => document.getElementById("line-" + lineId)?.scrollIntoView({ block: "center", behavior: "smooth" }));
  };

  if (data === null) return html`<div class="story-card"><${Loading}>${t("reading the dialog…")}<//></div>`;
  const blocks = blocksOf(data);
  const lineOf = (nodeId) => (data.flow.nodes.find((n) => n.id === nodeId) || {}).line_id;
  const counts = data.counts;
  const countWords = [
    tn(counts.lines, "{n} line", "{n} lines"),
    counts.choices > 0 && tn(counts.choices, "{n} choice", "{n} choices"),
    counts.ends > 0 && tn(counts.ends, "{n} end", "{n} ends"),
    counts.jumps > 0 && tn(counts.jumps, "{n} jump", "{n} jumps"),
  ].filter(Boolean).join(" · ");
  const flowProps = {
    data,
    picked,
    onChanged,
    onOpenDialog,
    onPick: (nodeId) => { const lineId = lineOf(nodeId); if (lineId) landAt(lineId, nodeId); else setPicked(nodeId); },
    onOpenLine: (lineId) => { setHashParams({ view: null }); landAt(lineId, blocks.get(lineId)); },
  };
  const script = html`<div class="script" role="list" aria-label=${t("the script")}>
    ${data.lines.length === 0 && !adding && html`<${EmptyState} inline icon=${IconQuote} title=${t("no lines yet")}>${t("Write the first line below: a name, a colon, the words. ♪ ▣ 🔊 change the music, the background or play a sound; ‣ is a choice, == a label, → a jump, ends the end.")}<//>`}
    ${data.lines.map((line) => html`<div key=${line.id}>
      <${Row} line=${line} lit=${picked && blocks.get(line.id) === picked} editing=${editing === line.id} dialogs=${data.dialogs}
        onEdit=${() => { setEditing(line.id); setAdding(null); setPicked(blocks.get(line.id)); }}
        onKeep=${(text) => keepLine(line.id, text)} onLeave=${() => setEditing(null)} onRemove=${() => removeLine(line)} onOpenDialog=${onOpenDialog} />
      ${adding && adding.after === line.id && html`<div class="script-row new" role="listitem" aria-label=${t("a new line")}><span class="script-n mono hint">+</span><span class="script-body">
        <${LineInput} value="" label=${t("a new line after line {n}", { n: line.position + 1 })} placeholder=${t("Name: words · ♪ ▣ 🔊 · ‣ · == · → · ends")}
          onKeep=${(text) => addLine(text, line.id)} onLeave=${() => setAdding(null)} /></span></div>`}
    </div>`)}
    ${!adding && html`<div class="script-row new" role="listitem" aria-label=${t("a new line")}><span class="script-n mono hint">+</span><span class="script-body">
      <${LineInput} value="" autoFocus=${data.lines.length === 0} label=${t("a new line")} placeholder=${t("Name: words · ♪ ▣ 🔊 · ‣ · == · → · ends")}
        onKeep=${(text) => addLine(text, null)} onLeave=${() => {}} /></span></div>`}
    <span class="hint script-hint">${t("a name and a colon adds a line · (expression) [cue] after the name · ♪ ▣ 🔊 a state change · ‣ a choice, → where it goes, if … its condition · == a label · → a jump · ends · gives …")}</span>
  </div>`;

  return html`<div class="story-card story-dialog" aria-label=${data.dialog.name}>
    <div class="story-crumb hint">
      <a href="#/story" onClick=${(e) => { e.preventDefault(); onBack(); }}>${t("story")}</a>
      ${data.act && html` › ${data.act.name}`}
      ${data.quest && html` › <a href=${`#/story?quest=${data.quest.id}`} onClick=${(e) => { e.preventDefault(); onOpenQuest(data.quest.id); }}>${data.quest.name}</a>`}
      ${data.step && html` › ${t("step {n}", { n: data.step.position + 1 })}`}
    </div>
    <div class="story-card-head">
      ${renaming
        ? html`<${TextField} bare=${true} className="story-rename" label=${t("dialog name")} value=${name} maxLength=${120} inputRef=${nameBox}
            onInput=${(e) => setName(e.currentTarget.value)} onEnter=${rename} onBlur=${rename} onKeyDown=${(e) => e.key === "Escape" && setRenaming(false)} />`
        : html`<button type="button" class="story-title" title=${t("rename")} onClick=${() => { setName(data.dialog.name); setRenaming(true); }}><h3>${data.dialog.name}</h3><${IconPencil} size="xs" /></button>`}
      ${data.step && html`<span class="chip" title=${t("how the step is staged")}>${STAGING[data.step.staging] ? STAGING[data.step.staging]() : data.step.staging}</span>`}
      <span class="mono hint">${countWords}</span>
      <${OwedChip} count=${data.owed.length} />
      <span class="grow"></span>
      ${view === "script" && html`<${Chip} on=${beside} onClick=${() => setBeside(!beside)} label=${t("flow beside")} title=${t("keep the flow at the script's side")}><${IconLink} size="xs" /> ${t("flow beside")}<//>`}
      <${Segmented} label=${t("view")} value=${view} onChange=${(v) => setHashParams({ view: v === "flow" ? "flow" : null })}
        options=${[
          { value: "script", label: html`<${IconQuote} size="sm" /> ${t("script")}`, title: t("script") },
          { value: "flow", label: html`<${IconLink} size="sm" /> ${t("flow")}`, title: t("flow") },
        ]} />
      <${ItemMenu} label=${t("more for {name}", { name: data.dialog.name })} items=${[{ id: "rename", label: t("rename…"), icon: html`<${IconPencil} size="md" />`, onPick: () => { setName(data.dialog.name); setRenaming(true); } }]} onRemove=${() => setRemoving(true)} />
    </div>
    ${view === "flow"
      ? html`<${DialogFlow} ...${flowProps} />`
      : html`<div class=${"story-dialog-body" + (beside ? " beside" : "")}>
          ${script}
          ${beside && html`<div class="story-flow-side"><${DialogFlow} ...${flowProps} beside=${true} /></div>`}
        </div>`}
    <${OwedStrip} items=${data.owed} onMake=${makeOwed} />
    ${removing && html`<${RemoveDialog} what=${data.dialog.name} kind=${t("dialog")} goes=${[[t("lines"), data.lines.length]]}
      stays=${t("The step and the catalog's characters stay.")} onConfirm=${removeDialog} onClose=${() => setRemoving(false)} />`}
  </div>`;
}
