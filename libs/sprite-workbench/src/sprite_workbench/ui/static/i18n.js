// @ts-check
"use strict";

// The page's words in the person's language (docs/spec/i18n.md). The English sentence in the
// code is the key: t("removed {name}", { name }) answers the catalog's sentence for it, or the
// English one when the catalog has none, so a page not translated yet still reads. A server's
// no is translated by its code and params (errorText), never by its English words.
//
//   t("removed {name}", { name })                      // "odstraněno: fox"
//   tn(n, "{n} frame", "{n} frames")                   // "3 snímky"; English picks one or other
//   tx("stopped at {step}: {why}", { step: html`<b>…` }) // the same, with markup among the words
//   errorText(e)                                       // a ServerError, an answer's Error, text
//   const STEPS = [{ name: w("render") }]; … tw(step.name)  // a word a list keeps, drawn later
//
// The language is chosen before any module reads a word (this module awaits its catalog), so a
// word a module keeps at its top is in the language too. Choosing one is lib/language.js.
// sprite-workbench's pages reach this file through the import map; its copy there is the same.

/** @typedef {"en" | "cs"} Language */
/** @typedef {string | { one?: string, few?: string, many?: string, other: string }} Words */
/**
 * A language's words: the page's sentences by their English, and the server's by code. An error
 * code set to null keeps the server's own words (they are a tool's or the OS's, not a sentence
 * of ours).
 * @typedef {object} Catalog
 * @property {Record<string, Words>} ui
 * @property {Record<string, string | null>} errors
 */

/** @type {{ id: Language, name: string }[]} */
export const LANGUAGES = [
  { id: "en", name: "English" },
  { id: "cs", name: "čeština" },
];
export const STORE_KEY = "asset-workbench:language";

/** @param {unknown} id @returns {id is Language} */
export const known = (id) => LANGUAGES.some((l) => l.id === id);

function stored() {
  try {
    const saved = localStorage.getItem(STORE_KEY);
    return known(saved) ? saved : "en";
  } catch (error) {
    return "en"; // storage can be blocked; English still reads
  }
}

/** @type {Language} */
export const language = typeof localStorage === "undefined" ? "en" : stored();
if (typeof document !== "undefined") document.documentElement.lang = language;
// What dates and numbers are written by: English keeps the browser's own way (en-GB, en-US…).
export const locale = language === "en" ? undefined : language;

/** @type {Catalog} */
const ENGLISH = { ui: {}, errors: {} };
/** @type {Catalog} */
const catalog = language === "en" ? ENGLISH : await import(`./locales/${language}.js`).then((m) => m.default, () => ENGLISH);
const plurals = new Intl.PluralRules(language);

/** @param {unknown} value */
function shown(value) {
  if (Array.isArray(value)) return value.map(shown).join(", ");
  if (value == null) return "";
  return String(value);
}

/**
 * The template's {names} filled from params; a name params lack stays as it is.
 * @param {string} template @param {Record<string, unknown>} params
 */
function fill(template, params) {
  return template.replace(/\{(\w+)\}/g, (whole, name) => (name in params ? shown(params[name]) : whole));
}

/**
 * One form of words: a plural's for `count`.
 * @param {Words} words @param {number} count
 */
function form(words, count) {
  if (typeof words === "string") return words;
  const kind = plurals.select(count);
  return words[kind] ?? words.other;
}

/**
 * A sentence of the page in the person's language, its {names} filled from params.
 * @param {string} english @param {Record<string, unknown>} [params]
 */
export function t(english, params = {}) {
  const words = catalog.ui[english];
  return fill(words == null ? english : form(words, Number(params.n ?? 1)), params);
}

/**
 * A word kept in a list (a step's name, a menu's label) rather than said where it is drawn:
 * answers the English as it is, and marks it for the catalogs. Draw it with tw().
 * @param {string} english
 */
export const w = (english) => english;

/**
 * t() for a word a list holds (see w()), or any word known only when the page runs; a word no
 * catalog has reads as it is.
 * @param {unknown} english @param {Record<string, unknown>} [params]
 */
export function tw(english, params = {}) {
  return english == null ? "" : t(String(english), params);
}

/**
 * A sentence that changes with a count: English picks `one` or `other`, a catalog its own
 * language's form, keyed by the English `other`. `{n}` is the count unless params say.
 * @param {number} n @param {string} one @param {string} other @param {Record<string, unknown>} [params]
 */
export function tn(n, one, other, params = {}) {
  const all = { n, ...params };
  const words = catalog.ui[other];
  if (words != null) return fill(form(words, n), all);
  return fill(n === 1 ? one : other, all);
}

/**
 * t() with markup among the words: answers a list of text and the params' own values, for
 * html`${tx(…)}`.
 * @param {string} english @param {Record<string, unknown>} [params]
 * @returns {unknown[]}
 */
export function tx(english, params = {}) {
  const words = catalog.ui[english];
  const template = words == null ? english : form(words, Number(params.n ?? 1));
  return template.split(/(\{\w+\})/).filter(Boolean).map((part) => {
    const name = /^\{(\w+)\}$/.exec(part)?.[1];
    if (!name || !(name in params)) return part;
    const value = params[name];
    return typeof value === "object" && value !== null && !Array.isArray(value) ? value : shown(value);
  });
}

/**
 * What a failure says, in the person's language: a ServerError or an answer's Error by its code
 * and params, anything else by its words. `{message}` in a catalog's sentence is the server's.
 * @param {unknown} error
 */
export function errorText(error) {
  if (error == null) return "";
  if (typeof error !== "object") return String(error);
  const { code, params, message } = /** @type {{ code?: string, params?: Record<string, unknown>, message?: string }} */ (error);
  const english = message || String(error);
  const template = code ? catalog.errors[code] : null;
  return template ? fill(template, { ...(params || {}), message: english }) : english;
}
