// What the page says about ComfyUI: a mark in the title bar with a dot that is green while it
// answers and red while it does not, and a notice (ServiceNotice) in every step that renders, shown only while it does not.
// Both read the one check (state/comfy.tsx), and both can ask again at once.

import type { JSX } from "preact";
import { MenuButton } from "../ui/menus.js";
import { IconChevronDown, IconRefresh } from "../ui/icons.js";
import { ServiceNotice } from "../ui/service_notice.js";
import { downWord, isKeyTrouble, useComfyHealth } from "../state/comfy.js";
import { openSettings } from "../lib/settings_link.js";
import { t, tx } from "../lib/i18n.js";

// The title bar's mark: a dot and the name, quiet while ComfyUI answers and red ("offline") while
// it does not ("key refused" or "needs a key" for a hosted one that would not take the key). It opens a menu that says where ComfyUI is and why it fails, and offers to check
// again or change the host, so the bar never grows a button when the state flips. `onSettings`
// opens the settings where the host is changed.
type ComfyStatusProps = { onSettings?: (() => void) | null };

export function ComfyStatus({ onSettings }: ComfyStatusProps): JSX.Element {
  const { ok, host, version, error, code, checking, recheck } = useComfyHealth();
  const state = ok === null ? "unknown" : ok ? "up" : "down";
  const where = ok === null ? t("checking {host}…", { host: host || "ComfyUI" })
    : ok ? t("running at {host}", { host }) + (version ? ` · ${version}` : "")
    : error || t("not reachable at {host}", { host });
  const items: MenuItem[] = [
    { id: "check", label: checking ? t("checking…") : t("check again"), desc: where, disabled: checking },
    ...(onSettings ? [{ id: "host", label: t("change host…"), desc: t("in settings") }] : []),
  ];
  const mark = <><span class="cdot"></span>
    <span class="comfy-status-label">ComfyUI</span>
    {ok === false && <><span class="comfy-status-off">{downWord(code, t("offline"))}</span>
      <IconChevronDown size="sm" /></>}</>;
  return <MenuButton className={"comfy-status " + state + (checking ? " checking" : "")}
    icon={mark} title={`ComfyUI ${where}`} items={items}
    label={ok === null ? t("ComfyUI: checking") : ok ? t("ComfyUI: running") : isKeyTrouble(code) ? `ComfyUI: ${downWord(code, "")}` : t("ComfyUI: not reachable")}
    onPick={(id) => (id === "host" && onSettings ? onSettings() : recheck())} />;
}

// The notice a step that renders shows while ComfyUI does not answer (or would not take the key);
// nothing otherwise. `what` is the work that waits ("rendering", "describing"). `compact` is the
// one-line form, without buttons, for a dialog whose render is off meanwhile.
type ComfyNoticeProps = { what?: string; compact?: boolean };

export function ComfyNotice({ what = t("rendering"), compact = false }: ComfyNoticeProps): JSX.Element | null {
  const { ok, host, code } = useComfyHealth();
  if (ok !== false) return null;
  const isKey = isKeyTrouble(code);
  const where = { host: <span class="mono">{host}</span>, what };
  return <ServiceNotice state={isKey ? "key" : "down"} compact={compact} className="comfy"
    actions={compact ? null : <ComfyNoticeActions isKey={isKey} />}>
    {isKey ? tx("ComfyUI at {host} would not take the API key, so {what} waits until a working one is stored.", where)
      : tx("ComfyUI is not reachable at {host}, so {what} waits until it answers.", where)}
  </ServiceNotice>;
}

// Settings › ComfyUI, where the host and the key are; and, while it is only not reachable, asking again.
function ComfyNoticeActions({ isKey }: { isKey: boolean }): JSX.Element {
  const { checking, recheck } = useComfyHealth();
  return <>
    <button type="button" class={"btn small " + (isKey ? "tonal" : "text")} onClick={() => openSettings("comfyui")}>{t("ComfyUI settings…")}</button>
    {!isKey && <button type="button" class="btn tonal small" disabled={checking} onClick={recheck}>
      <IconRefresh size="md" /> {checking ? t("checking…") : t("check again")}</button>}
  </>;
}
