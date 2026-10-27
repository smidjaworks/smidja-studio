"use strict";

// Markdown as the board's notes write it, drawn as elements (never as HTML, so nothing typed can
// run): headings (#, ##, ###), paragraphs, lists (-, *, 1.), to-dos (- [ ] and - [x]), quotes (>),
// code blocks (```), a rule (---), and inline **bold**, *italic*, ~~struck~~, `code`, [text](https://…)
// and [[a name]]. A hex colour in backticks (`#c84b2c`) shows its colour beside it.
//
// `opts.onToggle(line)` hears a to-do's box ticked, with the line it is on, so the note's text can
// be changed there; `opts.link(name)` says what a [[name]] is: {title, onOpen} when it names
// something, null when it names nothing (drawn dim).

import { html } from "./html.js";

export const HEX = /^#[0-9a-fA-F]{6}$/;
const INLINE = /(`[^`]+`)|(\[\[[^\]]+\]\])|(\*\*[^*]+\*\*)|(~~[^~]+~~)|(\*[^*\s][^*]*\*|_[^_\s][^_]*_)|(\[[^\]]+\]\(https?:\/\/[^)\s]+\))/g;

function inline(text, opts, keyBase = "") {
  const out = [];
  let last = 0;
  let n = 0;
  for (const m of text.matchAll(INLINE)) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const token = m[0];
    const key = keyBase + "." + n++;
    if (m[1]) {
      const code = token.slice(1, -1);
      out.push(HEX.test(code)
        ? html`<code key=${key} class="md-hex"><span class="md-swatch" style=${`background:${code}`}></span>${code}</code>`
        : html`<code key=${key}>${code}</code>`);
    } else if (m[2]) {
      const name = token.slice(2, -2).trim();
      const found = opts.link ? opts.link(name) : null;
      out.push(found
        ? html`<button type="button" key=${key} class="md-link" title=${found.title || name}
            onPointerDown=${(e) => e.stopPropagation()} onClick=${(e) => { e.stopPropagation(); found.onOpen(); }}>${name}</button>`
        : html`<span key=${key} class="md-link none" title="nothing on the board has this name">${name}</span>`);
    } else if (m[3]) {
      out.push(html`<strong key=${key}>${inline(token.slice(2, -2), opts, key)}</strong>`);
    } else if (m[4]) {
      out.push(html`<s key=${key}>${inline(token.slice(2, -2), opts, key)}</s>`);
    } else if (m[5]) {
      out.push(html`<em key=${key}>${inline(token.slice(1, -1), opts, key)}</em>`);
    } else {
      const at = token.indexOf("](");
      out.push(html`<a key=${key} href=${token.slice(at + 2, -1)} target="_blank" rel="noopener noreferrer"
        onPointerDown=${(e) => e.stopPropagation()}>${token.slice(1, at)}</a>`);
    }
    last = m.index + token.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

const ITEM = /^(\s*)([-*]|\d+[.)])\s+(\[( |x|X)\]\s+)?(.*)$/;

// Lines into blocks: {type, line, ...}. `line` is where a block (or a list item) starts.
function blocks(text) {
  const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (/^\s*```/.test(line)) {
      const start = i;
      const body = [];
      i++;
      while (i < lines.length && !/^\s*```/.test(lines[i])) body.push(lines[i++]);
      i++;
      out.push({ type: "code", line: start, text: body.join("\n") });
      continue;
    }
    const heading = /^(#{1,3})\s+(.*)$/.exec(line);
    if (heading) { out.push({ type: "h", level: heading[1].length, line: i, text: heading[2] }); i++; continue; }
    if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) { out.push({ type: "hr", line: i }); i++; continue; }
    if (/^\s*>/.test(line)) {
      const start = i;
      const body = [];
      while (i < lines.length && /^\s*>/.test(lines[i])) body.push(lines[i++].replace(/^\s*>\s?/, ""));
      out.push({ type: "quote", line: start, text: body.join(" ") });
      continue;
    }
    if (ITEM.test(line)) {
      const ordered = /^\s*\d/.test(line);
      const items = [];
      while (i < lines.length && ITEM.test(lines[i]) && /^\s*\d/.test(lines[i]) === ordered) {
        const m = ITEM.exec(lines[i]);
        items.push({ line: i, todo: m[3] ? { done: m[4] !== " " } : null, text: m[5] });
        i++;
      }
      out.push({ type: "list", ordered, line: items[0].line, items });
      continue;
    }
    if (!line.trim()) { i++; continue; }
    const start = i;
    const body = [];
    while (i < lines.length && lines[i].trim() && !ITEM.test(lines[i]) && !/^(#{1,3})\s/.test(lines[i]) &&
      !/^\s*(>|```)/.test(lines[i]) && !/^\s*(-{3,}|\*{3,})\s*$/.test(lines[i])) body.push(lines[i++]);
    out.push({ type: "p", line: start, text: body.join(" ") });
  }
  return out;
}

