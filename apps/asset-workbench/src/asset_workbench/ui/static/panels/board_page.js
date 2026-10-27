"use strict";

// A page on the board (board page canvas 2026-10-27, P1 + E1): a long note that reads as a
// document. On the board it is a card (`PageCard`): a head with its title (its first heading), the
// rendered text fading out, a foot of counts; below 45% zoom only its title. It is written in a
// wide drawer over the board's right (`PageEditor`, page editor canvas 2026-10-27: A): the title is
// the drawer's head and the first heading, the facts under it; write, side by side or preview
// (remembered) as icons beside close; a row that puts the markdown in (heading, bold, italic, list,
// to-do, quote, a link to a thing, a colour, and what the page takes); the text under the title in
// a dark well, its marks toned down, a colour underlined in itself; Enter goes on with a list and
// Tab indents it. The board stays beside the drawer and takes clicks, so a
// [[link]] in the preview shows the thing it names. Escape closes it; the text is written into the
// board as typed.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { defineKeys, handle, keyOf, useKeymapVersion } from "../lib/keymap.js";
import { HEX, Markdown, countsOf, titleOf, withTitle } from "../lib/markdown.js";
import { usePref } from "../lib/prefs.js";
import { ColorBox, MenuButton, Segmented, TextField } from "../ui/components.js";
import { Drawer } from "../ui/drawer.js";
import { EmptySlot } from "../ui/empty.js";
import {
  IconBold, IconColumns, IconEye, IconHeading, IconHelp, IconItalic, IconLink, IconList, IconPage, IconPencil, IconQuote, IconTodo,
} from "../ui/icons.js";
import { t, tn, w } from "../lib/i18n.js";

const VIEWS = ["write", "preview", "split"];

// The page's keys while its text is written (settings › keys, board page).
defineKeys("board.page", {
  bold: { keys: ["ctrl+b"], label: w("bold") },
  italic: { keys: ["ctrl+i"], label: w("italic") },
  next: { keys: ["enter"], label: w("go on with the list, or end it on an empty line"), fixed: true },
  indent: { keys: ["tab"], label: w("indent a list's lines (shift: outdent)"), fixed: true },
});

// What is drawn in a page's frame on the board. `mdOpts` ticks to-dos and follows [[links]].
export function PageCard({ item, zoom, mdOpts }) {
  const title = titleOf(item.text) || t("untitled page");
  if (zoom < 0.45) return html`<div class="bd-page-small"><span>${title}</span></div>`;
  const n = countsOf(item.text);
  return html`<div class="bd-page">
    <div class="bd-page-head">
      <${IconPage} size="sm" /><span class="bd-page-title">${title}</span><span class="hint">${t("page")}</span>
      <span class="grow"></span><span class="hint mono">${tn(n.words, "{n} word", "{n} words")}</span>
    </div>
    ${item.text.trim()
      ? html`<div class="bd-page-excerpt"><${Markdown} text=${item.text} opts=${mdOpts} /></div>`
      : html`<${EmptySlot} className="bd-page-empty" icon=${IconPage}>${t("nothing written yet")}
          <small>${t("double-click to write; the first # heading names it")}</small><//>`}
    <div class="bd-page-foot">
      ${n.todos > 0 && html`<span class="mono">${t("{done} / {all} to-dos", { done: n.done, all: n.todos })}</span>`}
      ${n.links > 0 && html`<span class="mono">${tn(n.links, "{n} link", "{n} links")}</span>`}
      <span class="grow"></span><span>${t("double-click to open")}</span>
    </div>
  </div>`;
}

// ---- the title and the text under it ----

const HEAD = /^(#{1,3})\s+(.*)$/;

// The page's lines, the first with words and, when that is a heading, its words (else null).
function leadOf(text) {
  const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
  const at = lines.findIndex((l) => l.trim());
  const m = at >= 0 ? HEAD.exec(lines[at]) : null;
  return { lines, at, head: m ? m[2] : null };
}

// The text under the title: what follows the leading heading, its blank lines left out.
function bodyOf(text) {
  const { lines, at, head } = leadOf(text);
  return head === null ? lines.join("\n") : lines.slice(at + 1).join("\n").replace(/^\n+/, "");
}

// The page with `body` under its leading heading (none: the body is the page).
function withBody(text, body) {
  const { lines, at, head } = leadOf(text);
  if (head === null) return body;
  const top = lines.slice(0, at + 1).join("\n");
  return body ? `${top}\n\n${body}` : `${top}\n`;
}

// ---- the text's marks, toned down ----
// A layer under the textarea draws the same text line for line, the marks of markdown in a
// quieter colour. Only colours change, never the weight or the slant, so it wraps as the
// textarea does.

const INLINE = /(\*\*[^*\n]+\*\*|~~[^~\n]+~~|`[^`\n]+`|\[\[[^\]\n]+\]\]|\[[^\]\n]+\]\([^)\n]*\)|\*[^*\s][^*\n]*\*|(?<!\w)_[^_\n]+_(?!\w))/g;
const mark = (s) => html`<span class="t-mark">${s}</span>`;

