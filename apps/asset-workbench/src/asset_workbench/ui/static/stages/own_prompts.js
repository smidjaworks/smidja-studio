"use strict";

// Prompts you write yourself, with no model involved: one at a time in a composer
// at the end of the list, or many at once by pasting a list. They go into the same
// batch as the writer's prompts, marked `yours` so a mixed batch stays readable.
// A choice in braces, "{fire|ice} {fox|wolf} mage", is a matrix (canvas G3): it adds every
// combination, each row keeping the words it took as its axes.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { EmptyState } from "../ui/empty.js";
import { IconText } from "../ui/icons.js";
import { Check, Segmented, Switch } from "../ui/toggles.js";
import { TextField } from "../ui/fields.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { plural } from "../lib/format.js";

// A list number or bullet at the start of a line: "1. ", "2) ", "- ", "* ".
const LEAD = /^\s*(?:\d+[.)]|[-*•])\s+/;
const SHORT_WORDS = 3;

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

// The rows a prompt adds: itself, or a matrix's every combination labelled `<label> · <words>`
// (the words alone with no label). A word left empty ("{red|}") says nothing in the label.
export function matrixRows(label, text) {
  const { axes, prompts } = expand(text);
  if (!axes.length) return [{ label, prompt: text.trim(), axes: [] }];
  return prompts.map(({ prompt, axes: taken }) => {
    const words = taken.join(" ");
    return { label: label && words ? `${label} · ${words}` : label || words, prompt, axes: taken };
  });
}

export const MODES = [["blank", "blank line"], ["lines", "one per line"], ["numbered", "numbered list"]];

// What a pasted block most likely is, so the common cases need no choosing.
function detectMode(text) {
  const lines = text.split(/\r?\n/).filter((line) => line.trim());
  if (lines.filter((line) => LEAD.test(line)).length >= 2) return "numbered";
  if (/\n\s*\n/.test(text.trim())) return "blank";
  return "lines";
}

// The prompts in a pasted text. In "blank" mode a prompt may run over several lines,
// and in "numbered" mode a line without a number continues the one above it.
function splitPasted(text, mode, strip = true) {
  const raw = text.replace(/\r\n/g, "\n");
  let items;
  if (mode === "blank") {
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
  items = items.map((item) => item.trim()).filter(Boolean);
  return (strip ? items.map((item) => item.replace(LEAD, "").trim()) : items).filter(Boolean);
}

const same = (text) => text.toLowerCase().replace(/\s+/g, " ").trim();
const wordCount = (text) => (text.trim() ? text.trim().split(/\s+/).length : 0);

// Each pasted prompt with what is wrong with it, if anything: `skip` ones are left
// out (already in the batch, or repeated above); `short` ones are kept with a warning.
export function review(items, rows) {
  const seen = new Map(rows.map((row) => [same(row.prompt), row.label]));
  return items.map((text) => {
    const key = same(text);
    const twin = seen.get(key);
    if (twin !== undefined) return { text, skip: true, note: `already in the batch (${twin}), skipped` };
    seen.set(key, "above");
    return { text, skip: false, note: wordCount(text) < SHORT_WORDS ? "very short; kept, but check it" : "" };
  });
}

// One prompt at a time. Enter adds it and opens the next, so a run of them can be
// typed without leaving the keyboard; Shift+Enter is a new line inside one.
export function Composer({ nextLabel, onAdd, onPaste, onClose }) {
  const [label, setLabel] = useState("");
  const [text, setText] = useState("");
  const [added, setAdded] = useState(0);
  const box = useRef(null);
  const top = useRef(null);
  useEffect(() => {
    top.current && top.current.scrollIntoView({ block: "nearest" });
    box.current && box.current.focus();
  }, []);

  const matrix = expand(text);
  const many = matrix.axes.length > 0;
  const tooMany = matrix.count > MATRIX_MAX;
  // A matrix past MATRIX_ASK is added once "yes, all of them" is ticked; changing it asks again.
  const [sure, setSure] = useState(0);
  const unsure = matrix.count > MATRIX_ASK && sure !== matrix.count;
  const blocked = !text.trim() || tooMany || unsure;

  const add = (then) => {
    if (blocked) return;
    const rows = matrixRows(label.trim(), text);
    onAdd(rows);
    setLabel("");
    setText("");
    setAdded((n) => n + rows.length);
    if (then) then();
    else box.current && box.current.focus();
  };
  // The button adds this one and is done; only Enter chains into the next.
  const addAndClose = () => add(onClose);
  const keys = (event) => {
    if (event.key === "Escape") { event.stopPropagation(); onClose(); }
    else if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); add(); }
  };

  return html`<div class="own-comp" ref=${top} role="group" aria-label="write your own prompt">
    <div class="own-fields">
      <label class="field own-label"><span>label (optional)</span>
        <${TextField} bare value=${label} placeholder=${nextLabel}
          onInput=${(e) => setLabel(e.currentTarget.value)} onKeyDown=${keys} /></label>
      <label class="field own-text"><span>your prompt</span>
        <textarea ref=${box} rows="3" value=${text} onInput=${(e) => setText(e.currentTarget.value)} onKeyDown=${keys}
          placeholder="A 2D pixel art sprite of a deer, side view, carrying a lantern"></textarea></label>
    </div>
    ${many && html`<${MatrixPreview} matrix=${matrix} label=${label.trim()} text=${text}
      sure=${sure === matrix.count} onSure=${(on) => setSure(on ? matrix.count : 0)} />`}
    <div class="own-foot">
      <span class="hint">${wordCount(text)} words · <kbd>Enter</kbd> adds and opens the next · <kbd>Shift+Enter</kbd> new line · <kbd>Esc</kbd> closes · <kbd>{a|b}</kbd> a prompt for each</span>
      ${added > 0 && html`<span class="hint own-count" role="status">${added} added</span>`}
      <span class="grow"></span>
      <button type="button" class="btn text small" onClick=${onPaste}>paste several at once →</button>
      <button type="button" class="btn text small" onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled small" disabled=${blocked}
        title=${tooMany ? `at most ${MATRIX_MAX} prompts at once` : unsure ? "tick that you want all of them first" : ""}
        onClick=${() => addAndClose()}>
        ${many ? `add ${plural(matrix.count, "prompt")}` : "add prompt"}</button>
    </div>
  </div>`;
}

