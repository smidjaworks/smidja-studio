// What the voices side reads and does: its answer, read again whenever a take was made; writing,
// picking and recording lines, each followed by a fresh read; and whether the voice server is there.

import { useRef, useState } from "../../../vendor/hooks.module.js";
import * as api from "../../../lib/api.js";
import { useAnswer } from "../../../lib/hooks.js";
import type { AnswerState } from "../../../lib/hooks.js";
import { t, tn } from "../../../lib/i18n.js";
import { useChecks } from "../../../state/checks.js";
import type { CheckState } from "../../../state/checks.js";
import { useJob } from "../../../state/progress.js";
import { useAction } from "../../../ui/action.js";
import { useBanner } from "../../../ui/banner.js";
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
  // Something is being written, and lines are being put in line.
  busy: boolean;
  isAsking: boolean;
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

// The most lines one request writes, and records.
const MOST_WRITTEN = 100;
const MOST_RECORDED = 400;

// `ask` for so many of `all` at a time, in their order.
async function inParts<T, Answer>(all: ReadonlyArray<T>, most: number, ask: (part: T[]) => Promise<Answer>): Promise<Answer[]> {
  const answers: Answer[] = [];
  for (let at = 0; at < all.length; at += most) answers.push(await ask(all.slice(at, at + most)));
  return answers;
}

// Writes, each after the one before: a field left on the way to a button is written, then what the
// button does, and neither is dropped because the other still runs.
function useWrites() {
  const { busy, run } = useAction();
  const last = useRef<Promise<unknown>>(Promise.resolve());
  const write: typeof run = (task, options) => {
    const turn = last.current.then(() => run(task, options));
    last.current = turn;
    return turn;
  };
  return { busy, write, settled: (): Promise<unknown> => last.current };
}

// `version` changes when something else of the game did (a dialog written in the story).
export function useVoices(version: number, onChanged: () => void): Voices {
  const showBanner = useBanner();
  const work = useVoiceWork();
  const [own, setOwn] = useState(0);
  const asked = useAnswer(() => api.voices.place(), [version, work.stamp, own], { onErrorShown: showBanner.error });
  // Says the place is on screen, so a job that fails is said here and not kept for it.
  useJob("sound");
  const writes = useWrites();
  const asking = useAction();
  const reload = (): void => { setOwn((count: number) => count + 1); onChanged(); };
  // Recorded as they are once what is being written is.
  const record = ({ lines, takes }: Recording): Promise<boolean> => asking.run(() => writes.settled().then(() => inParts(lines, MOST_RECORDED, (part) => api.voices.record({ lines: part, takes, states: [] }))), { onDone: (answers) => {
    work.look();
    const left = answers.flatMap((answer) => answer.left_out).length;
    if (left) showBanner.warn(tn(left, "{n} line was left out: nobody can say it yet", "{n} lines were left out: nobody can say them yet"));
  } });
  const write = (lines: NonNullable<LineChange>): Promise<boolean> => writes.write(() => inParts(lines, MOST_WRITTEN, (part) => api.voices.write({ lines: part })), { onDone: reload });
  return {
    asked, work, busy: writes.busy, isAsking: asking.busy, down: useServerDown(), reload, record,
    write, add: (characterId, lines) => write(lines.map((line) => ({ character_id: characterId, ...line }))),
    remove: (ids) => writes.write(() => inParts(ids, MOST_WRITTEN, (part) => api.voices.write({ remove: part })), { say: tn(ids.length, "removed {n} line", "removed {n} lines"), onDone: reload }),
    mark: (marks) => writes.write(() => api.voices.mark(marks), { onDone: reload }),
    takeBack: (characterId) => writes.write(() => api.voices.takeBack({ character_id: characterId }), { say: t("the voice before is back"), onDone: reload }),
  };
}
