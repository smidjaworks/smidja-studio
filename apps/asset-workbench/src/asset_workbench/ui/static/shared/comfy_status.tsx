// What a step that renders says about ComfyUI: a notice (ServiceNotice), shown only while it does
// not answer (or would not take the key), that can ask again at once. It reads the one check
// (state/comfy.tsx) the title bar's status panel reads too (app/status_feeds.ts).

import type { JSX } from "preact";
import { IconRefresh } from "../ui/icons.js";
import { ServiceNotice } from "../ui/service_notice.js";
import { isKeyTrouble, useComfyHealth } from "../state/comfy.js";
import { openSettings } from "../lib/settings_link.js";
import { t, tx } from "../lib/i18n.js";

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
