// What stands over the lines or the sounds: the voice server not answering, with the ways to have it
// back, and a job that failed.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { usePref } from "../../lib/prefs.js";
import { placeHref } from "../../lib/route.js";
import { openSettings } from "../../lib/settings_link.js";
import { useChecks } from "../../state/checks.js";
import type { CheckState } from "../../state/checks.js";
import { whyFailed } from "../../state/progress_model.js";
import type { RenderEntry } from "../../state/progress_model.js";
import { useAction } from "../../ui/action.js";
import { ServiceNotice } from "../../ui/service_notice.js";

// The voice server's check, and it again once the server was asked and did not answer.
export const useVoiceCheck = (): CheckState | null => useChecks().checks.find((each) => each.id === "voice_server") ?? null;
export function useServerDown(): CheckState | null {
  const check = useVoiceCheck();
  return check?.last && !check.last.ok ? check : null;
}

export function ServerNotice({ check, children }: { check: CheckState; children: string }): JSX.Element {
  const { asking, runNow } = useChecks();
  const { busy, run } = useAction();
  const isAsking = busy || asking.has(check.id);
  const start = (): void => { void run(() => api.voiceServer.start(), { pending: t("starting the voice server…"), onDone: () => { void runNow(check.id); } }); };
  return (
    <ServiceNotice state="down" actions={<>
      <button type="button" class="btn text small" onClick={() => openSettings("voice_server")}>{t("voice settings…")}</button>
      <button type="button" class="btn text small" disabled={isAsking} onClick={() => { void runNow(check.id); }}>{t("check again")}</button>
      <button type="button" class="btn tonal small" disabled={isAsking} aria-busy={busy} onClick={start}>{t("start it")}</button></>}>
      {children}</ServiceNotice>
  );
}

const FAILED_WORDS: Record<string, () => string> = { cast: () => t("Making voices failed:"), record: () => t("Recording failed:"), effect: () => t("Making sounds failed:") };

// The last job of a side, when it failed: why, until it is dismissed or something is asked again.
export function FailedNotice({ entry }: { entry: RenderEntry }): JSX.Element | null {
  const [dismissed, setDismissed] = usePref(entry.kind === "effect" ? "effects.failure_seen" : "voices.failure_seen", "");
  if (dismissed === entry.id) return null;
  return (
    <ServiceNotice state="down" title={FAILED_WORDS[entry.kind]?.()} actions={<>
      <button type="button" class="btn text small" onClick={() => { location.hash = placeHref("jobs", { job: entry.id }); }}>{t("jobs →")}</button>
      <button type="button" class="btn text small" onClick={() => setDismissed(entry.id)}>{t("dismiss")}</button></>}>{whyFailed(entry)}</ServiceNotice>
  );
}
