// Markdown as the board's notes write it, drawn as elements (never as HTML, so nothing typed can
// run): headings (#, ##, ###), paragraphs, lists (-, *, 1.), to-dos (- [ ] and - [x]), quotes (>),
// code blocks (```), a rule (---), and inline **bold**, *italic*, ~~struck~~, `code`, [text](https://…)
// and [[a name]]. A hex colour in backticks (`#c84b2c`) shows its colour beside it.
//
// `opts.onToggle(line)` hears a to-do's box ticked, with the line it is on, so the note's text can
// be changed there; `opts.link(name)` says what a [[name]] is: {title, onOpen} when it names
// something, null when it names nothing (drawn dim).

import type { JSX } from "preact";
import { t } from "./i18n.js";

export type LinkTarget = { title?: string; onOpen: () => void };
export type MarkdownOptions = {
  onToggle?: (line: number) => void;
  link?: (name: string) => LinkTarget | null;
};
type MarkdownProps = { text: string | null | undefined; opts?: MarkdownOptions };

type ListItem = { line: number; todo: { done: boolean } | null; text: string };
type Block =
  | { type: "h"; level: number; line: number; text: string }
  | { type: "hr"; line: number; text?: undefined }
  | { type: "code"; line: number; text: string }
  | { type: "quote"; line: number; text: string }
  | { type: "list"; ordered: boolean; line: number; items: ListItem[]; text?: undefined }
  | { type: "p"; line: number; text: string };
type Inline = string | JSX.Element;

