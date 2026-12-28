// What stands over the lines, or in their place: the voice server not answering, with the ways to
// have it back; a job that failed; and a game nobody speaks in yet.

import type { JSX } from "preact";
import * as api from "../../../lib/api.js";
import { t } from "../../../lib/i18n.js";
import { usePref } from "../../../lib/prefs.js";
import { placeHref } from "../../../lib/route.js";
import { openSettings } from "../../../lib/settings_link.js";
import { useChecks } from "../../../state/checks.js";
import type { CheckState } from "../../../state/checks.js";
import { whyFailed } from "../../../state/progress_model.js";
import type { RenderEntry } from "../../../state/progress_model.js";
import { useAction } from "../../../ui/action.js";
import { EmptyState } from "../../../ui/empty.js";
import { IconMic } from "../../../ui/icons.js";
import { MenuButton } from "../../../ui/menus.js";
import { ServiceNotice } from "../../../ui/service_notice.js";
import type { CastRow } from "./model.js";

export function ServerNotice({ check }: { check: CheckState }): JSX.Element {
  const { asking, runNow } = useChecks();
  const { busy, run } = useAction();
  const isAsking = busy || asking.has(check.id);
  const start = (): void => { void run(() => api.voiceServer.start(), { pending: t("starting the voice server…"), onDone: () => { void runNow(check.id); } }); };
  return (
    <ServiceNotice state="down" actions={<>
      <button type="button" class="btn text small" onClick={() => openSettings("voice_server")}>{t("voice settings…")}</button>
      <button type="button" class="btn text small" disabled={isAsking} onClick={() => { void runNow(check.id); }}>{t("check again")}</button>
      <button type="button" class="btn tonal small" disabled={isAsking} aria-busy={busy} onClick={start}>{t("start it")}</button></>}>
      {t("The voice server is not reachable, so recording waits. You can still write, direct and pick.")}</ServiceNotice>
  );
}

// The last recording or casting, when it failed: why, until it is dismissed or something is asked again.
export function FailedNotice({ entry }: { entry: RenderEntry }): JSX.Element | null {
  const [dismissed, setDismissed] = usePref("voices.failure_seen", "");
  if (dismissed === entry.id) return null;
  return (
    <ServiceNotice state="down" title={entry.kind === "cast" ? t("Making voices failed:") : t("Recording failed:")} actions={<>
      <button type="button" class="btn text small" onClick={() => { location.hash = placeHref("jobs", { job: entry.id }); }}>{t("jobs →")}</button>
      <button type="button" class="btn text small" onClick={() => setDismissed(entry.id)}>{t("dismiss")}</button></>}>{whyFailed(entry)}</ServiceNotice>
  );
}

type NobodyProps = { cast: CastRow[]; onCast: (characterId: string) => void; onStory: (() => void) | null; onCatalog: (() => void) | null };

export function NobodySpeaks({ cast, onCast, onStory, onCatalog }: NobodyProps): JSX.Element {
  const people = cast.map(({ character_id: id, name }) => ({ id, label: name }));
  const action = people.length
    ? <div class="row gap-8"><MenuButton label={t("cast a character")} caret look="btn filled" items={people} onPick={onCast} />
      {onStory && <button type="button" class="btn tonal" onClick={onStory}>{t("write a dialog →")}</button>}</div>
    : onCatalog && <button type="button" class="btn filled" onClick={onCatalog}>{t("make a character →")}</button>;
  return (
    <EmptyState icon={IconMic} title={t("nobody speaks yet")} action={action}>{people.length
      ? t("Give a character a voice, then its lines: those of the story's dialogs are here as soon as they are written, and what it says outside one (a cry, a greeting) is added here.")
      : t("A voice belongs to a character. Make one in the catalog first.")}</EmptyState>
  );
}