export function Markdown({ text, opts = {} }) {
  return html`<div class="md">${blocks(text).map((b) => {
    const key = b.type + b.line;
    if (b.type === "h") {
      const Tag = `h${b.level + 2}`;
      return html`<${Tag} key=${key} class="md-h">${inline(b.text, opts, key)}<//>`;
    }
    if (b.type === "hr") return html`<hr key=${key} />`;
    if (b.type === "code") return html`<pre key=${key} class="md-code">${b.text}</pre>`;
    if (b.type === "quote") return html`<blockquote key=${key}>${inline(b.text, opts, key)}</blockquote>`;
    if (b.type === "list") {
      const Tag = b.ordered ? "ol" : "ul";
      return html`<${Tag} key=${key} class=${b.items.some((it) => it.todo) ? "md-todos" : ""}>
        ${b.items.map((it) => html`<li key=${it.line} class=${it.todo ? "md-todo" + (it.todo.done ? " done" : "") : ""}>
          ${it.todo && html`<input type="checkbox" checked=${it.todo.done} disabled=${!opts.onToggle} aria-label=${it.text}
            onPointerDown=${(e) => e.stopPropagation()} onClick=${(e) => { e.stopPropagation(); e.currentTarget.blur(); opts.onToggle?.(it.line); }} />`}
          <span>${inline(it.text, opts, key + "." + it.line)}</span>
        </li>`)}
      <//>`;
    }
    return html`<p key=${key}>${inline(b.text, opts, key)}</p>`;
  })}</div>`;
}

// The note's text with the to-do on `line` ticked or unticked.
export function toggleTodo(text, line) {
  const lines = String(text || "").split("\n");
  const m = ITEM.exec(lines[line] || "");
  if (!m || !m[3]) return text;
  lines[line] = lines[line].replace(/\[( |x|X)\]/, m[4] === " " ? "[x]" : "[ ]");
  return lines.join("\n");
}

// A note's title: its first heading, else its first line, for a page drawn small.
export function titleOf(text) {
  const b = blocks(text);
  const head = b.find((x) => x.type === "h") || b[0];
  return head ? String(head.text || "").replace(/[*_`~[\]]/g, "").slice(0, 80) : "";
}

// Every [[name]] a note links to.
export function linksIn(text) {
  return [...String(text || "").matchAll(/\[\[([^\]]+)\]\]/g)].map((m) => m[1].trim());
}

// The text with `title` as its first heading: the first line, when it is a heading, is rewritten;
// else a heading is put in front. An empty title takes that heading away.
export function withTitle(text, title) {
  const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
  const clean = String(title || "").replace(/\s*\n\s*/g, " ");
  const at = lines.findIndex((l) => l.trim());
  const head = at >= 0 ? /^(#{1,3})\s+/.exec(lines[at]) : null;
  if (head) {
    if (clean.trim()) lines[at] = `${head[1]} ${clean}`;
    else lines.splice(at, 1);
    return lines.join("\n");
  }
  if (!clean.trim()) return lines.join("\n");
  const rest = lines.join("\n").replace(/^\n+/, "");
  return rest ? `# ${clean}\n\n${rest}` : `# ${clean}\n`;
}

// What a page counts: its words (the marks of markdown left out), its to-dos and how many are
// done, and its [[links]].
export function countsOf(text) {
  let words = 0;
  let todos = 0;
  let done = 0;
  const count = (s) => { words += (String(s || "").replace(/[*_`~#>[\]()]/g, " ").match(/\S+/g) || []).length; };
  for (const b of blocks(text)) {
    if (b.type === "list") {
      for (const it of b.items) {
        count(it.text);
        if (it.todo) { todos++; if (it.todo.done) done++; }
      }
    } else if (b.type !== "hr") count(b.text);
  }
  return { words, todos, done, links: linksIn(text).length };
}
