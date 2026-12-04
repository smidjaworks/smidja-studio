// Settings › about (desktop look canvas 2026-12-04, A2): everything a bug report needs, and nothing
// here is sent anywhere. The server answers its facts (GET /about); the page adds what only it
// knows: the window or browser it runs in, and whether ComfyUI answers (state/comfy.tsx, the
// title bar's own ask). *copy details* puts the section on the clipboard as plain text; the data
// and log folders open in the system's file browser (POST /about/open, the tray's way).

import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { bytesText, durationText } from "../lib/format.js";
import { copyText } from "../lib/download.js";
import { inDesktopWindow } from "../lib/shell.js";
import { useBanner } from "../ui/banner.js";
import { CouldNotLoad, Loading } from "../ui/empty.js";
import { HelpTip } from "../ui/help_tip.js";
import { SettingGroup, SettingRow } from "../ui/setting_row.js";
import { downWord, useComfyHealth } from "../state/comfy.js";
import type { ComfyHealth } from "../state/comfy.js";
import { t } from "../lib/i18n.js";

type About = Schema<"About">;
type Folder = "home" | "logs";
// One fact: its name, what it says, and the folder its row opens.
type Fact = { id: string; label: string; value: string; folder?: Folder };

const INSTALL: Record<About["install"], () => string> = {
  setup: () => t("the Windows setup"),
  source: () => t("a git checkout"),
  package: () => t("a Python package"),
};

// The browser by its user agent: Edge (and the window's WebView2, which is Edge), Chrome, Firefox.
// Asked in this order: Edge's agent names Chrome too, and Chrome's names Safari.
const BROWSERS: [name: string, mark: RegExp][] = [
  ["Edge", /Edg\/([\d.]+)/], ["Firefox", /Firefox\/([\d.]+)/], ["Chrome", /Chrome\/([\d.]+)/], ["Safari", /Version\/([\d.]+).*Safari/],
];

export function browserOf(agent: string): string {
  for (const [name, mark] of BROWSERS) {
    const found = mark.exec(agent);
    if (found) return `${name} ${found[1]}`;
  }
  return agent;
}

function windowText(): string {
  const browser = browserOf(navigator.userAgent);
  return inDesktopWindow() ? t("the Smidja Studio window · WebView2 ({browser})", { browser }) : t("a browser · {browser}", { browser });
}

function comfyText(about: About, health: ComfyHealth): string {
  const said = health.ok === true ? t("answers · ComfyUI {version}", { version: health.version ?? "?" })
    : health.ok === false ? downWord(health.code, t("not reachable")) : t("not asked yet");
  return `${about.comfy.name} · ${about.comfy.url} · ${said}`;
}

const sized = (file: Schema<"AboutFile">): string =>
  `${file.path} · ${file.bytes === null ? t("not there yet") : bytesText(file.bytes)}`;

function factsOf(about: About, health: ComfyHealth): Fact[] {
  const install = INSTALL[about.install]() + (about.git ? ` · ${about.git}` : "");
  const python = `${about.python.version} · ${about.python.embedded ? t("the setup's own") : t("installed on this computer")} · ${about.python.executable}`;
  return [
    { id: "version", label: t("version"), value: `${about.version} · ${install}` },
    { id: "python", label: t("Python"), value: python },
    { id: "window", label: t("window"), value: windowText() },
    { id: "system", label: t("system"), value: about.platform },
    { id: "home", label: t("data folder"), value: about.home, folder: "home" },
    { id: "server", label: t("server"), value: t("{address} · up {time}", { address: about.server.address, time: durationText(about.server.uptime_seconds) }) },
    { id: "comfy", label: t("ComfyUI"), value: comfyText(about, health) },
    { id: "llm", label: t("LLM"), value: `${about.llm.name} · ${about.llm.provider} · ${about.llm.model}` },
    { id: "catalog", label: t("catalog"), value: sized(about.catalog) },
    { id: "logs", label: t("logs"), value: sized(about.logs), folder: "logs" },
  ];
}

// The section as plain text, a line per fact, for a bug report.
export const detailsText = (facts: Fact[]): string => facts.map((fact) => `${fact.label}: ${fact.value}`).join("\n");

function OpenFolder({ folder }: { folder: Folder }): JSX.Element {
  const showBanner = useBanner();
  const open = (): void => { api.about.open(folder).catch((e) => showBanner.error(e)); };
  return <button type="button" class="btn small tonal" onClick={open}>{folder === "home" ? t("open the data folder") : t("open the log folder")}</button>;
}

function CopyDetails({ facts }: { facts: Fact[] }): JSX.Element {
  const showBanner = useBanner();
  const copy = (): void => {
    copyText(detailsText(facts)).then((isCopied) => (isCopied ? showBanner.done(t("copied the details")) : showBanner.error(t("could not copy"))));
  };
  return <button type="button" class="btn small tonal" onClick={copy}>{t("copy details")}</button>;
}

type AboutSectionProps = { head: (tools: Children) => JSX.Element; onLicences: () => void };

export function AboutSection({ head, onLicences }: AboutSectionProps): JSX.Element {
  const asked = useAnswer(() => api.about.read(), []);
  const health = useComfyHealth();
  if (asked.error) return <>{head(null)}<CouldNotLoad inline title={t("could not read what this copy runs on")} error={asked.error} onRetry={asked.reload} /></>;
  if (!asked.answer) return <>{head(null)}<Loading inline>{t("reading what this copy runs on…")}</Loading></>;
  const facts = factsOf(asked.answer, health);
  return (
    <>
      {head(<><CopyDetails facts={facts} /><HelpTip title={t("about the app")} guide={{ page: "app-shell", anchor: "about-and-bug-reports" }} /></>)}
      <p class="set-quiet">{t("everything a bug report needs; nothing here is sent anywhere")}</p>
      <SettingGroup label={t("about the app")}>
        {facts.map((fact) => <SettingRow key={fact.id} label={fact.label} hint={<span class="about-value">{fact.value}</span>}>
          {fact.folder && <OpenFolder folder={fact.folder} />}
        </SettingRow>)}
        <SettingRow label={t("licences")} hint={t("what each model's licence lets you do")}>
          <button type="button" class="btn small text" onClick={onLicences}>{t("model licences…")}</button>
        </SettingRow>
      </SettingGroup>
    </>
  );
}
