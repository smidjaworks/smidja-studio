// Settings › connections (settings canvas 2026-11-14, 2B): what the workbench talks to, one row
// each: what it is for, where it points, whether it answers, and the way to its own section.
// Nothing is set here; "test all" runs each section's own test.

import type { JSX } from "preact";
import { SettingGroup, SettingRow } from "../../ui/setting_row.js";
import { t, tw } from "../../lib/i18n.js";
import type { Test } from "./services.js";
import { Status } from "./controls.js";
import { SectionHead } from "./section_parts.js";
import type { PageProps } from "./section_parts.js";
import type { Section } from "./sections.js";
import type { SettingsState } from "./state.js";

// One thing the workbench talks to: its section, what it is for, where it points now, where its
// connection stands (and what an answer said), and its test.
type Connection = { section: Section; what: string; where: string; test: Test; ok: string; err: string; run: () => void };

function comfyConnection(state: SettingsState, section: Section): Connection {
  return {
    section, what: t("renders pictures, clips and music"), where: String(state.settings?.comfy_host ?? ""),
    test: state.comfy, ok: state.comfy.version ?? "", err: t("not reachable"), run: state.runComfyTest,
  };
}

function llmConnection(state: SettingsState, section: Section): Connection {
  const { llm } = state;
  return {
    section, what: t("writes and rewrites prompts, answers in the board chat"), where: llm.label,
    test: llm.test, ok: llm.test.model ?? "", err: t("failed"), run: llm.runTest,
  };
}

function searchConnection(state: SettingsState, section: Section): Connection {
  const { search } = state;
  const answers = search.provider === "tavily" ? t("key works") : search.test.reads ? t("reads pages") : t("reads no pages");
  return { section, what: t("the board chat's web line"), where: search.label, test: search.test, ok: answers, err: t("failed"), run: search.runTest };
}

const CONNECTIONS: Record<string, (state: SettingsState, section: Section) => Connection> = {
  comfyui: comfyConnection, llm: llmConnection, web_search: searchConnection,
};

// The connections there are now, in the side list's order (web search only while it has a section).
const connectionsOf = (state: SettingsState): Connection[] =>
  state.pages.filter((section) => section.id in CONNECTIONS).map((section) => CONNECTIONS[section.id](state, section));

function ConnectionRow({ state, connection }: { state: SettingsState; connection: Connection }): JSX.Element {
  const { section, test } = connection;
  const name = tw(section.name);
  return (
    <SettingRow label={<><section.icon size={20} className="set-row-icon" />{name}</>} hint={`${connection.what} · ${connection.where}`}>
      <Status test={test} ok={connection.ok} testing={t("asking…")} err={connection.err} idle={t("not tested")} />
      <button type="button" class="btn small text" aria-label={t("set up {what}", { what: name })}
        onClick={() => state.setTab(section.id)}>{t("set up →")}</button>
    </SettingRow>
  );
}

export function ConnectionsPage({ state, section }: PageProps): JSX.Element {
  const connections = connectionsOf(state);
  const isTesting = connections.some((connection) => connection.test.status === "testing");
  const testAll = (
    <button type="button" class="btn small tonal" title={t("asks each one whether it answers")} disabled={isTesting}
      onClick={() => connections.forEach((connection) => connection.run())}>{isTesting ? t("testing…") : t("test all")}</button>
  );
  return (
    <>
      <SectionHead section={section} tools={testAll} />
      <SettingGroup label={tw(section.name)}>
        {connections.map((connection) => <ConnectionRow key={connection.section.id} state={state} connection={connection} />)}
      </SettingGroup>
      <p class="set-quiet">{t("Keys are kept in the OS keyring and never shown back.")}</p>
    </>
  );
}
