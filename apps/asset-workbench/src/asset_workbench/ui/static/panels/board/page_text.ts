// What the page editor (page.tsx) does to its text: the title and the text under it, markdown put
// in at the selection (bold, a heading, a list, to-dos, a quote), Enter going on with a list and
// Tab indenting it, and the # typed for a colour (where it is, and the board's colours it names).

import type { BoardColour } from "./swatch_model.js";

// ---- the title and the text under it ----

const HEAD = /^(#{1,3})\s+(.*)$/;

type Lead = { lines: string[]; at: number; head: string | null };

// The page's lines, the first with words and, when that is a heading, its words (else null).
export function leadOf(text: string | null | undefined): Lead {
  const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
  const at = lines.findIndex((line) => line.trim());
  const match = at >= 0 ? HEAD.exec(lines[at]) : null;
  return { lines, at, head: match ? match[2] : null };
}

// The text under the title: what follows the leading heading, its blank lines left out.
export function bodyOf(text: string): string {
  const { lines, at, head } = leadOf(text);
  return head === null ? lines.join("\n") : lines.slice(at + 1).join("\n").replace(/^\n+/, "");
}

// The page with `body` under its leading heading (none: the body is the page).
export function withBody(text: string, body: string): string {
  const { lines, at, head } = leadOf(text);
  if (head === null) return body;
  const top = lines.slice(0, at + 1).join("\n");
  return body ? `${top}\n\n${body}` : `${top}\n`;
}

// ---- putting markdown in ----

export type LineKind = "heading" | "list" | "todo" | "quote";

// What starts a line of a kind, and the start of any marked line (taken off before another goes on).
const LINE_KINDS: Record<LineKind, { start: string; is: RegExp }> = {
  heading: { start: "## ", is: /^\s*#{1,6}\s/ },
  list: { start: "- ", is: /^\s*[-*+]\s+(?!\[[ xX]\]\s)/ },
  todo: { start: "- [ ] ", is: /^\s*[-*+]\s+\[[ xX]\]\s/ },
  quote: { start: "> ", is: /^\s*>/ },
};
const LINE_START = /^(\s*)(#{1,6}\s+|>\s?|(?:[-*+]|\d+\.)\s+(?:\[[ xX]\]\s+)?)?/;

// `text` in place of from…to in the textarea, then selFrom…selTo selected. Typed through the
// browser where it can be, so its own undo takes it back; `quiet` (a colour while its picker is
// open) leaves the focus where it is.
export function put(el: HTMLTextAreaElement, from: number, to: number, text: string, selFrom: number, selTo: number, quiet = false): void {
  if (!quiet) {
    el.focus();
    el.setSelectionRange(from, to);
    if (document.execCommand("insertText", false, text)) { el.setSelectionRange(selFrom, selTo); return; }
  }
  el.setRangeText(text, from, to);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  if (!quiet) el.setSelectionRange(selFrom, selTo);
}

// The selection wrapped in `mark` (bold, italic), or unwrapped when it already is.
export function wrapIn(el: HTMLTextAreaElement, mark: string): void {
  const { value, selectionStart: a, selectionEnd: b } = el;
  if (value.slice(a - mark.length, a) === mark && value.slice(b, b + mark.length) === mark) {
    put(el, a - mark.length, b + mark.length, value.slice(a, b), a - mark.length, b - mark.length);
  } else put(el, a, b, mark + value.slice(a, b) + mark, a + mark.length, b + mark.length);
}

// The start and end of the lines the selection touches (a selection ending at a line's start
// leaves that line out).
function selectedLines(el: HTMLTextAreaElement): { from: number; to: number; lines: string[] } {
  const { value, selectionStart: a, selectionEnd: b } = el;
  const from = value.lastIndexOf("\n", a - 1) + 1;
  let to = value.indexOf("\n", b > a && value[b - 1] === "\n" ? b - 1 : b);
  if (to < 0) to = value.length;
  return { from, to, lines: value.slice(from, to).split("\n") };
}

// The selected lines made one kind (a heading, a list, to-dos, a quote), or plain when all are.
export function lineKind(el: HTMLTextAreaElement, kind: LineKind): void {
  const { start, is } = LINE_KINDS[kind];
  const { selectionStart: a, selectionEnd: b } = el;
  const { from, to, lines } = selectedLines(el);
  const filled = lines.filter((line) => line.trim());
  const isOff = filled.length > 0 && filled.every((line) => is.test(line));
  const next = lines.map((line) => {
    if (!line.trim() && lines.length > 1) return line;
    return isOff ? line.replace(LINE_START, "$1") : line.replace(LINE_START, (_, indent: string) => indent + start);
  }).join("\n");
  if (a === b && lines.length === 1) put(el, from, to, next, from + next.length, from + next.length);
  else put(el, from, to, next, from, from + next.length);
}

export function insert(el: HTMLTextAreaElement, text: string, caret = text.length): void {
  const { selectionStart: a, selectionEnd: b } = el;
  put(el, a, b, text, a + caret, a + caret);
}

// A list, to-do, numbered or quoted line's start: its indent, its mark, and a to-do's box.
const LIST_LINE = /^(\s*)([-*+]|\d+\.|>)(\s+)(\[[ xX]\]\s+)?/;

// Enter on a list's line starts the next one (the number one up, the box empty); on a line that is
// only its mark it ends the list. False when the line is not a list's, so the Enter is the browser's.
export function nextLine(el: HTMLTextAreaElement): boolean {
  const { value, selectionStart: a, selectionEnd: b } = el;
  if (a !== b) return false;
  const from = value.lastIndexOf("\n", a - 1) + 1;
  let to = value.indexOf("\n", a);
  if (to < 0) to = value.length;
  const match = LIST_LINE.exec(value.slice(from, to));
  if (!match || a < from + match[0].length) return false;
  if (!value.slice(from + match[0].length, to).trim()) {
    put(el, from, to, match[1], from + match[1].length, from + match[1].length);
    return true;
  }
  const num = /^\d+\.$/.test(match[2]) ? `${parseInt(match[2], 10) + 1}.` : match[2];
  const start = "\n" + match[1] + num + match[3] + (match[4] ? "[ ] " : "");
  put(el, a, a, start, a + start.length, a + start.length);
  return true;
}

// Tab on a list's lines indents every selected line by two spaces, shift+Tab takes them back. False
// when the caret's line is not a list's, so Tab still moves on from the text.
export function indentLines(el: HTMLTextAreaElement, isOut: boolean): boolean {
  const { value, selectionStart: a, selectionEnd: b } = el;
  const { from, to, lines } = selectedLines(el);
  if (!LIST_LINE.test(lines[0])) return false;
  const next = lines.map((line) => (!line.trim() ? line : isOut ? line.replace(/^ {1,2}/, "") : "  " + line));
  const moved = next[0].length - lines[0].length;
  const text = next.join("\n");
  if (text === value.slice(from, to)) return true;
  if (a === b) put(el, from, to, text, Math.max(from, a + moved), Math.max(from, a + moved));
  else put(el, from, to, text, from, from + text.length);
  return true;
}

// ---- a colour by #, at the caret ----

export type HashTyped = { from: number; query: string };

// The # being typed just before the caret and what follows it, when it starts a word: {from, query}.
const HASH = /(^|[\s(])#([\w-]{0,20})$/;
export function hashAt(el: HTMLTextAreaElement): HashTyped | null {
  if (el.selectionStart !== el.selectionEnd) return null;
  const before = el.value.slice(Math.max(0, el.selectionStart - 24), el.selectionStart);
  const match = HASH.exec(before);
  return match ? { from: el.selectionStart - match[2].length - 1, query: match[2].toLowerCase() } : null;
}

// Where `at` in the textarea is drawn, from its top left (a copy of its text, measured): the
// caret's line's foot.
const COPIED = ["boxSizing", "width", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "borderTopWidth",
  "borderRightWidth", "borderBottomWidth", "borderLeftWidth", "fontFamily", "fontSize", "fontWeight", "letterSpacing",
  "lineHeight", "tabSize", "wordSpacing"] as const;
export function caretOf(el: HTMLTextAreaElement, at: number): { x: number; y: number } {
  const style = getComputedStyle(el);
  const copy = document.createElement("div");
  for (const name of COPIED) copy.style[name] = style[name];
  Object.assign(copy.style, { position: "absolute", visibility: "hidden", whiteSpace: "pre-wrap", overflowWrap: "break-word", left: "-9999px", top: "0" });
  copy.textContent = el.value.slice(0, at);
  const mark = document.createElement("span");
  mark.textContent = "#";
  copy.appendChild(mark);
  document.body.appendChild(copy);
  const line = parseFloat(style.lineHeight) || mark.offsetHeight;
  const out = { x: el.offsetLeft + mark.offsetLeft - el.scrollLeft, y: el.offsetTop + mark.offsetTop - el.scrollTop + line };
  copy.remove();
  return out;
}

// The board's colours that answer `query`: a hex starting so, or a name with a word starting so.
export const answering = (colours: ReadonlyArray<BoardColour>, query: string): BoardColour[] =>
  colours.filter(({ hex, name }) => !query || hex.slice(1).startsWith(query)
    || (name && name.toLowerCase().split(/\s+/).some((word) => word.startsWith(query)))).slice(0, 8);
