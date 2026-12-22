// The pick page's knobs (pick.tsx): they arrive with the frames and make the suggestions again as
// they turn. The knobs last turned (the host may remember them) win over the server's, which start
// on the defaults for a set opened afresh.
//
// `within`, the frames a set number is picked from, belongs to the open set and is never
// remembered for the next one: the server's stage holds it, null while it is the server's to find.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "./api.js";
import { useBanner } from "../../ui/banner.js";
import { clamp } from "../../lib/format.js";
import { useLatestAsk } from "../../lib/hooks.js";
import { remember, remembered, useKnobs } from "./stage_hooks.js";
import { EMPTY_KNOBS, MOST_PICKS, heldSelection, movementIn, startingCounts } from "./pick_model.js";
import type { MovementId, PickAnswer, PickKnobs } from "./pick_model.js";

type Range = [number, number];
type PickKnobsAsk = {
  selectionKey: string;
  setName: string;
  // The pick stage's, so a regroup asked as another set opens is refused, not run on that set.
  revision: string;
  // The set was just decoded with "start the pick with: every frame" (shared/clip_pick.ts).
  isEvery: boolean;
  onAnswer: (answer: PickAnswer) => void;
  hold: (set: Set<number>) => void;
  follow: () => void;
};

const ask = (knobs: PickKnobs, within: Range | null, revision: string): Promise<PickAnswer> =>
  api.pick.group({ ...knobs, count: clamp(knobs.count, 1, MOST_PICKS), within, revision });

// What a set opens on: a number of frames until "what differs" is chosen, as many as the movement
// its name says was last given, or the movement last chosen. The clip lane picks with these too.
export function openingKnobs(held: PickKnobs, setName: string): { knobs: PickKnobs; movement: MovementId } {
  const last = remembered<{ id: MovementId }>("pick.movement", { id: "walk" }).id;
  const movement = movementIn(setName) ?? last;
  const counts = remembered("pick.counts", startingCounts());
  return { movement, knobs: { ...remembered<PickKnobs>("pick.knobs", { ...held, by: "count" }), ...counts[movement] } };
}

export function usePickKnobs({ selectionKey, setName, revision, isEvery, onAnswer, hold, follow }: PickKnobsAsk) {
  const showBanner = useBanner();
  const [isReading, setReading] = useState(true);
  const [movement, setMovementNow] = useState<MovementId>("walk");
  const [within, setWithinNow] = useState<Range | null>(null);
  const range = useRef<Range | null>(null); // `within` as the next ask sends it
  const latestAsk = useLatestAsk(); // a regroup answered after a newer one was asked is dropped
  // The page gone (another set open), what a knob or a drag still had to ask is dropped.
  const isGone = useRef(false);
  useEffect(() => () => { isGone.current = true; }, []);
  const knobs = useKnobs<PickKnobs>(EMPTY_KNOBS, async (next) => {
    if (isGone.current) return;
    const isLatest = latestAsk();
    try {
      const answer = await ask(next, range.current, revision);
      if (isLatest()) onAnswer(answer);
    } catch (error) {
      if (isLatest()) showBanner.error(error as Error); // what an api call throws
    }
  }, { key: "pick.knobs" });
  const keepWithin = (next: Range | null) => { range.current = next; setWithinNow(next); };

  const open = async () => {
    const data = await api.pick.frames();
    const { within: given, ...held } = data.knobs;
    const opening = openingKnobs(held, setName);
    keepWithin((given as Range | null | undefined) ?? null); // two frames or null, by the schema
    setMovementNow(opening.movement);
    knobs.setKnobs(opening.knobs);
    const isHeld = JSON.stringify(opening.knobs) === JSON.stringify(held);
    // Refused (a knob remembered from an older version), the frames still show, as the server has them.
    const answer = isHeld ? data : await ask(opening.knobs, range.current, revision).catch((error) => { showBanner.error(error); return data; });
    onAnswer(answer);
    const kept = heldSelection(selectionKey, answer.frames.length);
    if (kept) hold(kept);
    else if (isEvery) hold(new Set(answer.frames.map((frame) => frame.index)));
  };
  useEffect(() => {
    open().catch((error) => { if (!isGone.current) showBanner.error(error); }).finally(() => setReading(false));
  }, []);

  // A change to what is asked for: the picks follow it, whatever was picked by hand before (an
  // undo step brings that back).
  const turnTo = (next: PickKnobs) => {
    follow();
    knobs.setKnobs(next);
    remember("pick.knobs", next);
    knobs.notify(next);
  };
  const turn = (change: Partial<PickKnobs>) => {
    const next = { ...knobs.knobs, ...change };
    // Looping or not asks for another stretch, so a range set for the other goes.
    if (change.loop !== undefined) keepWithin(null);
    if (next.count >= 1) remember("pick.counts", { ...remembered("pick.counts", startingCounts()), [movement]: { count: next.count, loop: next.loop } });
    turnTo(next);
  };
  const setMovement = (id: MovementId) => {
    const counts = remembered("pick.counts", startingCounts())[id];
    if (counts.loop !== knobs.knobs.loop) keepWithin(null);
    setMovementNow(id);
    remember("pick.movement", { id });
    turnTo({ ...knobs.knobs, ...counts });
  };
  const setWithin = (next: Range | null) => { keepWithin(next); turnTo(knobs.knobs); };
  return { knobs, isReading, counting: { movement, setMovement, within, setWithin, turn } };
}
