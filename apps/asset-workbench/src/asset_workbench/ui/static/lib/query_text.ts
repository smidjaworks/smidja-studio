// A search's text as terms (`tag:fox -tag:old run:"a b",c walk`), read as the server reads it
// (catalog/library_query.py): split on spaces but not inside quotes, a `-` in front for *not*, a
// key before the colon, and values a comma keeps apart. Pure.

export type Term = {
  // As typed.
  raw: string;
  minus: boolean;
  // Lower case; "" for a word.
  key: string;
  // What follows the key, its quotes taken off; and the values a comma keeps apart in it.
  value: string;
  values: string[];
};

const QUOTED = '"(?:\\\\"|[^"])*(?:"|$)';
const TERM = new RegExp(`(-?)(?:([A-Za-z]+):)?((?:${QUOTED}|[^\\s"])*)`, "g");
const PART = new RegExp(`(?:${QUOTED}|[^,"])+`, "g");

const unquoted = (text: string): string => text.replace(/\\"|"/g, (mark) => (mark === '"' ? "" : '"')).trim();

// The terms of `text`, in order.
export function termsOf(text: string | null | undefined): Term[] {
  return [...String(text ?? "").matchAll(TERM)].filter(([raw]) => raw !== "").map(([raw, minus, key, body]) => ({
    raw, minus: minus === "-", key: (key || "").toLowerCase(), value: unquoted(body),
    values: (body.match(PART) ?? []).map(unquoted).filter(Boolean),
  }));
}

// A value as a term spells it: in quotes when it holds a space, a comma or a quote.
const spelled = (value: string): string => (/[\s,"]/.test(value) ? `"${value.replace(/"/g, '\\"')}"` : value);

// A term as typed: `key` with one value, or with several, any of which will do.
export const term = (key: string, value: string | ReadonlyArray<string>, minus = false): string =>
  `${minus ? "-" : ""}${key}:${(typeof value === "string" ? [value] : value).map(spelled).join(",")}`;
