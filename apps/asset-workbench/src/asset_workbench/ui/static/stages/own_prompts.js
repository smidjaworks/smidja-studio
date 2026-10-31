"use strict";

// Prompts you write yourself, with no model involved (prompts canvas 2026-10-31, O1B2): *+ my own*
// on the prompts step opens one dialog with one field. What the field makes is decided from what
// is in it, never by a switch: a choice in braces, "{fire|ice} {fox|wolf} mage", is a matrix
// (canvas G3) that adds every combination, each row labelled and kept with the words it took; a
// pasted list (numbered, bulleted, one a line or blank lines between) adds one prompt per item.
// Under the field the prompts it adds, each with a box to leave it out.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t, tn } from "../lib/i18n.js";
import { usePref } from "../lib/prefs.js";
import { EmptyState } from "../ui/empty.js";
import { IconText } from "../ui/icons.js";
import { Check } from "../ui/toggles.js";
import { TextField } from "../ui/fields.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { TagEditor } from "../shared/marks.js";

// A list number or bullet at the start of a line: "1. ", "2) ", "- ", "* ".
const LEAD = /^\s*(?:\d+[.)]|[-*•])\s+/;

// A matrix past this many prompts waits for a tick saying so; past MATRIX_MAX it is refused.
export const MATRIX_ASK = 64;
export const MATRIX_MAX = 512;

// "\{", "\}" and "\|" are the characters themselves, not a choice.
const ESCAPED = "{}|";

// The text cut at its choices: a string is said as it is, a list is one of its words.
// "{a|b}" is a choice; a brace with one word, or never closed, is said as written.
function parts(text) {
  const out = [];
  let plain = "";
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\\" && ESCAPED.includes(text[i + 1] ?? "-")) { plain += text[++i]; continue; }
    if (c !== "{") { plain += c; continue; }
    let words = [""];
    let j = i + 1;
    for (; j < text.length && text[j] !== "}"; j++) {
      if (text[j] === "\\" && ESCAPED.includes(text[j + 1] ?? "-")) words[words.length - 1] += text[++j];
      else if (text[j] === "|") words.push("");
      else words[words.length - 1] += text[j];
    }
    words = words.map((word) => word.trim());
    if (j >= text.length || words.length < 2) { plain += c; continue; }
    out.push(plain, words);
    plain = "";
    i = j;
  }
  out.push(plain);
  return out.filter((part) => part !== "");
}

// What a prompt with choices in braces makes: its axes (the choices, in order), how many
// prompts, and (while there are at most `limit`) each prompt with the words it took, the first
// axis changing slowest. A prompt without choices has no axes and makes itself.
export function expand(text, limit = MATRIX_MAX) {
  const cut = parts(text);
  const axes = cut.filter((part) => Array.isArray(part));
  const count = axes.reduce((n, words) => n * words.length, 1);
  if (count > limit) return { axes, count, prompts: [] };
  let combos = [[]];
  for (const words of axes) combos = combos.flatMap((taken) => words.map((word) => [...taken, word]));
  const prompts = combos.map((taken) => {
    let k = 0;
    const said = cut.map((part) => (Array.isArray(part) ? taken[k++] : part)).join("");
    return { prompt: said.replace(/\s+/g, " ").trim(), axes: taken.filter(Boolean) };
  });
  return { axes, count, prompts };
}

// The rows a prompt adds: itself, or a matrix's every combination labelled by the words it took
// ("fire · fox"), after the typed label when there is one ("mage · fire · fox"). A word left
// empty ("{big|}") says nothing in the label.
export function matrixRows(label, text) {
  const { axes, prompts } = expand(text);
  if (!axes.length) return [{ label, prompt: text.replace(/\\([{}|])/g, "$1").trim(), axes: [] }];
  return prompts.map(({ prompt, axes: taken }) => ({
    label: [label, ...taken].filter(Boolean).join(" · "),
    prompt,
    axes: taken,
  }));
}

// How a pasted text is cut into prompts, from what it looks like: a numbered or bulleted list
// (a line without a number continues the one above), blocks between blank lines, one a line, or
// one prompt.
export function detectMode(text) {
  const lines = text.split(/\r?\n/).filter((line) => line.trim());
  if (lines.filter((line) => LEAD.test(line)).length >= 2) return "numbered";
  if (lines.length < 2) return "one";
  if (/\n\s*\n/.test(text.trim())) return "blank";
  return "lines";
}

