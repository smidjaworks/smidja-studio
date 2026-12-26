// What a step that renders says about ComfyUI: a notice (ServiceNotice), shown only while it does
// not answer (or would not take the key), that can ask again at once. It reads the one check
// (state/comfy.tsx) the status bar's panel reads too (app/status_feeds.ts). Work that goes to another
// saved ComfyUI than the one in use is judged by that one, and the notice names it.

import type { ComponentChildren, JSX } from "preact";
import { IconRefresh } from "../ui/icons.js";
import { ServiceNotice } from "../ui/service_notice.js";
import { isKeyTrouble, useComfyHealth } from "../state/comfy.js";
import type { ComfyHealth } from "../state/comfy.js";
import type { ComfyTarget } from "../state/comfy_hosts.js";
import { openSettings } from "../lib/settings_link.js";
import { t, tx } from "../lib/i18n.js";

// The notice a step that renders shows while ComfyUI does not answer (or would not take the key);
// nothing otherwise. `what` is the work that waits ("rendering", "describing"). `compact` is the
// one-line form, without buttons, for a dialog whose render is off meanwhile. `pipeline` or `host`
// says where the work goes; `elsewhere` is a button more, a way round it.
type ComfyNoticeProps = ComfyTarget & { what?: string; compact?: boolean; elsewhere?: { label: string; onClick: () => void } | null };

export function ComfyNotice({ what = t("rendering"), compact = false, elsewhere = null, pipeline, host }: ComfyNoticeProps): JSX.Element | null {
  const health = useComfyHealth({ pipeline, host });
  if (health.ok !== false) return null;
  const isKey = isKeyTrouble(health.code);
  return <ServiceNotice state={isKey ? "key" : "down"} compact={compact} className="comfy"
    actions={compact ? null : <>
      <ComfyNoticeActions health={health} isKey={isKey} isQuiet={!!elsewhere} />
      {elsewhere && <button type="button" class="btn tonal small" onClick={elsewhere.onClick}>{elsewhere.label}</button>}
    </>}>
    {noticeWords(health, isKey, what)}
  </ServiceNotice>;
}

function noticeWords({ host, name }: ComfyHealth, isKey: boolean, what: string): ComponentChildren {
  const where = { host: <span class="mono">{host}</span>, what, name: name ?? "" };
  if (name) {
    return isKey ? tx("{name} at {host} would not take the API key, so {what} waits until a working one is stored.", where)
      : tx("{name} is not reachable at {host}, so {what} waits until it answers.", where);
  }
  return isKey ? tx("ComfyUI at {host} would not take the API key, so {what} waits until a working one is stored.", where)
    : tx("ComfyUI is not reachable at {host}, so {what} waits until it answers.", where);
}

type ActionsProps = { health: ComfyHealth; isKey: boolean; isQuiet: boolean };

// Settings › ComfyUI, where the host and the key are; and, while it is only not reachable, asking
// again. `isQuiet` leaves the lit button to a third one.
function ComfyNoticeActions({ health, isKey, isQuiet }: ActionsProps): JSX.Element {
  const { checking, recheck } = health;
  return <>
    <button type="button" class={"btn small " + (isKey && !isQuiet ? "tonal" : "text")} onClick={() => openSettings("comfyui")}>{t("ComfyUI settings…")}</button>
    {!isKey && <button type="button" class={"btn small " + (isQuiet ? "text" : "tonal")} disabled={checking} onClick={recheck}>
      <IconRefresh size="md" /> {checking ? t("checking…") : t("check again")}</button>}
  </>;
}
