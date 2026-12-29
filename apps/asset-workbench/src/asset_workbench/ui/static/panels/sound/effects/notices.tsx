// What stands over the sounds: why none can be made now (the voice server is not there, its effects
// model is not, or it is too old), a job that failed; and in their place, a game with none.

import type { JSX } from "preact";
import { errorText, t, tx } from "../../../lib/i18n.js";
import { useCopy } from "../../../shared/use_copy.js";
import { EmptyState } from "../../../ui/empty.js";
import { IconAudio } from "../../../ui/icons.js";
import { ServiceNotice } from "../../../ui/service_notice.js";
import { FailedNotice, ServerNotice } from "../notices.js";
import type { Effects, Unready } from "./use_effects.js";

const FETCH = "smidja-voice fetch --effects";

// The server answers and cannot make sounds. When it is not there at all, its check says so.
function UnreadyNotice({ why, onAgain }: { why: Unready; onAgain: () => void }): JSX.Element {
  const copy = useCopy();
  const again = <button type="button" class="btn tonal small" onClick={onAgain}>{t("check again")}</button>;
  if (why.code !== "sound.model_missing") return <ServiceNotice state="down" actions={again}>{errorText(why)}</ServiceNotice>;
  return (
    <ServiceNotice state="down" actions={<><button type="button" class="btn text small" onClick={() => { void copy(FETCH); }}>{t("copy command")}</button>{again}</>}>
      {tx("The sound effects model is not on this computer yet, 11 GB. In the smidja-voice folder run {command}. You can still write and pick.", { command: <span class="mono">{FETCH}</span> })}</ServiceNotice>
  );
}

export function EffectsNotices({ effects }: { effects: Effects }): JSX.Element | null {
  const { down, unready, failed, askReady } = effects;
  if (down) return <ServerNotice check={down}>{t("The voice server is not reachable, so making sounds waits, and so does changing how loud they are. You can still write and pick.")}</ServerNotice>;
  return unready ? <UnreadyNotice why={unready} onAgain={askReady} /> : failed && <FailedNotice entry={failed} />;
}

export function NoEffects({ onAdd, onCatalog }: { onAdd: () => void; onCatalog: (() => void) | null }): JSX.Element {
  return (
    <EmptyState icon={IconAudio} title={t("no sound effects yet")} action={<div class="row gap-8"><button type="button" class="btn filled" onClick={onAdd}>{t("add a sound")}</button>
      {onCatalog && <button type="button" class="btn tonal" onClick={onCatalog}>{t("open the catalog →")}</button>}</div>}>
      {t("Say what is heard, a door, a step, a blow, and hear a few takes of it. The actions of your characters are listed here once the catalog has some.")}</EmptyState>
  );
}