export function splitPasted(text, mode) {
  const raw = text.replace(/\r\n/g, "\n");
  let items;
  if (mode === "one") items = [raw.split("\n").map((l) => l.trim()).filter(Boolean).join(" ")];
  else if (mode === "blank") {
    items = raw.split(/\n\s*\n/).map((block) => block.split("\n").map((l) => l.trim()).filter(Boolean).join(" "));
  } else if (mode === "numbered") {
    items = [];
    for (const line of raw.split("\n")) {
      if (!line.trim()) continue;
      if (LEAD.test(line) || items.length === 0) items.push(line.trim());
      else items[items.length - 1] += " " + line.trim();
    }
  } else {
    items = raw.split("\n");
  }
  return items.map((item) => item.trim().replace(LEAD, "").trim()).filter(Boolean);
}

const same = (text) => text.toLowerCase().replace(/\s+/g, " ").trim();

// Everything the field makes: the mode it was read in, how many prompts the braces make
// (counted before any is written out), and each prompt with its label, axes and whether it is
// already in the batch (or repeated above), which leaves it out.
export function readOwn(text, label, rows) {
  const mode = detectMode(text);
  const items = text.trim() ? splitPasted(text, mode) : [];
  const count = items.reduce((n, item) => n + expand(item, 0).count, 0);
  const braces = items.some((item) => expand(item, 0).axes.length > 0);
  if (count > MATRIX_MAX) return { mode, braces, count, made: [] };
  const seen = new Map(rows.map((row) => [same(row.prompt), row.label]));
  const made = items.flatMap((item) => matrixRows(label, item)).map((row) => {
    const twin = seen.get(same(row.prompt));
    if (twin === undefined) seen.set(same(row.prompt), null);
    return { ...row, twin: twin === undefined ? undefined : twin };
  });
  return { mode, braces, count, made };
}

// The ways the helper card offers, each with what to put in the field.
const WAYS = [
  { code: "{red|blue} slime", text: "{red|blue} slime", says: "a choice in braces: one prompt for each word" },
  { code: "{fire|ice} {fox|wolf}", text: "{fire|ice} {fox|wolf} mage", says: "two choices: every pair, 2 × 2 = 4" },
  { code: "{big|} slime", text: "{big|} slime", says: "an empty word: with it and without" },
  { code: "1. a fox  2. a wolf", text: "1. a fox, side view\n2. a wolf, side view", says: "a numbered or bulleted list: one prompt per item" },
  { code: "\\{ \\| \\}", text: null, says: "a brace or a bar you mean as written" },
];
const sayWay = (way) => ({
  "a choice in braces: one prompt for each word": t("a choice in braces: one prompt for each word"),
  "two choices: every pair, 2 × 2 = 4": t("two choices: every pair, 2 × 2 = 4"),
  "an empty word: with it and without": t("an empty word: with it and without"),
  "a numbered or bulleted list: one prompt per item": t("a numbered or bulleted list: one prompt per item"),
  "a brace or a bar you mean as written": t("a brace or a bar you mean as written"),
})[way.says];