// What a matrix adds, before it is added: its axes, the count, and the first prompts with the
// words each took.
const PREVIEWED = 6;
function MatrixPreview({ matrix, label, text, sure, onSure }) {
  const tooMany = matrix.count > MATRIX_MAX;
  const rows = tooMany ? [] : matrixRows(label, text).slice(0, PREVIEWED);
  return html`<div class="own-matrix" role="status" aria-label="what the braces make">
    <div class="own-matrix-head">
      <span class="pcount you">${matrix.axes.length} ${matrix.axes.length === 1 ? "axis" : "axes"}</span>
      <span class=${"pcount" + (tooMany ? " warn" : "")}>${matrix.axes.map((words) => words.length).join(" × ")} = ${plural(matrix.count, "prompt")}</span>
      ${tooMany && html`<span class="hint">at most ${MATRIX_MAX} at once: take a choice out</span>`}
    </div>
    ${rows.map((row, i) => html`<div class="own-matrix-row" key=${i}>
      <span class="mono">${i + 1}</span>
      <span class="own-matrix-text">${row.prompt}</span>
      <span class="paxes">${row.axes.map((word) => html`<span class="chip" key=${word}>${word}</span>`)}</span>
    </div>`)}
    ${matrix.count > rows.length && !tooMany && html`<div class="hint">… and ${matrix.count - rows.length} more</div>`}
    ${matrix.count > MATRIX_ASK && !tooMany && html`<${Check} label=${`yes, all ${matrix.count}: each is rendered as many times as generate says`}
      checked=${sure} onChange=${(e) => onSure(e.currentTarget.checked)} />`}
  </div>`;
}

export function PasteDialog({ rows, onAdd, onClose }) {
  const [text, setText] = useState("");
  const [mode, setMode] = useState("lines");
  const [chosen, setChosen] = useState(false);
  const [strip, setStrip] = useState(true);

  // Until you pick one yourself, the way the text is split follows what was pasted.
  const used = chosen ? mode : detectMode(text);
  // A pasted prompt with choices in braces is every combination of them.
  const made = splitPasted(text, used, strip).flatMap((item) => matrixRows("", item));
  const found = review(made.map((row) => row.prompt), rows).map((item, i) => ({ ...item, label: made[i].label, axes: made[i].axes }));
  const adding = found.filter((item) => !item.skip);
  const skipped = found.length - adding.length;

  return html`<${Dialog} size="large" className="own-paste" label="paste prompts" onClose=${onClose}>
      <${DialogHeader} title="paste prompts" step="added as they are, no model involved" onClose=${onClose} />
      <div class="dialog-body own-paste-body">
        <div class="own-paste-in">
          <label class="field"><span>paste or type them</span>
            <textarea rows="12" aria-label="prompts to paste" value=${text} autofocus
              onInput=${(e) => setText(e.currentTarget.value)}></textarea></label>
          <div class="dsc-lbl">how are they separated?</div>
          <${Segmented} label="how the prompts are separated" value=${used} options=${MODES}
            onChange=${(id) => { setMode(id); setChosen(true); }} />
          <${Switch} label="remove leading numbers and bullets" checked=${strip}
            onChange=${(e) => setStrip(e.currentTarget.checked)} />
          ${!chosen && text.trim() && html`<span class="hint">detected: ${MODES.find(([id]) => id === used)[1]}</span>`}
        </div>
        <div class="own-paste-out" aria-label="what will be added">
          <div class="own-paste-head"><span class="dsc-lbl">what will be added</span>
            <span class="pcount">${adding.length} of ${found.length}</span></div>
          ${found.length === 0 && html`<${EmptyState} inline icon=${IconText} title="nothing yet">Paste a list on the left, one prompt a line.<//>`}
          ${found.map((item, i) => html`<div class=${"own-item" + (item.skip ? " skipped" : "")} key=${i}>
            <span class="mono">${i + 1}</span>
            <div><div class="own-item-text">${item.text}</div>
              ${item.note && html`<div class="hint own-note">${item.note}</div>`}</div></div>`)}
        </div>
      </div>
      <div class="dialog-footer">
        <span class="hint grow">Added after your current ${rows.length}, marked <span class="yourtag">yours</span>. Nothing is sent to the writer.</span>
        <button class="btn text" onClick=${onClose}>cancel</button>
        <button class="btn filled" disabled=${adding.length === 0}
          onClick=${() => onAdd(adding.map((item) => ({ label: item.label, prompt: item.text, axes: item.axes })), skipped)}>
          add ${plural(adding.length, "prompt")}</button>
      </div>
  </${Dialog}>`;
}
