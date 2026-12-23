// The pages of the services the workbench talks to (pages.tsx): ComfyUI, the LLM and the board
// chat's web search. ComfyUI and the LLM list what is kept, one in use (canvas Fn4GGNfo, H1); the
// web search has its test in the head, its providers as cards in a row, and then the chosen
// provider's own settings in a group under its name (settings canvas 2026-11-14, 2A).

import type { JSX } from "preact";
import { t, tx } from "../../lib/i18n.js";
import { dayText, joined, msText } from "../../lib/format.js";
import { TAVILY, searchAnswers, shownForProvider } from "./services.js";
import type { Test } from "./services.js";
import { Status } from "./controls.js";
import { RowGroup, SectionHead, rowsOf } from "./section_parts.js";
import { HostList } from "./host_list.js";
import { ConnectionList } from "./connection_list.js";
import type { PageProps } from "./section_parts.js";
import type { SettingsState } from "./state.js";

// What a remembered test says beside its state: when it was, and what else is known of it.
const testedWords = (test: Test, also: string | undefined): string =>
  joined(test.at ? t("tested {day}", { day: dayText(test.at) }) : "", also);

// `ok` is what a fresh answer said, `known` what is known besides of one the server remembers.
type TestHeadProps = { test: Test; ok: string; known?: string; testing: string; title: string; onTest: () => void };

// A section's test, in its head: where what is in use stands (a fresh result, or the server's
// record of its last test) and the button.
function TestHead({ test, ok, known, testing, title, onTest }: TestHeadProps): JSX.Element {
  const isTesting = test.status === "testing";
  return (
    <>
      <Status pill test={test} ok={test.remembered ? testedWords(test, known) : ok} testing={testing}
        err={test.remembered ? t("failed · {when}", { when: testedWords(test, known) }) : t("failed")} />
      <button type="button" class="btn small tonal" aria-label={t("test connection")} title={title}
        disabled={isTesting} onClick={onTest}>{isTesting ? t("testing…") : t("test")}</button>
    </>
  );
}

function LlmTest({ state }: { state: SettingsState }): JSX.Element {
  const { test, runTest } = state.llm;
  const ok = test.ms != null ? joined(t("replied in {time}", { time: msText(test.ms) }), test.model) : "";
  return <TestHead test={test} ok={ok} known={test.model} testing={t("testing {model}…", { model: state.llm.model || t("the model") })}
    title={t("sends one tiny completion to this endpoint")} onTest={runTest} />;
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
// What renders ask for, apart from where pipelines are kept.
const RENDER_ROWS = ["render_backdrop"];

// Settings › ComfyUI (canvas Fn4GGNfo, H1-hosts): every host kept (host_list.tsx), what renders
// ask for, then the pipelines' folder.
export function ComfyPage({ state, section }: PageProps): JSX.Element {
  const rows = rowsOf(state, section.id).filter((row) => !HOST_ROWS.includes(row.id));
  return (
    <>
      <SectionHead section={section} />
      <HostList state={state} />
      <RowGroup titled state={state} label={t("renders")} rows={rows.filter((row) => RENDER_ROWS.includes(row.id))} />
      <RowGroup state={state} label={t("pipelines")} rows={rows.filter((row) => !RENDER_ROWS.includes(row.id))} />
    </>
  );
}

// The chosen web search provider's test, which searches nothing.
function SearchTest({ state }: { state: SettingsState }): JSX.Element {
  const { provider, test, runTest } = state.search;
  const answers = searchAnswers(provider, test);
  return <TestHead test={test} ok={answers} known={test.status === "ok" ? answers : ""} testing={t("asking…")} onTest={runTest}
    title={provider === TAVILY ? t("asks Tavily for the key's usage; spends no search") : t("asks smidja-search for its health; searches nothing")} />;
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