function inline(s) {
  const out = [];
  let last = 0;
  for (const m of s.matchAll(INLINE)) {
    const x = m[0];
    if (m.index > last) out.push(s.slice(last, m.index));
    if (x.startsWith("**")) out.push(mark("**"), html`<span class="t-strong">${x.slice(2, -2)}</span>`, mark("**"));
    else if (x.startsWith("~~")) out.push(mark("~~"), html`<span class="t-struck">${x.slice(2, -2)}</span>`, mark("~~"));
    else if (x.startsWith("`")) {
      // A colour is underlined in itself: drawn behind the text, so it takes no room.
      const hex = x.slice(1, -1);
      out.push(HEX.test(hex) ? html`<span class="t-code t-hex" style=${`--swatch:${hex}`}>${x}</span>` : html`<span class="t-code">${x}</span>`);
    }
    else if (x.startsWith("[[")) out.push(mark("[["), html`<span class="t-link">${x.slice(2, -2)}</span>`, mark("]]"));
    else if (x.startsWith("[")) {
      const at = x.indexOf("](");
      out.push(mark("["), html`<span class="t-link">${x.slice(1, at)}</span>`, mark(x.slice(at)));
    } else out.push(mark(x[0]), html`<span class="t-em">${x.slice(1, -1)}</span>`, mark(x.slice(-1)));
    last = m.index + x.length;
  }
  if (last < s.length) out.push(s.slice(last));
  return out;
}