export const HEX = /^#[0-9a-fA-F]{6}$/;
const INLINE = /(`[^`]+`)|(\[\[[^\]]+\]\])|(\*\*[^*]+\*\*)|(~~[^~]+~~)|(\*[^*\s][^*]*\*|_[^_\s][^_]*_)|(\[[^\]]+\]\(https?:\/\/[^)\s]+\))/g;
const ITEM = /^(\s*)([-*]|\d+[.)])\s+(\[( |x|X)\]\s+)?(.*)$/;
const FENCE = /^\s*```/;
const HEADING = /^(#{1,3})\s+(.*)$/;
const RULE = /^\s*(-{3,}|\*{3,})\s*$/;
const QUOTE = /^\s*>/;

const stopPress = (event: Event): void => event.stopPropagation();

// `code`, with a swatch beside it when it is a hex colour.
function codeToken(code: string, key: string): JSX.Element {
  if (!HEX.test(code)) return <code key={key}>{code}</code>;
  return <code key={key} class="md-hex"><span class="md-swatch" style={`background:${code}`}></span>{code}</code>;
}

// [[a name]]: a button when it names something on the board, else dim text.
function linkToken(name: string, opts: MarkdownOptions, key: string): JSX.Element {
  const found = opts.link ? opts.link(name) : null;
  if (!found) return <span key={key} class="md-link none" title={t("nothing on the board has this name")}>{name}</span>;
  return (
    <button type="button" key={key} class="md-link" title={found.title || name} onPointerDown={stopPress}
      onClick={(event) => { event.stopPropagation(); found.onOpen(); }}>{name}</button>
  );
}

// [text](https://…), opened in a new tab.
function anchorToken(token: string, key: string): JSX.Element {
  const at = token.indexOf("](");
  return (
    <a key={key} href={token.slice(at + 2, -1)} target="_blank" rel="noopener noreferrer"
      onPointerDown={stopPress}>{token.slice(1, at)}</a>
  );
}

// One match of INLINE as an element; its groups say which kind it is.
function inlineToken(match: RegExpMatchArray, opts: MarkdownOptions, key: string): JSX.Element {
  const token = match[0];
  if (match[1]) return codeToken(token.slice(1, -1), key);
  if (match[2]) return linkToken(token.slice(2, -2).trim(), opts, key);
  if (match[3]) return <strong key={key}>{inline(token.slice(2, -2), opts, key)}</strong>;
  if (match[4]) return <s key={key}>{inline(token.slice(2, -2), opts, key)}</s>;
  if (match[5]) return <em key={key}>{inline(token.slice(1, -1), opts, key)}</em>;
  return anchorToken(token, key);
}

function inline(text: string, opts: MarkdownOptions, keyBase = ""): Inline[] {
  const parts: Inline[] = [];
  let last = 0;
  let count = 0;
  for (const match of text.matchAll(INLINE)) {
    const start = match.index ?? 0;
    if (start > last) parts.push(text.slice(last, start));
    parts.push(inlineToken(match, opts, keyBase + "." + count++));
    last = start + match[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}

// Whether a line ends a paragraph: a blank, an item, a heading, a quote, a fence or a rule.
const endsParagraph = (line: string): boolean =>
  !line.trim() || ITEM.test(line) || /^(#{1,3})\s/.test(line) || /^\s*(>|```)/.test(line) || RULE.test(line);

// The lines from `start` while `keep` holds, and where that run stopped.
function runOf(lines: string[], start: number, keep: (line: string) => boolean): [string[], number] {
  const body: string[] = [];
  let at = start;
  while (at < lines.length && keep(lines[at])) body.push(lines[at++]);
  return [body, at];
}

// A list starting at `start`: its items, ordered or not, until a line of the other kind.
function listAt(lines: string[], start: number): [Block, number] {
  const isOrdered = /^\s*\d/.test(lines[start]);
  const [itemLines, end] = runOf(lines, start, (line) => ITEM.test(line) && /^\s*\d/.test(line) === isOrdered);
  const items = itemLines.map((line, offset) => {
    const match = ITEM.exec(line) as RegExpExecArray;
    return { line: start + offset, todo: match[3] ? { done: match[4] !== " " } : null, text: match[5] };
  });
  return [{ type: "list", ordered: isOrdered, line: start, items }, end];
}

// The block starting at line `at` and the line after it, or null for a blank line.
function blockAt(lines: string[], at: number): [Block, number] | null {
  const line = lines[at];
  if (FENCE.test(line)) {
    const [body, end] = runOf(lines, at + 1, (next) => !FENCE.test(next));
    return [{ type: "code", line: at, text: body.join("\n") }, end + 1];
  }
  const heading = HEADING.exec(line);
  if (heading) return [{ type: "h", level: heading[1].length, line: at, text: heading[2] }, at + 1];
  if (RULE.test(line)) return [{ type: "hr", line: at }, at + 1];
  if (QUOTE.test(line)) {
    const [body, end] = runOf(lines, at, (next) => QUOTE.test(next));
    return [{ type: "quote", line: at, text: body.map((next) => next.replace(/^\s*>\s?/, "")).join(" ") }, end];
  }
  if (ITEM.test(line)) return listAt(lines, at);
  if (!line.trim()) return null;
  const [body, end] = runOf(lines, at, (next) => !endsParagraph(next));
  return [{ type: "p", line: at, text: body.join(" ") }, end];
}

// Lines into blocks: {type, line, ...}. `line` is where a block (or a list item) starts.
function blocks(text: string | null | undefined): Block[] {
  const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
  const found: Block[] = [];
  let at = 0;
  while (at < lines.length) {
    const block = blockAt(lines, at);
    if (!block) { at++; continue; }
    found.push(block[0]);
    at = block[1];
  }
  return found;
}

function TodoBox({ item, opts }: { item: ListItem; opts: MarkdownOptions }): JSX.Element {
  return (
    <input type="checkbox" checked={!!item.todo?.done} disabled={!opts.onToggle} aria-label={item.text}
      onPointerDown={stopPress}
      onClick={(event) => { event.stopPropagation(); event.currentTarget.blur(); opts.onToggle?.(item.line); }} />
  );
}

function ListBlock({ block, opts, blockKey }: { block: Extract<Block, { type: "list" }>; opts: MarkdownOptions; blockKey: string }): JSX.Element {
  const Tag = block.ordered ? "ol" : "ul";
  return (
    <Tag class={block.items.some((item) => item.todo) ? "md-todos" : ""}>
      {block.items.map((item) => (
        <li key={item.line} class={item.todo ? "md-todo" + (item.todo.done ? " done" : "") : ""}>
          {item.todo && <TodoBox item={item} opts={opts} />}
          <span>{inline(item.text, opts, blockKey + "." + item.line)}</span>
        </li>
      ))}
    </Tag>
  );
}

function blockElement(block: Block, opts: MarkdownOptions): JSX.Element {
  const key = block.type + block.line;
  switch (block.type) {
    case "h": {
      const Tag = `h${block.level + 2}` as "h3" | "h4" | "h5";
      return <Tag key={key} class="md-h">{inline(block.text, opts, key)}</Tag>;
    }
    case "hr": return <hr key={key} />;
    case "code": return <pre key={key} class="md-code">{block.text}</pre>;
    case "quote": return <blockquote key={key}>{inline(block.text, opts, key)}</blockquote>;
    case "list": return <ListBlock key={key} block={block} opts={opts} blockKey={key} />;
    default: return <p key={key}>{inline(block.text, opts, key)}</p>;
  }
}

export function Markdown({ text, opts = {} }: MarkdownProps): JSX.Element {
  return <div class="md">{blocks(text).map((block) => blockElement(block, opts))}</div>;
}

// The note's text with the to-do on `line` ticked or unticked.
export function toggleTodo(text: string, line: number): string {
  const lines = String(text || "").split("\n");
  const match = ITEM.exec(lines[line] || "");
  if (!match || !match[3]) return text;
  lines[line] = lines[line].replace(/\[( |x|X)\]/, match[4] === " " ? "[x]" : "[ ]");
  return lines.join("\n");
}

// A note's title: its first heading, else its first line, for a page drawn small.
const TITLE_MOST = 80; // letters
export function titleOf(text: string | null | undefined): string {
  const found = blocks(text);
  const head = found.find((block) => block.type === "h") || found[0];
  return head ? String(head.text || "").replace(/[*_`~[\]]/g, "").slice(0, TITLE_MOST) : "";
}

// Every [[name]] a note links to.
export function linksIn(text: string | null | undefined): string[] {
  return [...String(text || "").matchAll(/\[\[([^\]]+)\]\]/g)].map((match) => match[1].trim());
}

// The text with `title` as its first heading: the first line, when it is a heading, is rewritten;
// else a heading is put in front. An empty title takes that heading away.
export function withTitle(text: string | null | undefined, title: string | null | undefined): string {
  const lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
  const clean = String(title || "").replace(/\s*\n\s*/g, " ");
  const at = lines.findIndex((line) => line.trim());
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

const wordCount = (text: string | undefined): number =>
  (String(text || "").replace(/[*_`~#>[\]()]/g, " ").match(/\S+/g) || []).length;

// What a page counts: its words (the marks of markdown left out), its to-dos and how many are
// done, and its [[links]].
export function countsOf(text: string | null | undefined): { words: number; todos: number; done: number; links: number } {
  let words = 0;
  let todos = 0;
  let done = 0;
  for (const block of blocks(text)) {
    if (block.type === "list") {
      for (const item of block.items) {
        words += wordCount(item.text);
        if (item.todo) { todos++; if (item.todo.done) done++; }
      }
    } else if (block.type !== "hr") words += wordCount(block.text);
  }
  return { words, todos, done, links: linksIn(text).length };
}
