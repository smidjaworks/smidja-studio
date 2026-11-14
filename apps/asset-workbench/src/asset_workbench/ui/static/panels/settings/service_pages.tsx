// The pages of the services the workbench talks to (pages.tsx): the LLM and the board chat's web
// search. Each has its test in the head, its providers as cards in a row, and then the chosen
// provider's own settings in a group under its name (settings canvas 2026-11-14, 2A).

import type { JSX } from "preact";
import { t, tx } from "../../lib/i18n.js";
import { dayText } from "../../lib/format.js";
import { shownForProvider } from "./services.js";
import type { Test } from "./services.js";
import { Status } from "./controls.js";
import { RowGroup, SectionHead, rowsOf } from "./section_parts.js";
import type { PageProps } from "./section_parts.js";
import type { SettingsState } from "./state.js";

// What a remembered test says beside its state: when it was, and what else is known of it.
const testedWords = (test: Test, also: string | undefined): string =>
  [test.at ? t("tested {day}", { day: dayText(test.at) }) : "", also].filter(Boolean).join(" · ");

// The LLM's test, in the head: where it stands (a fresh result, or the server's record of the
// last test of this provider) and the button.
function LlmTest({ state }: { state: SettingsState }): JSX.Element {
  const { test, isTesting, runTest } = state.llm;
  const model = (state.formState.form.llm_model as string | undefined) || t("the model"); // the form holds what the settings sent
  const okWords = test.remembered ? testedWords(test, test.model) : test.ms != null ? t("replied in {ms} ms", { ms: test.ms }) + (test.model ? ` · ${test.model}` : "") : "";
  return (
    <>
      <Status pill test={test} ok={okWords} testing={t("testing {model}…", { model })}
        err={test.remembered ? t("failed · {when}", { when: testedWords(test, test.model) }) : t("failed")} />
      <button type="button" class="btn small tonal" aria-label={t("test connection")} title={t("sends one tiny completion to this endpoint")}
        disabled={isTesting} onClick={runTest}>{isTesting ? t("testing…") : t("test")}</button>
    </>
  );
}

// The rows the chosen LLM provider's group holds; the rest of the section follows in its own.
const PROVIDER_OWN = ["llm_base_url", "llm_model", "llm_api_key"];

export function LlmPage({ state, section }: PageProps): JSX.Element {
  const { test, label } = state.llm;
  const rows = rowsOf(state, section.id);
  return (
    <>
      <SectionHead section={section} tools={<LlmTest state={state} />} />
      {test.status === "err" && test.error && <p class="set-problem" role="alert">{test.error}{test.hint && <span>{test.hint}</span>}</p>}
      <RowGroup state={state} label={t("LLM provider")} rows={rows.filter((row) => row.id === "llm_provider")} />
      <RowGroup titled state={state} label={label} rows={rows.filter((row) => PROVIDER_OWN.includes(row.id))} />
      <RowGroup state={state} label={t("prompts")} rows={rows.filter((row) => row.id !== "llm_provider" && !PROVIDER_OWN.includes(row.id))} />
    </>
  );
}

// The web search's test, in the head as the LLM's is: where the chosen provider stands, and the
// button (it searches nothing).
function SearchTest({ state }: { state: SettingsState }): JSX.Element {
  const { provider, test, runTest } = state.search;
  const answers = provider === "tavily" ? t("key works") : test.reads ? t("reads pages") : t("reads no pages");
  const isTesting = test.status === "testing";
  return (
    <>
      <Status pill test={test} ok={test.remembered ? testedWords(test, answers) : answers} testing={t("asking…")}
        err={test.remembered ? t("failed · {when}", { when: testedWords(test, "") }) : t("failed")} />
      <button type="button" class="btn small tonal" aria-label={t("test connection")}
        title={provider === "tavily" ? t("asks Tavily for the key's usage; spends no search") : t("asks smidja-search for its health; searches nothing")}
        disabled={isTesting} onClick={runTest}>{isTesting ? t("testing…") : t("test")}</button>
    </>
  );
}

export function WebSearchPage({ state, section }: PageProps): JSX.Element {
  const { search } = state;
  const rows = rowsOf(state, section.id);
  return (
    <>
      <SectionHead section={section} tools={<SearchTest state={state} />} />
      <RowGroup state={state} label={t("web search provider")} rows={rows.filter((row) => row.id === "search_provider")} />
      <RowGroup titled state={state} label={search.label}
        rows={rows.filter((row) => row.id !== "search_provider" && shownForProvider(row.id, search.provider))} />
      <p class="set-quiet">
        {tx("Used by the board chat's web line and nowhere else. The whole feature is switched in {where}", {
          where: <button type="button" class="btn small text" onClick={() => state.setTab("features")}>{t("settings › features →")}</button>,
        })}
      </p>
    </>
  );
}
