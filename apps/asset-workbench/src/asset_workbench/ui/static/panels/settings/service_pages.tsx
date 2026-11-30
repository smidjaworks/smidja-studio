// The pages of the services the workbench talks to (pages.tsx): ComfyUI, the LLM and the board
// chat's web search. ComfyUI and the LLM list what is kept, one in use (canvas Fn4GGNfo, H1); the
// web search has its test in the head, its providers as cards in a row, and then the chosen
// provider's own settings in a group under its name (settings canvas 2026-11-14, 2A).

import type { JSX } from "preact";
import { t, tx } from "../../lib/i18n.js";
import { dayText } from "../../lib/format.js";
import { shownForProvider } from "./services.js";
import type { Test } from "./services.js";
import { Status } from "./controls.js";
import { RowGroup, SectionHead, rowsOf } from "./section_parts.js";
import { HostList } from "./host_list.js";
import { ConnectionList } from "./connection_list.js";
import type { PageProps } from "./section_parts.js";
import type { SettingsState } from "./state.js";

// What a remembered test says beside its state: when it was, and what else is known of it.
const testedWords = (test: Test, also: string | undefined): string =>
  [test.at ? t("tested {day}", { day: dayText(test.at) }) : "", also].filter(Boolean).join(" · ");

// The LLM's test, in the head: where the connection in use stands (a fresh result, or the
// server's record of its last test) and the button.
function LlmTest({ state }: { state: SettingsState }): JSX.Element {
  const { test, isTesting, runTest } = state.llm;
  const model = state.llm.model || t("the model");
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

// Settings › LLM (canvas Fn4GGNfo, H1-llm): the connection in use's test in the head, every
// connection kept (connection_list.tsx), then the prompts' own rows.
export function LlmPage({ state, section }: PageProps): JSX.Element {
  const { test } = state.llm;
  return (
    <>
      <SectionHead section={section} tools={<LlmTest state={state} />} />
      {test.status === "err" && !test.remembered && test.error && <p class="set-problem" role="alert">{test.error}{test.hint && <span>{test.hint}</span>}</p>}
      <ConnectionList state={state} />
      <RowGroup state={state} label={t("prompts")} rows={rowsOf(state, section.id)} />
    </>
  );
}

// The rows settings › ComfyUI draws as a list of its own: the host in use is a saved host, and a
// hosted one's key goes in its host's dialog (both rows are still found by a search).
const HOST_ROWS = ["comfy_host", "comfy_api_key"];

// Settings › ComfyUI (canvas Fn4GGNfo, H1-hosts): every host kept (host_list.tsx), then the
// pipelines' folder.
export function ComfyPage({ state, section }: PageProps): JSX.Element {
  return (
    <>
      <SectionHead section={section} />
      <HostList state={state} />
      <RowGroup state={state} label={t("pipelines")} rows={rowsOf(state, section.id).filter((row) => !HOST_ROWS.includes(row.id))} />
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
