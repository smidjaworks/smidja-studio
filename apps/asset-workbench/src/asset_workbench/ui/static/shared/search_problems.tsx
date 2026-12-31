// What of a search could not be read (canvas 2026-12-31, S1): a line each, under the box, with the
// reason and what puts it right in one click. The box marks the term itself (ui/query_input.tsx).

import type { JSX } from "preact";
import { t, tx } from "../lib/i18n.js";
import { term, termsOf } from "../lib/query_text.js";
import { IconWarn } from "../ui/icons.js";

export type SearchProblem = Schema<"SearchProblem">;
type Said = { key?: string; value?: string; near?: string; takes?: string };

// `text` with the term `raw` replaced, or left out for "".
const replaced = (text: string, raw: string, by: string): string =>
  termsOf(text).map((one) => (one.raw === raw ? by : one.raw)).filter(Boolean).join(" ");

// The term as it was likely meant, when the server says what is near it.
function meant({ code, term: raw, params }: SearchProblem): string | null {
  const { value, near } = params as Said;
  const [one] = termsOf(raw);
  if (!near || !one) return null;
  if (code === "search.unknown_key_near") return term(near, one.values, one.minus);
  return term(one.key, one.values.map((held) => (held === value ? near : held)), one.minus);
}

// The reason, and what it did to the search.
function reason({ code, term: raw, params }: SearchProblem): unknown[] {
  const { key = "", value = "", takes = "" } = params as Said;
  const name = <b>{key}</b>;
  if (code === "search.unknown_key" || code === "search.unknown_key_near") return tx("There is no term {key}, so it is searched as words.", { key: name });
  if (code === "search.no_value") return tx("{key} says nothing, so nothing is found. It takes {takes}.", { key: name, takes });
  const isAlone = (termsOf(raw)[0]?.values.length ?? 1) < 2;
  return isAlone ? tx("{key} cannot be “{value}”, so nothing is found. It takes {takes}.", { key: name, value, takes })
    : tx("{key} cannot be “{value}”. It takes {takes}.", { key: name, value, takes });
}

type SearchProblemsProps = { problems: ReadonlyArray<SearchProblem>; value: string; onChange: (value: string) => void };

export function SearchProblems({ problems, value, onChange }: SearchProblemsProps): JSX.Element {
  return <div class="query-problems" role="status">{problems.map((problem) => {
    const better = meant(problem);
    return <div key={problem.at + problem.code + JSON.stringify(problem.params)} class="query-problem"><IconWarn size="sm" />
      <span>{reason(problem)}</span>
      {better && <button type="button" class="btn text small" onClick={() => onChange(replaced(value, problem.term, better))}>{t("use {term}", { term: better })}</button>}
      <button type="button" class="btn text small" onClick={() => onChange(replaced(value, problem.term, ""))}>{t("take it out")}</button></div>;
  })}</div>;
}
