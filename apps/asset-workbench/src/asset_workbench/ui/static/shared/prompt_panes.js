"use strict";

// The panes the prompt library is made of: the saved prompts and the saved styles. The
// drawer on the prompts step passes insert and replace handlers; the prompts place
// leaves them out, since it has no batch to put a prompt into.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { useBanner } from "../ui/banner.js";
import { Chip, TagChip } from "../ui/chip.js";
import { TextField } from "../ui/components.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { IconTrash } from "../ui/icons.js";
import {
  PromptDiff,
  PromptSearch,
  PromptText,
  SEARCH_DELAY,
  SearchEmpty,
  ShowMore,
  VersionList,
  savedOn,
  usePromptSearch,
  usePromptVersions,
} from "./prompt_parts.js";
import { plural } from "../lib/format.js";
import { Loading } from "../ui/empty.js";
import { PromptRow } from "./prompt_row.js";
import { ItemMenu } from "./item_menu.js";
import { ConfirmDialog } from "./confirm.js";

// Every word typed has to appear in the prompt, its label, its tags or the project it came
// from. The library itself is searched by the server (see PromptsPane); this is for the lists
// the page already holds whole, such as one project's prompts.
export function matching(entries, query, picked = []) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return entries.filter((entry) => {
    const tags = entry.tags || [];
    const text = `${entry.prompt}\n${entry.label || ""}\n${entry.project || ""}\n${tags.join(" ")}`.toLowerCase();
    return words.every((word) => text.includes(word)) && picked.every((tag) => tags.includes(tag));
  });
}

// The saved prompts, searched by the library as the box is typed in. `revision` goes up when the
// page changed the library (a prompt saved, tagged or removed), so the answer is asked for again;
// `prefKey` remembers the last search. With no `onInsert` (the prompts page, which has no batch)
// the insert and replace buttons go.
export function PromptsPane({ revision, prefKey, replaceable, onInsert, onReplace, onRemove, onUntag }) {
  const showBanner = useBanner();
  // Nothing searched: the prompts that are not variations, each with its variations under it.
  const search = usePromptSearch({ revision, prefKey, options: (query) => ({ roots: query.trim() === "" }) });
  const [filing, setFiling] = useState(null); // the prompt being filed under another, or null
  const fail = (e) => showBanner(e, true);
  const fileUnder = (entry, parent) =>
    api.promptLibrary.setParent(entry.id, parent.id)
      .then(() => { setFiling(null); search.changed(); showBanner("filed as a variation"); })
      .catch(fail);
  const makeRoot = (entry) =>
    api.promptLibrary.setParent(entry.id, null)
      .then(() => { search.changed(); showBanner("no longer a variation"); })
      .catch(fail);

  return html`<${PromptSearch} search=${search} />
    <div class="plib-list">
      <${SearchEmpty} search=${search} />
      ${search.entries.map((entry) => html`<${PromptItem} key=${entry.id} entry=${entry} nested=${!search.asked} revision=${revision + search.tick}
        replaceable=${replaceable} onInsert=${onInsert} onReplace=${onReplace} onRemove=${onRemove} onUntag=${onUntag}
        onFile=${setFiling} onRoot=${makeRoot} onChanged=${search.changed} />`)}
      <${ShowMore} search=${search} />
    </div>
    ${filing && html`<${ParentPicker} entry=${filing} onPick=${fileUnder} onClose=${() => setFiling(null)} />`}
    <div class="hint plib-foot">Shared by every project.${onInsert && html` <b>Insert</b> adds below the last
      prompt; <b>replace</b> swaps the prompt you have open for editing.`}</div>`;
}