function toneOf(text) {
  let fence = false;
  return text.split("\n").map((line, i) => {
    let body;
    let m;
    if (/^\s*```/.test(line)) { fence = !fence; body = mark(line); }
    else if (fence) body = html`<span class="t-code">${line}</span>`;
    else if ((m = /^(#{1,6}\s+)(.*)$/.exec(line))) body = [mark(m[1]), html`<span class="t-head">${inline(m[2])}</span>`];
    else if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) body = mark(line);
    else if ((m = /^(\s*(?:[-*+]|\d+\.)\s+)(\[[ xX]\]\s+)?(.*)$/.exec(line))) {
      body = [mark(m[1] + (m[2] || "")), m[2] && /x/i.test(m[2]) ? html`<span class="t-done">${m[3]}</span>` : inline(m[3])];
    } else if ((m = /^(\s*>\s?)(.*)$/.exec(line))) body = [mark(m[1]), inline(m[2])];
    else body = inline(line);
    return html`<div key=${i}>${body}${line ? "" : "​"}</div>`;
  });
}

// ---- putting markdown in ----

// What starts a line of a kind, and the start of any marked line (taken off before another goes on).
const LINE_KINDS = {
  heading: { start: "## ", is: /^\s*#{1,6}\s/ },
  list: { start: "- ", is: /^\s*[-*+]\s+(?!\[[ xX]\]\s)/ },
  todo: { start: "- [ ] ", is: /^\s*[-*+]\s+\[[ xX]\]\s/ },
  quote: { start: "> ", is: /^\s*>/ },
};
const LINE_START = /^(\s*)(#{1,6}\s+|>\s?|(?:[-*+]|\d+\.)\s+(?:\[[ xX]\]\s+)?)?/;

// `text` in place of from…to in the textarea, then selFrom…selTo selected. Typed through the
// browser where it can be, so its own undo takes it back; `quiet` (a colour while its picker is
// open) leaves the focus where it is.
function put(el, from, to, text, selFrom, selTo, quiet = false) {
  if (!quiet) {
    el.focus();
    el.setSelectionRange(from, to);
    if (document.execCommand("insertText", false, text)) { el.setSelectionRange(selFrom, selTo); return; }
  }
  el.setRangeText(text, from, to);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  if (!quiet) el.setSelectionRange(selFrom, selTo);
}

// The selection wrapped in `m` (bold, italic), or unwrapped when it already is.
function wrapIn(el, m) {
  const { value: v, selectionStart: a, selectionEnd: b } = el;
  if (v.slice(a - m.length, a) === m && v.slice(b, b + m.length) === m) {
    put(el, a - m.length, b + m.length, v.slice(a, b), a - m.length, b - m.length);
  } else put(el, a, b, m + v.slice(a, b) + m, a + m.length, b + m.length);
}

// The selected lines made one kind (a heading, a list, to-dos, a quote), or plain when all are.
function lineKind(el, kind) {
  const { start, is } = LINE_KINDS[kind];
  const { value: v, selectionStart: a, selectionEnd: b } = el;
  const from = v.lastIndexOf("\n", a - 1) + 1;
  let to = v.indexOf("\n", b > a && v[b - 1] === "\n" ? b - 1 : b);
  if (to < 0) to = v.length;
  const lines = v.slice(from, to).split("\n");
  const filled = lines.filter((l) => l.trim());
  const off = filled.length > 0 && filled.every((l) => is.test(l));
  const next = lines.map((l) => {
    if (!l.trim() && lines.length > 1) return l;
    return off ? l.replace(LINE_START, "$1") : l.replace(LINE_START, (_, indent) => indent + start);
  }).join("\n");
  if (a === b && lines.length === 1) put(el, from, to, next, from + next.length, from + next.length);
  else put(el, from, to, next, from, from + next.length);
}

function insert(el, text, caret = text.length) {
  const { selectionStart: a, selectionEnd: b } = el;
  put(el, a, b, text, a + caret, a + caret);
}

// A list, to-do, numbered or quoted line's start: its indent, its mark, and a to-do's box.
const LIST_LINE = /^(\s*)([-*+]|\d+\.|>)(\s+)(\[[ xX]\]\s+)?/;

// Enter on a list's line starts the next one (the number one up, the box empty); on a line that is
// only its mark it ends the list. False when the line is not a list's, so the Enter is the browser's.
function nextLine(el) {
  const { value: v, selectionStart: a, selectionEnd: b } = el;
  if (a !== b) return false;
  const from = v.lastIndexOf("\n", a - 1) + 1;
  let to = v.indexOf("\n", a);
  if (to < 0) to = v.length;
  const m = LIST_LINE.exec(v.slice(from, to));
  if (!m || a < from + m[0].length) return false;
  if (!v.slice(from + m[0].length, to).trim()) {
    put(el, from, to, m[1], from + m[1].length, from + m[1].length);
    return true;
  }
  const num = /^\d+\.$/.test(m[2]) ? `${parseInt(m[2], 10) + 1}.` : m[2];
  const start = "\n" + m[1] + num + m[3] + (m[4] ? "[ ] " : "");
  put(el, a, a, start, a + start.length, a + start.length);
  return true;
}

// Tab on a list's lines indents every selected line by two spaces, shift+Tab takes them back. False
// when the caret's line is not a list's, so Tab still moves on from the text.
function indentLines(el, out) {
  const { value: v, selectionStart: a, selectionEnd: b } = el;
  const from = v.lastIndexOf("\n", a - 1) + 1;
  let to = v.indexOf("\n", b > a && v[b - 1] === "\n" ? b - 1 : b);
  if (to < 0) to = v.length;
  const lines = v.slice(from, to).split("\n");
  if (!LIST_LINE.test(lines[0])) return false;
  const next = lines.map((l) => (!l.trim() ? l : out ? l.replace(/^ {1,2}/, "") : "  " + l));
  const moved = next[0].length - lines[0].length;
  const text = next.join("\n");
  if (text === v.slice(from, to)) return true;
  if (a === b) put(el, from, to, text, Math.max(from, a + moved), Math.max(from, a + moved));
  else put(el, from, to, text, from, from + text.length);
  return true;
}

// The drawer a page is written in. `onText(text)` hears every keystroke; `onClose()` Escape and close.
// `names` are the things on the board a [[link]] can name; `where` the board's name; `saving` what
// the board's save says (saved, saving…, not saved).
export function PageEditor({ item, mdOpts, names = [], where = "", saving = "", onText, onClose }) {
  useKeymapVersion();
  const [view, setView] = usePref("board.page.view", "split", { valid: (v) => VIEWS.includes(v), scope: "global" });
  // Whether the text under the title is written apart from it: so while the page leads with a
  // heading, and again once a title is typed; a heading typed at the top of a page without one
  // stays in the text until then, so the text never jumps under the caret.
  const [apart, setApart] = useState(() => leadOf(item.text).head !== null);
  const [colour, setColour] = useState("#f08a4b");
  const area = useRef(null);
  const colourAt = useRef(null);
  useEffect(() => { area.current?.focus(); }, []);
  const shown = apart ? bodyOf(item.text) : item.text;
  const setShown = (value) => onText(apart ? withBody(item.text, value) : value);
  const title = leadOf(item.text).head ?? "";
  const n = countsOf(item.text);
  const run = (fn) => () => { if (area.current) fn(area.current); };
  const keys = handle("board.page", {
    bold: run((el) => wrapIn(el, "**")),
    italic: run((el) => wrapIn(el, "*")),
    next: (e) => !e.isComposing && !e.shiftKey && !!area.current && nextLine(area.current),
    indent: (e) => !!area.current && indentLines(area.current, e.shiftKey),
  });
  const tip = (label, id) => {
    const k = id && keyOf("board.page", id);
    return k ? `${label} (${k})` : label;
  };
  // A colour from the picker goes in as `#hex`; while it is being picked it replaces the one it put,
  // quietly (the picker keeps the focus). Back in the text, the last one is put in again as typed,
  // so one undo takes the colour out.
  const pickColour = (e) => {
    const hex = e.currentTarget.value;
    setColour(hex);
    const el = area.current;
    if (!el) return;
    const code = "`" + hex + "`";
    const was = colourAt.current;
    const live = was && el.value.slice(was.from, was.from + was.code.length) === was.code;
    const from = live ? was.from : el.selectionStart;
    const to = live ? was.from + was.code.length : el.selectionEnd;
    const under = live ? was.under : el.value.slice(from, to);
    put(el, from, to, code, from + code.length, from + code.length, true);
    colourAt.current = { from, code, under };
  };
  const settleColour = () => {
    const was = colourAt.current;
    const el = area.current;
    colourAt.current = null;
    if (!was || !el || el.value.slice(was.from, was.from + was.code.length) !== was.code) return;
    const end = was.from + was.code.length;
    el.setRangeText(was.under, was.from, end);
    put(el, was.from, was.from + was.under.length, was.code, end, end);
  };
  const tool = (label, icon, act, id = null) => html`<button type="button" class="icon-btn" aria-label=${label} title=${tip(label, id)}
    onMouseDown=${(e) => e.preventDefault()} onClick=${run(act)}><${icon} size="md" /></button>`;
  const help = [
    { id: "heading", label: html`<kbd>## </kbd>`, desc: t("a heading; the first one names the page") },
    { id: "bold", label: html`<kbd>**bold**</kbd>`, desc: t("bold; *italic*") },
    { id: "todo", label: html`<kbd>- [ ] </kbd>`, desc: t("a to-do, ticked in the preview") },
    { id: "link", label: html`<kbd>[[thing]]</kbd>`, desc: t("a thing on the board, shown from the preview") },
    { id: "colour", label: html`<kbd>\`#f08a4b\`</kbd>`, desc: t("a colour, shown with its swatch") },
  ];
  const pickHelp = (id) => {
    const el = area.current;
    if (!el) return;
    if (id === "heading" || id === "todo") lineKind(el, id);
    else if (id === "bold") wrapIn(el, "**");
    else if (id === "link") insert(el, "[[]]", 2);
    else if (id === "colour") insert(el, "`" + colour + "`");
  };
  const titleField = html`<${TextField} bare className="bd-page-name" ariaLabel=${t("the page's title")} value=${title}
    placeholder=${t("untitled page")} maxLength=${80}
    onInput=${(e) => { const v = e.currentTarget.value; onText(withTitle(item.text, v)); setApart(!!v.trim()); }}
    onEnter=${() => area.current?.focus()} />`;
  const facts = [where, tn(n.words, "{n} word", "{n} words"), n.todos > 0 && t("{done} / {all} to-dos", { done: n.done, all: n.todos }), saving]
    .filter(Boolean).join(" · ");
  const views = html`<${Segmented} className="bd-page-views" label=${t("how the page is shown")} value=${view} onChange=${setView}
    options=${[
      { value: "write", label: html`<${IconPencil} size="md" />`, title: t("write") },
      { value: "split", label: html`<${IconColumns} size="md" />`, title: t("side by side") },
      { value: "preview", label: html`<${IconEye} size="md" />`, title: t("preview") },
    ]} />`;
  return html`<${Drawer} size="wide" scrim className="bd-page-drawer" label=${title || t("untitled page")}
    lead=${html`<span class="bd-page-icon"><${IconPage} size="lg" /></span>`} title=${titleField} hint=${facts} actions=${views} onClose=${onClose}>
    ${view !== "preview" && html`<div class="bd-page-tools" role="toolbar" aria-label=${t("put markdown in")}>
      ${tool(t("heading"), IconHeading, (el) => lineKind(el, "heading"))}
      ${tool(t("bold"), IconBold, (el) => wrapIn(el, "**"), "bold")}
      ${tool(t("italic"), IconItalic, (el) => wrapIn(el, "*"), "italic")}
      <span class="bd-page-sep"></span>
      ${tool(t("list"), IconList, (el) => lineKind(el, "list"))}
      ${tool(t("to-do"), IconTodo, (el) => lineKind(el, "todo"))}
      ${tool(t("quote"), IconQuote, (el) => lineKind(el, "quote"))}
      <span class="bd-page-sep"></span>
      <${MenuButton} className="bd-page-tool" label=${html`<${IconLink} size="md" />${t("link a thing…")}`} title=${t("a [[link]] to a thing on the board")}
        items=${names.length ? names.map((name) => ({ id: name, label: name })) : [{ id: "", label: t("nothing on the board has a name yet"), disabled: true }]}
        onPick=${(name) => area.current && insert(area.current, `[[${name}]]`)} />
      <span class="bd-page-colour" title=${t("a colour, put in as its #hex")}>
        <${ColorBox} label=${t("a colour")} value=${colour} onInput=${pickColour} />
      </span>
      <span class="grow"></span>
      <${MenuButton} label=${t("what the page takes")} title=${t("what the page takes")} icon=${html`<${IconHelp} size="md" />`}
        items=${help} onPick=${pickHelp} />
    </div>`}
    <div class=${"bd-page-edit " + view}>
      ${view !== "preview" && html`<div class="bd-page-write">
        <div class="bd-page-sheet">
          <div class="bd-page-tone" aria-hidden="true">${toneOf(shown)}</div>
          <textarea ref=${area} class="bd-page-text" value=${shown} spellcheck="false"
            aria-label=${t("the page, in markdown")} placeholder=${t("Write the page in markdown.")}
            onFocus=${settleColour}
            onKeyDown=${(e) => { if (keys(e)) e.preventDefault(); }}
            onInput=${(e) => { if (e.isTrusted) colourAt.current = null; setShown(e.currentTarget.value); }}></textarea>
        </div>
      </div>`}
      ${view !== "write" && html`<div class="bd-page-preview">
        ${item.text.trim() ? html`<${Markdown} text=${item.text} opts=${mdOpts} />` : html`<span class="hint">${t("nothing written yet")}</span>`}
      </div>`}
    </div>
  <//>`;
}
