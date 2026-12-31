// What the filters panel ticks, read from the search's text and written back into it: a key's
// chosen values and the way they count (any of them, all of them, none of them). Pure.

import { term, termsOf } from "../lib/query_text.js";
import type { Term } from "../lib/query_text.js";
import { t, w } from "../lib/i18n.js";

export type Way = "any" | "all" | "none";
export const WAYS: Record<Way, string> = { any: w("any of"), all: w("all of"), none: w("none of") };
// The keys a second term narrows further (library_query's `repeats`), so "all of" means something.
const NARROWING = ["tag", "size"];
export const waysOf = (key: string): Way[] => (NARROWING.includes(key) ? ["any", "all", "none"] : ["any", "none"]);

export const isSame = (a: string, b: string): boolean => a.toLowerCase() === b.toLowerCase();
const has = (values: ReadonlyArray<string>, value: string): boolean => values.some((one) => isSame(one, value));

// The values `text` gives `key`: the ones asked for, or with `minus` the ones left out.
export const chosenOf = (text: string, key: string, minus = false): string[] =>
  termsOf(text).filter((one) => one.key === key && one.minus === minus).flatMap((one) => one.values)
    .filter((value, at, all) => all.findIndex((one) => isSame(one, value)) === at);

// The way `text` asks for `key`'s values; null while it asks for one alone, or for none.
export function wayOf(text: string, key: string): Way | null {
  const asked = termsOf(text).filter((one) => one.key === key);
  const wanted = asked.filter((one) => !one.minus);
  if (wanted.length === 0) return asked.length > 0 ? "none" : null;
  if (wanted.length > 1 && NARROWING.includes(key)) return "all";
  return wanted.length > 1 || wanted[0].values.length > 1 ? "any" : null;
}

const joined = (raws: ReadonlyArray<string>): string => raws.join(" ").trim();

// `text` with `key`'s `value` taken out of the terms of that sign; one left with nothing goes.
function without(text: string, key: string, value: string, minus: boolean): string {
  const rest = (one: Term) => one.values.filter((held) => !isSame(held, value));
  return joined(termsOf(text).flatMap((one) => {
    if (one.key !== key || one.minus !== minus || !has(one.values, value)) return [one.raw];
    return rest(one).length ? [term(key, rest(one), minus)] : [];
  }));
}

// `text` with `value` asked for as `way` says: beside the values of the first such term, or, for
// all of them, as a term of its own.
function withOne(text: string, key: string, value: string, way: Way): string {
  const all = termsOf(text);
  const minus = way === "none";
  const first = way === "all" ? undefined : all.find((one) => one.key === key && one.minus === minus);
  if (!first) return joined([...all.map((one) => one.raw), term(key, value, minus)]);
  return joined(all.map((one) => (one === first ? term(key, [...one.values, value], minus) : one.raw)));
}

// `text` with `value` ticked, or its tick taken away.
export function ticked(text: string, key: string, value: string, way: Way): string {
  const minus = way === "none";
  return has(chosenOf(text, key, minus), value) ? without(text, key, value, minus) : withOne(text, key, value, way);
}

// `text` with the values ticked one way counting another way.
export function turned(text: string, key: string, from: Way, to: Way): string {
  const moving = chosenOf(text, key, from === "none");
  const bare = moving.reduce((rest, value) => without(rest, key, value, from === "none"), text);
  const held = chosenOf(bare, key, to === "none");
  return moving.filter((value) => !has(held, value)).reduce((now, value) => withOne(now, key, value, to), bare);
}

const orWords = (words: string[]): string => words.reduce((said, word) => t("{a} or {b}", { a: said, b: word }));
const andWords = (words: string[]): string => words.reduce((said, word) => t("{a} and {b}", { a: said, b: word }));

// What `text` asks of `key`, in words ("sora or fox, not old"); "" when nothing.
export function saidOf(text: string, key: string, label: (value: string) => string): string {
  const wanted = chosenOf(text, key).map(label);
  const left = chosenOf(text, key, true).map(label);
  const parts = [
    wanted.length ? (wayOf(text, key) === "all" ? andWords : orWords)(wanted) : "",
    left.length ? t("not {what}", { what: orWords(left) }) : "",
  ];
  return parts.filter(Boolean).join(", ");
}
