// What the "+ my own" field (own_prompts.tsx) makes of what is typed in it: a choice in braces is a
// matrix of every combination, a pasted list one prompt per item, each checked against the batch.
// Pure, so the dialog and a test read the same rules.
import { joined } from "../../lib/format.js";


// A list number or bullet at the start of a line: "1. ", "2) ", "- ", "* ".
const LEAD = /^\s*(?:\d+[.)]|[-*•])\s+/;

// A matrix past this many prompts waits for a tick saying so; past MATRIX_MAX it is refused.
export const MATRIX_ASK = 64;
export const MATRIX_MAX = 512;

// "\{", "\}" and "\|" are the characters themselves, not a choice.
const ESCAPED = "{}|";

// A piece of the text: said as it is, or a choice of words.
type Part = string | string[];
export type PasteMode = "numbered" | "blank" | "lines" | "one";
export type OwnRow = { label: string; prompt: string; axes: string[] };
// A row the field makes; `twin` is the label of the batch's row with the same words (null: repeated above).
export type MadeRow = OwnRow & { twin?: string | null };
export type OwnReading = { mode: PasteMode; braces: boolean; count: number; made: MadeRow[] };

const isEscape = (text: string, at: number): boolean => text[at] === "\\" && ESCAPED.includes(text[at + 1] ?? "-");

// The words of a choice opening at `start` (just after its "{"), and where its "}" is (or the end).
function choiceAt(text: string, start: number): { words: string[]; end: number } {
  const words = [""];
  let j = start;
  for (; j < text.length && text[j] !== "}"; j++) {
    if (isEscape(text, j)) words[words.length - 1] += text[++j];
    else if (text[j] === "|") words.push("");
    else words[words.length - 1] += text[j];
  }
  return { words: words.map((word) => word.trim()), end: j };
}

// The text cut at its choices: a string is said as it is, a list is one of its words.
// "{a|b}" is a choice; a brace with one word, or never closed, is said as written.
function parts(text: string): Part[] {
  const out: Part[] = [];
  let plain = "";
  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if (isEscape(text, i)) { plain += text[++i]; continue; }
    if (char !== "{") { plain += char; continue; }
    const { words, end } = choiceAt(text, i + 1);
    if (end >= text.length || words.length < 2) { plain += char; continue; }
    out.push(plain, words);
    plain = "";
    i = end;
  }
  out.push(plain);
  return out.filter((part) => part !== "");
}

// What a prompt with choices in braces makes: its axes (the choices, in order), how many
// prompts, and (while there are at most `limit`) each prompt with the words it took, the first
// axis changing slowest. A prompt without choices has no axes and makes itself.
export function expand(text: string, limit: number = MATRIX_MAX): { axes: string[][]; count: number; prompts: Array<{ prompt: string; axes: string[] }> } {
  const cut = parts(text);
  const axes = cut.filter((part): part is string[] => Array.isArray(part));
  const count = axes.reduce((total, words) => total * words.length, 1);
  if (count > limit) return { axes, count, prompts: [] };
  let combos: string[][] = [[]];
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
export function matrixRows(label: string, text: string): OwnRow[] {
  const { axes, prompts } = expand(text);
  if (!axes.length) return [{ label, prompt: text.replace(/\\([{}|])/g, "$1").trim(), axes: [] }];
  return prompts.map(({ prompt, axes: taken }) => ({
    label: joined(label, ...taken),
    prompt,
    axes: taken,
  }));
}

// How a pasted text is cut into prompts, from what it looks like: a numbered or bulleted list
// (a line without a number continues the one above), blocks between blank lines, one a line, or
// one prompt.
export function detectMode(text: string): PasteMode {
  const lines = text.split(/\r?\n/).filter((line) => line.trim());
  if (lines.filter((line) => LEAD.test(line)).length >= 2) return "numbered";
  if (lines.length < 2) return "one";
  if (/\n\s*\n/.test(text.trim())) return "blank";
  return "lines";
}

const joinedLines = (block: string): string => block.split("\n").map((line) => line.trim()).filter(Boolean).join(" ");

// A numbered or bulleted list's items: a line without a number continues the one above.
function numberedItems(raw: string): string[] {
  const items: string[] = [];
  for (const line of raw.split("\n")) {
    if (!line.trim()) continue;
    if (LEAD.test(line) || items.length === 0) items.push(line.trim());
    else items[items.length - 1] += " " + line.trim();
  }
  return items;
}

export function splitPasted(text: string, mode: PasteMode): string[] {
  const raw = text.replace(/\r\n/g, "\n");
  const items = mode === "one" ? [joinedLines(raw)]
    : mode === "blank" ? raw.split(/\n\s*\n/).map(joinedLines)
    : mode === "numbered" ? numberedItems(raw)
    : raw.split("\n");
  return items.map((item) => item.trim().replace(LEAD, "").trim()).filter(Boolean);
}

const same = (text: string): string => text.toLowerCase().replace(/\s+/g, " ").trim();

// Everything the field makes: the mode it was read in, how many prompts the braces make
// (counted before any is written out), and each prompt with its label, axes and whether it is
// already in the batch (or repeated above), which leaves it out.
export function readOwn(text: string, label: string, rows: ReadonlyArray<{ prompt: string; label: string }>): OwnReading {
  const mode = detectMode(text);
  const items = text.trim() ? splitPasted(text, mode) : [];
  const count = items.reduce((total, item) => total + expand(item, 0).count, 0);
  const braces = items.some((item) => expand(item, 0).axes.length > 0);
  if (count > MATRIX_MAX) return { mode, braces, count, made: [] };
  const seen = new Map<string, string | null>(rows.map((row) => [same(row.prompt), row.label]));
  const made = items.flatMap((item) => matrixRows(label, item)).map((row) => {
    const twin = seen.get(same(row.prompt));
    if (twin === undefined) seen.set(same(row.prompt), null);
    return { ...row, twin: twin === undefined ? undefined : twin };
  });
  return { mode, braces, count, made };
}
