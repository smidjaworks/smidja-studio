// Settings › connections (settings canvas 2026-11-14, 2B): what the workbench talks to, one row
// each: what it is for, where it points, whether it answers, and the way to its own section.
// "test all" runs each section's own test. Each row also says how often its check asks it, and
// what it last answered, with "check now" (TODO canvas 2026-11-16 (2), HB; state/checks.tsx).

import type { JSX } from "preact";
import { SettingGroup, SettingRow } from "../../ui/setting_row.js";
import { SelectBox } from "../../ui/select.js";
import { useBanner } from "../../ui/banner.js";
import { agoText, joined, msText } from "../../lib/format.js";
import { checkReason, everyName, useChecks } from "../../state/checks.js";
import { downWord } from "../../state/comfy.js";
import type { CheckState } from "../../state/checks.js";
import { t, tw } from "../../lib/i18n.js";
import { searchAnswers } from "./services.js";
import type { Test } from "./services.js";
import { nameOf } from "./saved_lists.js";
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
    section, what: t("renders pictures, clips and music"), where: joined(nameOf(state.hosts.hosts, state.hosts.inUse), state.settings?.comfy_host),
    test: state.comfy, ok: state.comfy.version ?? "", err: downWord(state.comfy.code, t("not reachable")), run: state.runComfyTest,
  };
}

function llmConnection(state: SettingsState, section: Section): Connection {
  const { llm } = state;
  return {
    section, what: t("writes and rewrites prompts, answers in the board chat"), where: joined(llm.label, llm.providerLabel !== llm.label ? llm.providerLabel : ""),
    test: llm.test, ok: llm.test.model ?? "", err: t("failed"), run: llm.runTest,
  };
}

function searchConnection(state: SettingsState, section: Section): Connection {
  const { search } = state;
  return { section, what: t("the board chat's web line"), where: search.label, test: search.test, ok: searchAnswers(search.provider, search.test), err: t("failed"), run: search.runTest };
}

// Asked through its check alone (settings › voice server's own page has it and *start it*).
function voiceConnection(state: SettingsState, section: Section): Connection {
  return { section, what: t("makes voices and records lines"), where: String(state.settings?.voice_address ?? ""), test: { status: "idle" }, ok: "", err: t("no answer"), run: () => {} };
}

const CONNECTIONS: Record<string, (state: SettingsState, section: Section) => Connection> = {
  comfyui: comfyConnection, llm: llmConnection, web_search: searchConnection, voice_server: voiceConnection,
};

// The connections there are now, in the side list's order (web search and the voice server only while each has a section).
const connectionsOf = (state: SettingsState): Connection[] =>
  state.pages.filter((section) => section.id in CONNECTIONS).map((section) => CONNECTIONS[section.id](state, section));

// Where the connection stands: its check's last answer (HB, "answered 2 min ago · 340 ms", "no
// answer") once it has one, else what the section's own test knows. Why there was no answer is a
// sentence, said on its own line under the row (noAnswerWhy), not squeezed beside the controls.
function ConnectionStatus({ connection, check, isAsking }: { connection: Connection; check?: CheckState; isAsking: boolean }): JSX.Element {
  if (isAsking || connection.test.status === "testing") return <Status test={{ status: "testing" }} ok="" testing={t("asking…")} err="" />;
  if (!check?.last) return <Status test={connection.test} ok={connection.ok} testing={t("asking…")} err={connection.err} idle={t("not tested")} />;
  const { last } = check;
  return <Status test={{ status: last.ok ? "ok" : "err" }} ok={msText(last.latency_ms)} testing=""
    answered={t("answered {ago}", { ago: agoText(last.at) })} err={t("no answer")} />;
}

// Why the check's last ask found no answer, for the line under the row; null while it answers.
function noAnswerWhy(check: CheckState | undefined, isAsking: boolean): string | null {
  return !isAsking && check?.last && !check.last.ok ? checkReason(check) : null;
}

// How often the check is asked, and asking it now.
function CheckControls({ check, name }: { check: CheckState; name: string }): JSX.Element {
  const showBanner = useBanner();
  const { intervals, asking, runNow, setEvery } = useChecks();
  return (
    <>
      <SelectBox className="conn-every" label={t("how often {what} is checked", { what: name })} value={String(check.every)}
        options={intervals.map((minutes) => [String(minutes), everyName(minutes)])}
        onChange={(e) => setEvery(check.id, Number(e.currentTarget.value)).catch((error) => showBanner.error(error))} />
      <button type="button" class="btn small text" disabled={asking.has(check.id)} aria-label={t("check {what} now", { what: name })}
        onClick={() => runNow(check.id).catch((error) => showBanner.error(error))}>{t("check now")}</button>
    </>
  );
}

function ConnectionRow({ state, connection }: { state: SettingsState; connection: Connection }): JSX.Element {
  const { section } = connection;
  const name = tw(section.name);
  const { checks, asking } = useChecks();
  const check = checks.find((each) => each.id === section.id);
  const isAsking = !!check && asking.has(check.id);
  return (
    <SettingRow label={<><section.icon size={20} className="set-row-icon" />{name}</>} hint={`${connection.what} · ${connection.where}`}
      error={noAnswerWhy(check, isAsking)}>
      <ConnectionStatus connection={connection} check={check} isAsking={isAsking} />
      {check && <CheckControls check={check} name={name} />}
      <button type="button" class="btn small text" aria-label={t("set up {what}", { what: name })}
        onClick={() => state.setTab(section.id)}>{t("set up →")}</button>
    </SettingRow>
  );
}

export function ConnectionsPage({ state, section }: PageProps): JSX.Element {
  const showBanner = useBanner();
  const connections = connectionsOf(state);
  const { checks, asking, runNow } = useChecks();
  const isTesting = asking.size > 0 || connections.some((connection) => connection.test.status === "testing");
  // A connection with a check is asked through it, so its row says the answer; else its own test.
  const ask = (connection: Connection): void => {
    if (checks.some((check) => check.id === connection.section.id)) runNow(connection.section.id).catch((error) => showBanner.error(error));
    else connection.run();
  };
  const testAll = (
    <button type="button" class="btn small tonal" title={t("asks each one whether it answers")} disabled={isTesting}
      onClick={() => connections.forEach(ask)}>{isTesting ? t("testing…") : t("test all")}</button>
  );
  return (
    <>
      <SectionHead section={section} tools={testAll} />
      <SettingGroup label={tw(section.name)}>
        {connections.map((connection) => <ConnectionRow key={connection.section.id} state={state} connection={connection} />)}
      </SettingGroup>
      <p class="set-quiet">{t("Each one is asked when the workbench starts, then again on its own interval; one that stops answering is marked in the status bar. Only at start: after that it is asked only when you press check now or test.")}</p>
      <p class="set-quiet">{t("Keys are kept in the OS keyring and never shown back.")}</p>
    </>
  );
}