// One saved prompt. With nothing searched, a prompt with variations has a chevron that opens them
// beneath it (asked for when first opened, and again when the library changes); a search lists the
// matches flat, a variation marked as one.
function PromptItem({ entry, nested, revision, replaceable, onInsert, onReplace, onRemove, onUntag, onFile, onRoot, onChanged }) {
  const showBanner = useBanner();
  const [open, setOpen] = useState(false);
  const expandable = nested && entry.variations > 0;
  const [found] = useAnswer(() => (open && expandable ? api.promptLibrary.search("", { parent: entry.id }) : null),
    [open, expandable, entry.id, revision], { onError: (e) => showBanner(e, true) });
  const kids = found && found.entries;

  const [draft, setDraft] = useState(null); // the text being edited in place, or null
  const [timeline, setTimeline] = useState(false);
  const [asking, setAsking] = useState(false);
  const menu = [
    { id: "edit", label: "edit", desc: "change the text; the old one is kept as a version", onPick: () => setDraft(entry.prompt) },
    { id: "file", label: "variation of…", desc: "file it under another saved prompt", onPick: () => onFile(entry) },
    { id: "root", label: "make a root", desc: "take it out from under its prompt", disabled: !entry.parent_id, onPick: () => onRoot(entry) },
  ];
  return html`<${PromptRow} className=${"plib-item" + (nested && entry.parent_id ? " kid" : "")} render=${entry.render}
    body=${html`<${PromptText} entry=${entry} draft=${draft} setDraft=${setDraft} onSaved=${onChanged} />`}
    tags=${(entry.tags || []).length > 0 && html`<div class="tag-row">
      ${entry.tags.map((tag) => html`<${TagChip} key=${tag} tag=${tag} onRemove=${() => onUntag(entry, tag)} />`)}
    </div>`}
    meta=${html`
      ${expandable && html`<${Chip} expanded=${open} title=${open ? "hide the variations" : "show the variations"}
        onClick=${() => setOpen(!open)}>${open ? "▾" : "▸"} ${plural(entry.variations, "variation")}<//>`}
      ${entry.versions > 0 && html`<${Chip} title="see the earlier texts of this prompt"
        onClick=${() => setTimeline(true)}>v${entry.versions + 1}<//>`}
      ${!nested && entry.parent_id && html`<span class="hint">a variation</span>`}
      <span class="hint">${entry.project || ""}${entry.project && entry.created ? " · " : ""}${savedOn(entry.created)}</span>`}
    actions=${html`
      ${onInsert && html`<button type="button" class="btn tonal small" onClick=${() => onInsert(entry)}>insert</button>
      <button type="button" class="btn tonal small" disabled=${!replaceable}
        title=${replaceable ? "swap the prompt you are editing for this one" : "open a prompt for editing first"}
        onClick=${() => onReplace(entry)}>replace</button>`}
      <${ItemMenu} label=${"more for " + entry.prompt.slice(0, 40)} items=${menu} onRemove=${() => setAsking(true)} />`}>
    ${asking && html`<${ConfirmDialog} title="remove this saved prompt?" body="It is taken out of the prompt library."
      action="remove" onConfirm=${() => onRemove(entry)} onClose=${() => setAsking(false)} />`}
    ${timeline && html`<${VersionsDialog} entry=${entry} onChanged=${onChanged} onClose=${() => setTimeline(false)} />`}
    ${open && expandable && kids && html`<div class="plib-kids">
      ${kids.map((kid) => html`<${PromptItem} key=${kid.id} entry=${kid} nested=${true} revision=${revision}
        replaceable=${replaceable} onInsert=${onInsert} onReplace=${onReplace} onRemove=${onRemove} onUntag=${onUntag}
        onFile=${onFile} onRoot=${onRoot} onChanged=${onChanged} />`)}
    </div>`}
  <//>`;
}

// The texts a saved prompt has had, newest first, and what changed between the one picked and the
// text it has now. Restoring keeps the text it replaces, so it can be undone by restoring that.
function VersionsDialog({ entry, onChanged, onClose }) {
  const v = usePromptVersions(entry, { deps: [entry.versions], onRestored: () => { onChanged(); onClose(); } });
  return html`<${Dialog} label="versions of a saved prompt" onClose=${onClose} size="medium">
    <${DialogHeader} title="versions" onClose=${onClose} />
    <div class="dialog-body">
      ${!v.versions && html`<${Loading} inline />`}
      ${v.versions && html`<div class="plib-versions">
        <div class="plib-timeline-box"><${VersionList} v=${v} /></div>
        <div class="plib-diff">
          ${v.chosen.current
            ? html`<div class="plib-text">${v.chosen.prompt}</div>`
            : html`<${PromptDiff} before=${v.chosen.prompt} after=${v.now.prompt} />`}
        </div>
      </div>`}
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn tonal" onClick=${onClose}>close</button>
      <button type="button" class="btn filled" disabled=${!v.versions || v.chosen.current} onClick=${v.restore}>restore this version</button>
    </div>
  <//>`;
}

