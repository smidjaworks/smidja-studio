// What the voices place reads and does: its answer, read again whenever a take was made; writing,
// picking and recording lines, each followed by a fresh read; and whether the voice server is there.

import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import type { AnswerState } from "../../lib/hooks.js";
import { t, tn } from "../../lib/i18n.js";
import { useChecks } from "../../state/checks.js";
import type { CheckState } from "../../state/checks.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { useVoiceWork } from "./live.js";
import type { VoiceWork } from "./live.js";
import type { Place, Typed } from "./model.js";

type LineChange = BodyOf<"writeVoiceLines">["lines"];
type Marks = BodyOf<"markVoiceTakes">;
// Lines by id; `states` is for asking by character, which the place never does.
export type Recording = { lines: string[]; takes: number };

export type Voices = {
  asked: AnswerState<Place>;
  work: VoiceWork;
  // The voice server's check once it did not answer, else null.
  down: CheckState | null;
  busy: boolean;
  write: (lines: NonNullable<LineChange>) => Promise<boolean>;
  // New named lines for a character.
  add: (characterId: string, lines: Typed[]) => Promise<boolean>;
  remove: (ids: string[]) => Promise<boolean>;
  mark: (marks: Marks) => Promise<boolean>;
  record: (what: Recording) => Promise<boolean>;
  takeBack: (characterId: string) => Promise<boolean>;
  reload: () => void;
};

// The voice server, once it was asked and did not answer.
export function useServerDown(): CheckState | null {
  const check = useChecks().checks.find((each) => each.id === "voice_server");
  return check?.last && !check.last.ok ? check : null;
}

// `version` changes when something else of the game did (a dialog written in the story).
export function useVoices(version: number, onChanged: () => void): Voices {
  const showBanner = useBanner();
  const work = useVoiceWork();
  const [own, setOwn] = useState(0);
  const asked = useAnswer(() => api.voices.place(), [version, work.stamp, own], { onErrorShown: showBanner.error });
  const { busy, run } = useAction();
  const reload = (): void => { setOwn((count: number) => count + 1); onChanged(); };
  const record = (what: Recording): Promise<boolean> => run(() => api.voices.record({ ...what, states: [] }), { onDone: ({ left_out: left }) => {
    work.look();
    if (left.length) showBanner.warn(tn(left.length, "{n} line was left out: nobody can say it yet", "{n} lines were left out: nobody can say them yet"));
  } });
  const write = (lines: NonNullable<LineChange>): Promise<boolean> => run(() => api.voices.write({ lines }), { onDone: reload });
  return {
    asked, work, busy, down: useServerDown(), reload, record,
    write, add: (characterId, lines) => write(lines.map((line) => ({ character_id: characterId, ...line }))),
    remove: (ids) => run(() => api.voices.write({ remove: ids }), { say: tn(ids.length, "removed {n} line", "removed {n} lines"), onDone: reload }),
    mark: (marks) => run(() => api.voices.mark(marks), { onDone: reload }),
    takeBack: (characterId) => run(() => api.voices.takeBack({ character_id: characterId }), { say: t("the voice before is back"), onDone: reload }),
  };
}
