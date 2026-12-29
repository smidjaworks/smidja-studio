// What is done to several sounds at once (./processing.ts), said as it ends with a way back. The
// server has done the takes anew by the time it answers.

import * as api from "../../../lib/api.js";
import { t } from "../../../lib/i18n.js";
import { useBanner } from "../../../ui/banner.js";
import { MOST_WRITTEN, inParts } from "../writes.js";
import type { useWrites } from "../writes.js";
import type { Effect } from "./model.js";
import { changingText, redoneText } from "./processing.js";
import type { ProcessingChange } from "./processing.js";

type Written = Answer<"writeSounds">;
type Sent = NonNullable<BodyOf<"writeSounds">["sounds"]>;
type Change = Written["before"][number];

// The type asks for a name of every sound sent, a change needs its id alone.
const send = (changes: Change[]): Promise<Written[]> => inParts(changes, MOST_WRITTEN, (sounds) => api.soundEffects.write({ sounds: sounds as Sent }));

export function useProcessing({ write }: ReturnType<typeof useWrites>, reload: () => void) {
  const showBanner = useBanner();
  const undo = (before: Change[]): void => { void write(() => send(before), { onDone: reload }); };
  return (effects: Effect[], processing: ProcessingChange): Promise<boolean> => {
    const onDone = (answers: Written[]): void => {
      reload();
      const before = answers.flatMap((answer) => answer.before);
      const redone = new Set(answers.flatMap((answer) => answer.processed));
      const count = effects.filter((effect) => effect.takes.some((take) => redone.has(take.id))).length;
      if (before.length) showBanner.done(redoneText(count, processing), { action: { label: t("undo"), onClick: () => undo(before) } });
    };
    return write(() => send(effects.flatMap(({ sound_id: id }) => (id ? [{ id, processing }] : []))), { pending: changingText(effects.length, processing), onDone });
  };
}
