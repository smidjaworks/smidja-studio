// What the effects side reads and does: its answer, read again whenever a take was made; writing,
// picking and making sounds, each followed by a fresh read; and whether a sound can be made now.

import { useRef, useState, useContext } from "../../../vendor/hooks.module.js";
import * as api from "../../../lib/api.js";
import { useAnswer } from "../../../lib/hooks.js";
import type { AnswerState } from "../../../lib/hooks.js";
import { tn } from "../../../lib/i18n.js";
import type { CheckState } from "../../../state/checks.js";
import { useJob } from "../../../state/progress.js";
import { JobContext } from "../../../state/progress_context.js";
import { isEffectWork, isInLine } from "../../../state/progress_model.js";
import type { RenderEntry } from "../../../state/progress_model.js";
import { useAction } from "../../../ui/action.js";
import { useBanner } from "../../../ui/banner.js";
import { useServerDown, useVoiceCheck } from "../notices.js";
import { failedOf, rowsAt, stampOf } from "../work.js";
import type { RowWork } from "../work.js";
import { MOST_WRITTEN, inParts, useWrites } from "../writes.js";
import type { Effect, EffectsAnswer, Typed } from "./model.js";
import type { ProcessingChange } from "./processing.js";
import { useProcessing } from "./use_processing.js";

type Sent = NonNullable<BodyOf<"writeSounds">["sounds"]>[number];
type Marks = BodyOf<"markSoundTakes">;
export type Change = { name?: string; description?: string; seconds?: number; processing?: ProcessingChange };
export type Changed = { effect: Effect; change: Change };
// What is wrong with making a sound now, though the server may answer: its model is not there, or it is too old.
export type Unready = NonNullable<Answer<"getSoundsReady">["error"]>;

export type Effects = {
  asked: AnswerState<EffectsAnswer>;
  // The job going on or next, the sounds on the render line, and the last job when it failed.
  making: RenderEntry | null;
  work: ReadonlyMap<string, RowWork>;
  failed: RenderEntry | null;
  // The voice server's check once it did not answer, else null.
  down: CheckState | null;
  unready: Unready | null;
  askReady: () => void;
  isAsking: boolean;
  write: (changes: Changed[]) => Promise<boolean>;
  // What is done to several, once made: the takes there are done anew at once, with a way back.
  process: (effects: Effect[], processing: ProcessingChange) => Promise<boolean>;
  add: (characterId: string | null, sound: Typed) => Promise<boolean>;
  remove: (effects: Effect[]) => Promise<boolean>;
  mark: (marks: Marks) => Promise<boolean>;
  // Takes of each; what an action starts from is written first, or what `changes` say of it.
  make: (effects: Effect[], takes: number, changes?: Changed[]) => Promise<boolean>;
  reload: () => void;
};

// The most sounds one job makes.
const MOST_MADE = 100;

// A sound changed sends what changed alone, a new one all it is; the type asks for a name of both.
const sentOf = ({ effect, change }: Changed, id: string | null): Sent => (id ? { id, ...change } as Sent
  : { character_id: effect.character_id, anim_type_id: effect.anim_type_id, name: effect.name, description: effect.draft, seconds: effect.seconds, ...change });

// Sounds sent by what they are: an action's is made the first time and changed after, also when the
// page has not read it yet.
function useSender() {
  const made = useRef(new Map<string, string>());
  const idOf = (effect: Effect): string | null => effect.sound_id ?? made.current.get(effect.id) ?? null;
  const send = async (changes: Changed[]): Promise<void> => {
    await inParts(changes, MOST_WRITTEN, async (part) => {
      const { sounds } = await api.soundEffects.write({ sounds: part.map((each) => sentOf(each, idOf(each.effect))) });
      part.forEach(({ effect }, at) => made.current.set(effect.id, sounds[at]));
    });
  };
  return { idOf, send, forget: (): void => made.current.clear() };
}

function useEffectWork() {
  const { line, renders } = useContext(JobContext);
  const all = (line?.entries ?? []).filter(isEffectWork);
  const going = all.filter(isInLine);
  return { making: going[0] ?? null, work: line ? rowsAt(going, line) : new Map<string, RowWork>(), failed: failedOf(all), stamp: stampOf(all, line), look: renders.look };
}

// Whether a sound can be made, asked as the side opens and again once the server is there or gone.
function useReady() {
  const [asks, setAsks] = useState(0);
  const isThere = useVoiceCheck()?.last?.ok ?? null;
  const [ready] = useAnswer(() => api.soundEffects.ready(), [asks, isThere]);
  return { unready: ready?.error ?? null, askReady: (): void => setAsks((count: number) => count + 1) };
}

export function useEffects(version: number, onChanged: () => void): Effects {
  const showBanner = useBanner();
  const { stamp, look, ...work } = useEffectWork();
  const [own, setOwn] = useState(0);
  const asked = useAnswer(() => api.soundEffects.list(), [version, stamp, own], { onErrorShown: showBanner.error });
  useJob("sound"); // the place is on screen, so a job that fails is said here and not kept for it
  const writes = useWrites();
  const asking = useAction();
  const { idOf, send, forget } = useSender();
  const reload = (): void => { setOwn((count: number) => count + 1); onChanged(); };
  const make: Effects["make"] = (effects, takes, changes = []) => asking.run(async () => {
    await writes.settled();
    const unwritten = effects.filter((effect) => !idOf(effect) && !changes.some((each) => each.effect === effect)).map((effect) => ({ effect, change: {} }));
    if (changes.length + unwritten.length) await send([...changes, ...unwritten]);
    await inParts(effects.flatMap((effect) => idOf(effect) ?? []), MOST_MADE, (sounds) => api.soundEffects.make({ sounds, takes }));
  }, { onDone: () => { look(); reload(); } });
  return {
    asked, ...work, ...useReady(), down: useServerDown(), isAsking: asking.busy, reload, make,
    write: (changes) => writes.write(() => send(changes), { onDone: reload }),
    process: useProcessing(writes, reload),
    add: (characterId, sound) => writes.write(() => api.soundEffects.write({ sounds: [{ character_id: characterId, ...sound }] }), { onDone: reload }),
    remove: (effects) => writes.write(() => inParts(effects.flatMap((effect) => idOf(effect) ?? []), MOST_WRITTEN, (remove) => api.soundEffects.write({ remove })),
      { say: tn(effects.length, "removed {n} sound", "removed {n} sounds"), onDone: () => { forget(); reload(); } }),
    mark: (marks) => writes.write(() => api.soundEffects.mark(marks), { onDone: reload }),
  };
}
