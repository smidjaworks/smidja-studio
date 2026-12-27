// Settings › voice server (voices canvas 2026-12-27; ADR 0014): smidja-voice, which makes the
// characters' voices on this computer. Its check says whether it answers (state/checks.tsx); while
// it does not, *start it* runs the copy in the folder below.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { checkReason, useChecks } from "../../state/checks.js";
import type { CheckState } from "../../state/checks.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { Status } from "./controls.js";
import type { Test } from "./services.js";
import { RowGroup, SectionHead, rowsOf } from "./section_parts.js";
import type { PageProps } from "./section_parts.js";

export const VOICE_SERVER = "voice_server";

const testOf = (check: CheckState | undefined, isAsking: boolean): Test => {
  if (isAsking) return { status: "testing" };
  return { status: !check?.last ? "idle" : check.last.ok ? "ok" : "err" };
};

export function VoicePage({ state, section }: PageProps): JSX.Element {
  const showBanner = useBanner();
  const { checks, asking, runNow } = useChecks();
  const { busy, problem, run } = useAction({ inline: true });
  const check = checks.find((each) => each.id === VOICE_SERVER);
  const isAsking = asking.has(VOICE_SERVER);
  const isDown = !!check?.last && !check.last.ok;
  const askAgain = (): void => { runNow(VOICE_SERVER).catch((error) => showBanner.error(error)); };
  // What the start found is the check's to say, so it is asked once the server answers.
  const start = (): void => { run(() => api.voiceServer.start(), { onDone: askAgain }); };
  const tools = (
    <>
      <Status pill test={testOf(check, isAsking || busy)} ok="" testing={busy ? t("starting…") : t("asking…")} err={t("no answer")} />
      <button type="button" class="btn small tonal" disabled={isAsking || busy} onClick={askAgain}>{t("check now")}</button>
      {!check?.last?.ok && <button type="button" class="btn small tonal" disabled={isAsking || busy} aria-busy={busy}
        title={t("runs the copy in the folder below, until the workbench quits")} onClick={start}>{busy ? t("starting…") : t("start it")}</button>}
    </>
  );
  const why = problem || (isDown && !isAsking ? checkReason(check) : null);
  return (
    <>
      <SectionHead section={section} tools={tools} />
      {why && <p class="set-problem" role="alert">{why}</p>}
      <RowGroup state={state} label={t("voice server")} rows={rowsOf(state, section.id)} />
      <p class="set-quiet">{t("smidja-voice is a program of its own: it makes voices from a description on your graphics card, and nothing you write leaves this computer. Set it up once, then give its folder here.")}</p>
    </>
  );
}