// The dialog. `rows` the batch now (a prompt already in it is left out); `knownTags` offered
// when typing a tag; `onAdd(items, {tags, save})` adds them, and keeps them in the game's saved
// prompts too when `save`.
export function OwnPromptsDialog({ rows, knownTags = [], onAdd, onClose }) {
  const [text, setText] = useState("");
  const [label, setLabel] = useState("");
  const [tags, setTags] = useState([]);
  const [save, setSave] = useState(false);
  // Left out by their words, so a row stays unticked while the field changes around it.
  const [off, setOff] = useState(() => new Set());
  const [sure, setSure] = useState(0);
  const [helper, setHelper] = usePref("prompts.own.helper", true, { scope: "global" });

  const read = readOwn(text, label.trim(), rows);
  const tooMany = read.count > MATRIX_MAX;
  const chosen = read.made.filter((row) => row.twin === undefined && !off.has(row.prompt));
  const unsure = read.count > MATRIX_ASK && sure !== read.count;
  const blocked = chosen.length === 0 || tooMany || unsure;
  const add = () => {
    if (blocked) return;
    onAdd(chosen.map(({ label: l, prompt, axes }) => ({ label: l, prompt, axes })), { tags, save });
  };
  const flip = (prompt, on) => setOff((now) => {
    const next = new Set(now);
    if (on) next.delete(prompt); else next.add(prompt);
    return next;
  });
  const keys = (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); add(); }
  };
  const said = {
    numbered: t("a numbered list: one prompt per item"),
    blank: t("blank lines between: one prompt per block"),
    lines: t("one prompt per line"),
    one: "",
  }[read.mode];

  return html`<${Dialog} size="large" className="own-dialog" label=${t("add your own prompts")} onClose=${onClose}>
    <${DialogHeader} title=${t("add your own prompts")} step=${t("added as they are, no model involved")} onClose=${onClose}>
      <span class="grow"></span>
      ${!helper && html`<button type="button" class="btn text small" onClick=${() => setHelper(true)}>${t("ways to write several")}</button>`}
    <//>
    <div class="dialog-body own-body" onKeyDown=${keys}>
      <div class="own-main">
        <label class="field"><span>${t("prompt")}</span>
          <textarea rows="3" value=${text} autofocus aria-label=${t("your prompt")}
            placeholder=${t("A 2D pixel art sprite of a deer, side view, carrying a lantern")}
            onInput=${(e) => setText(e.currentTarget.value)}></textarea>
          ${said && html`<span class="hint">${said}</span>`}</label>
        <div class="own-adds" role="group" aria-label=${t("what will be added")}>
          <div class="own-adds-head">
            <span class="dsc-lbl">${tn(chosen.length, "adds {n} prompt", "adds {n} prompts")}</span>
            <span class="grow"></span>
            ${read.made.length > 1 && html`<span class="hint">${t("untick one to leave it out")}</span>`}
          </div>
          ${tooMany
            ? html`<${EmptyState} inline needs title=${t("{n} prompts is too many", { n: read.count })}>${t("At most {max} at once: take a choice out.", { max: MATRIX_MAX })}<//>`
            : read.made.length === 0
            ? html`<${EmptyState} inline icon=${IconText} title=${t("nothing yet")}>${t("Type a prompt above, or paste a list.")}<//>`
            : html`<div class="own-list">${read.made.map((row, i) => html`<div key=${i}
                class=${"own-item" + (row.twin !== undefined || off.has(row.prompt) ? " off" : "")}>
                <${Check} ariaLabel=${t("add prompt {n}", { n: i + 1 })} disabled=${row.twin !== undefined}
                  checked=${row.twin === undefined && !off.has(row.prompt)} onChange=${(e) => flip(row.prompt, e.currentTarget.checked)} />
                <span class="own-item-label">${row.label || t("no label")}</span>
                <span class="own-item-text">${row.prompt}
                  ${row.twin !== undefined && html`<span class="hint"> · ${row.twin === null
                    ? t("repeated above") : t("already in the batch ({label})", { label: row.twin })}</span>`}</span>
              </div>`)}</div>`}
          ${read.count > MATRIX_ASK && !tooMany && html`<${Check}
            label=${t("yes, all {n}: each is rendered as many times as generate says", { n: read.count })}
            checked=${sure === read.count} onChange=${(e) => setSure(e.currentTarget.checked ? read.count : 0)} />`}
        </div>
        <div class="own-fields">
          <label class="field own-label"><span>${t("label (optional)")}</span>
            <${TextField} bare value=${label} ariaLabel=${t("label (optional)")}
              placeholder=${read.braces ? t("from the words") : t("Variation N")}
              onInput=${(e) => setLabel(e.currentTarget.value)} /></label>
          <div class="own-tags"><${TagEditor} tags=${tags} suggestions=${knownTags}
            onAdd=${(tag) => setTags((now) => [...now, tag])} onRemove=${(tag) => setTags((now) => now.filter((x) => x !== tag))} /></div>
        </div>
        <${Check} label=${t("also add them to the game's saved prompts")} checked=${save}
          onChange=${(e) => setSave(e.currentTarget.checked)} />
      </div>
      ${helper && html`<aside class="own-help" aria-label=${t("ways to write several")}>
        <div class="own-help-head"><span class="dsc-lbl">${t("ways to write several")}</span><span class="grow"></span>
          <button type="button" class="btn text small" onClick=${() => setHelper(false)}>${t("hide")}</button></div>
        ${WAYS.map((way) => html`<div class="own-way" key=${way.code}>
          <code>${way.code}</code>
          ${way.text
            ? html`<button type="button" class="btn text small" aria-label=${t("try {code}", { code: way.code })}
                onClick=${() => { setText(way.text); setOff(new Set()); }}>${t("try")}</button>`
            : html`<span></span>`}
          <span class="hint">${sayWay(way)}</span>
        </div>`)}
        <p class="hint">${t("Labels come from the chosen words (fire · fox); a typed label goes in front. At most {max} at once.", { max: MATRIX_MAX })}</p>
      </aside>`}
    </div>
    <div class="dialog-footer">
      <span class="hint grow"><kbd>Ctrl Enter</kbd> ${t("adds")} · <kbd>Esc</kbd> ${t("closes")}</span>
      <button type="button" class="btn text" onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn filled" disabled=${blocked}
        title=${tooMany ? t("at most {max} prompts at once", { max: MATRIX_MAX }) : unsure ? t("tick that you want all of them first") : ""}
        onClick=${add}>${tn(chosen.length, "add {n} prompt", "add {n} prompts")}</button>
    </div>
  <//>`;
}