// Choosing the prompt to file another one under: a search over the library, minus the prompt itself.
// One of its own variations is refused by the server, which says so in the banner.
function ParentPicker({ entry, onPick, onClose }) {
  const showBanner = useBanner();
  const [text, setText] = useState("");
  const [found] = useAnswer(() => api.promptLibrary.search(text, { limit: 30 }), [text],
    { delay: SEARCH_DELAY, onError: (e) => showBanner(e, true) });
  const options = found ? found.entries.filter((o) => o.id !== entry.id) : [];
  return html`<${Dialog} label="file under another prompt" onClose=${onClose} size="medium">
    <${DialogHeader} title="make this a variation of…" onClose=${onClose} />
    <div class="dialog-body plib-parent">
      <div class="plib-text">${entry.prompt}</div>
      <${TextField} label="search saved prompts" value=${text} placeholder="search"
        onInput=${(e) => setText(e.currentTarget.value)} />
      <div class="plib-list">
        ${options.length === 0 && html`<div class="hint">No saved prompt matches.</div>`}
        ${options.map((option) => html`<button type="button" class="plib-pick" key=${option.id}
          onClick=${() => onPick(entry, option)}>${option.prompt}</button>`)}
      </div>
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn tonal" onClick=${onClose}>cancel</button>
    </div>
  <//>`;
}

// A style is the part of a prompt that stays the same, kept under a name.
// With no `onSave` and no `onAddToRules` (the prompts page) a style can only be read and removed.
export function StylesPane({ styles, rules, hasPrompts, onSave, onAddToRules, onAppendToAll, onRemove }) {
  const [name, setName] = useState("");
  const [removing, setRemoving] = useState(null);
  const canSave = name.trim() !== "" && (rules || "").trim() !== "";
  return html`${removing && html`<${ConfirmDialog} title=${`remove the style “${removing.name}”?`}
      body="It is taken out of the styles for every project; prompts it was added to keep their text." action="remove"
      onConfirm=${() => onRemove(removing)} onClose=${() => setRemoving(null)} />`}
    <div class="plib-list">
      ${styles.length === 0 && html`<div class="hint">No styles yet. Write the rules for the writer
        (the part of every prompt that stays the same), name it below, and it is kept here for every project.</div>`}
      ${styles.map((style) => html`<div class="plib-item" key=${style.id}>
        <div class="plib-meta"><b class="plib-name">${style.name}</b><span class="grow"></span>
          <button type="button" class="icon-btn" aria-label=${"remove the style " + style.name}
            title="remove the style…" onClick=${() => setRemoving(style)}><${IconTrash} size=${14} /></button></div>
        <div class="plib-text">${style.line}</div>
        <div class="plib-meta">
          <span class="hint">${style.project || ""}${style.project && style.created ? " · " : ""}${savedOn(style.created)}</span>
          <span class="grow"></span>
          ${onAddToRules && html`<button type="button" class="btn tonal small" onClick=${() => onAddToRules(style)}
            title="add this to the rules for the writer, so new prompts follow it">add to rules</button>
          <button type="button" class="btn tonal small" disabled=${!hasPrompts} onClick=${() => onAppendToAll(style)}
            title=${hasPrompts ? "add this to the end of every prompt you have kept (undo for 30 seconds)" : "write some prompts first"}>
            append to all</button>`}
        </div>
      </div>`)}
    </div>
    ${onSave && html`<div class="plib-save">
      <b>Save the rules as a style</b>
      <span class="hint">${(rules || "").trim() ? "The text in “rules for the writer” is saved under this name. A name already used is replaced."
        : "Write something in “rules for the writer” first."}</span>
      <div class="plib-meta">
        <${TextField} bare label="style name" placeholder="style name" value=${name} maxLength="60"
          onInput=${(e) => setName(e.currentTarget.value)} />
        <button type="button" class="btn filled small" disabled=${!canSave}
          onClick=${() => Promise.resolve(onSave(name)).then((ok) => ok && setName(""))}>save rules as style</button>
      </div>
    </div>`}`;
}
