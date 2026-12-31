// The page's words in the person's language (docs/spec/i18n.md). The English sentence in the
// code is the key: t("removed {name}", { name }) answers the catalog's sentence for it, or the
// English one when the catalog has none, so a page not translated yet still reads. A server's
// no is translated by its code and params (errorText), never by its English words.
//
//   t("removed {name}", { name })                      // "odstraněno: fox"
//   tn(n, "{n} frame", "{n} frames")                   // "3 snímky"; English picks one or other
//   tx("stopped at {step}: {why}", { step: <b>…</b> }) // the same, with markup among the words
//   errorText(e)                                       // a ServerError, an answer's Error, text
//   const STEPS = [{ name: w("render") }]; … tw(step.name)  // a word a list keeps, drawn later
//
// The language is chosen before any module reads a word (this module awaits its catalog), so a
// word a module keeps at its top is in the language too. Choosing one is lib/language.js.

export type Language = "en" | "cs";
export type Words = string | { one?: string; few?: string; many?: string; other: string };
type Params = Record<string, unknown>;

// A language's words: the page's sentences by their English, and the server's by code. An error
// code set to null keeps the server's own words (they are a tool's or the OS's, not a sentence
// of ours).
export type Catalog = {
  ui: Record<string, Words>;
  errors: Record<string, string | null>;
};

export const LANGUAGES: { id: Language; name: string }[] = [
  { id: "en", name: "English" },
  { id: "cs", name: "čeština" },
];
export const STORE_KEY = "asset-workbench:language";

export const known = (id: unknown): id is Language => LANGUAGES.some((entry) => entry.id === id);

function storedLanguage(): Language {
  try {
    const saved = localStorage.getItem(STORE_KEY);
    return known(saved) ? saved : "en";
  } catch (error) {
    return "en"; // storage can be blocked; English still reads
  }
}

export const language: Language = typeof localStorage === "undefined" ? "en" : storedLanguage();
if (typeof document !== "undefined") document.documentElement.lang = language;
// What dates and numbers are written by: English keeps the browser's own way (en-GB, en-US…).
export const locale: string | undefined = language === "en" ? undefined : language;

const ENGLISH: Catalog = { ui: {}, errors: {} };
const catalog: Catalog = language === "en"
  ? ENGLISH
  : await import(`./locales/${language}.js`).then((module: { default: Catalog }) => module.default, () => ENGLISH);
const plurals = new Intl.PluralRules(language);
// A list said the language's way: "a, b and c" (en-GB's, no comma before the and), "a, b a c".
const lists = new Intl.ListFormat(language === "en" ? "en-GB" : language, { type: "conjunction" });

function shown(value: unknown): string {
  if (Array.isArray(value)) return value.map(shown).join(", ");
  if (value == null) return "";
  return String(value);
}

// The template's {names} filled from params; a name params lack stays as it is.
function fill(template: string, params: Params): string {
  return template.replace(/\{(\w+)\}/g, (whole, name: string) => (name in params ? shown(params[name]) : whole));
}

// One form of words: a plural's for `count`.
function form(words: Words, count: number): string {
  if (typeof words === "string") return words;
  const kind = plurals.select(count) as keyof Exclude<Words, string>;
  return words[kind] ?? words.other;
}

// A sentence of the page in the person's language, its {names} filled from params.
export function t(english: string, params: Params = {}): string {
  const words = catalog.ui[english];
  return fill(words == null ? english : form(words, Number(params.n ?? 1)), params);
}

// t() for an English word that says two things: `context` (a place, "export") picks which. The
// catalog keys it "context|english"; English reads the word as it is. gettext's pgettext.
export function tc(context: string, english: string, params: Params = {}): string {
  const words = catalog.ui[`${context}|${english}`];
  return fill(words == null ? english : form(words, Number(params.n ?? 1)), params);
}

// Things listed in a sentence, joined as the page's language joins them ("a, b and c").
export const listText = (items: ReadonlyArray<string>): string => lists.format(items);

// A word kept in a list (a step's name, a menu's label) rather than said where it is drawn:
// answers the English as it is, and marks it for the catalogs. Draw it with tw().
export const w = (english: string): string => english;

// t() for a word a list holds (see w()), or any word known only when the page runs; a word no
// catalog has reads as it is.
export function tw(english: unknown, params: Params = {}): string {
  return english == null ? "" : t(String(english), params);
}

// A sentence that changes with a count: English picks `one` or `other`, a catalog its own
// language's form, keyed by the English `other`. `{n}` is the count unless params say.
export function tn(count: number, one: string, other: string, params: Params = {}): string {
  const all = { n: count, ...params };
  const words = catalog.ui[other];
  if (words != null) return fill(form(words, count), all);
  return fill(count === 1 ? one : other, all);
}

// t() with markup among the words: answers a list of text and the params' own values, for
// `{tx(…)}` in TSX or html`${tx(…)}`.
export function tx(english: string, params: Params = {}): unknown[] {
  const words = catalog.ui[english];
  const template = words == null ? english : form(words, Number(params.n ?? 1));
  return template.split(/(\{\w+\})/).filter(Boolean).map((part) => {
    const name = /^\{(\w+)\}$/.exec(part)?.[1];
    if (!name || !(name in params)) return part;
    const value = params[name];
    return typeof value === "object" && value !== null && !Array.isArray(value) ? value : shown(value);
  });
}

// What a failure says, in the person's language: a ServerError or an answer's Error by its code
// and params, anything else by its words. `{message}` in a catalog's sentence is the server's.
export function errorText(error: unknown): string {
  if (error == null) return "";
  if (typeof error !== "object") return String(error);
  const { code, params, message } = error as { code?: string; params?: Params; message?: string };
  const english = message || String(error);
  const template = code ? catalog.errors[code] : null;
  return template ? fill(template, { ...(params || {}), message: english }) : english;
}
