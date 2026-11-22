// One animation being edited, as its editor holds it: the name, the knobs (the timing kept with
// it and the preview file's, remembered), the repeats by sheet frame, the runs, the seams waved
// through, the plan the server answers for all of it, and the undo history over them. What is not
// saved goes back to the list (`onDraft`) when another animation is opened. useFrameEdits is
// what the strip does to the frames it plays.

import { useEffect, useLayoutEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { useBanner } from "../../../ui/banner.js";
import { useReorder } from "../../../ui/reorder.js";
import { moved } from "../../../lib/collections.js";
import { useHistory, useUndoKeys } from "../../../lib/history.js";
import { useLatestAsk } from "../../../lib/hooks.js";
import * as api from "../api.js";
import { remember, remembered, useKnobs } from "../stage_hooks.js";
import { useLoopPlayer } from "./animate_play.js";
import { useRuns } from "./animate_runs.js";
import { FILE, FILE_KEY, baseOf, byPosition, isWhole, opened, payload, pickFile, runsAt, stripOrder } from "./animate_model.js";
import type { AnimKnobs, AnimRow, Draft, Plan, Repeats, Run, SheetState } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";

// What undo steps back to.
type Snapshot = { knobs: AnimKnobs; repeats: Repeats; runs: Run[]; fine: Set<string>; name: string; dirty: boolean };

export type AnimDraft = ReturnType<typeof useDraft>;

// Counts the editors made, so each new draft keeps an undo history of its own.
let drafted = 0;

type Current = () => { repeats: Repeats; runs: Run[] };

// The knobs and the plan the server answers for them, played in a loop; a change asks again with
// the repeats and runs as they are now, unless it hands its own.
function useDraftPlan(sheet: SheetState, first: Draft, current: Current) {
  const showBanner = useBanner();
  const [plan, setPlan] = useState<Plan | null>(null);
  const play = useLoopPlayer(plan);
  const latestAsk = useLatestAsk(); // a plan answered after a newer one was asked is dropped
  const knobs = useKnobs(
    // the remembered file knobs lay over the draft's: an AnimKnobs either way
    { ...first.knobs, ...remembered(FILE_KEY, FILE) } as AnimKnobs,
    async (next: AnimKnobs, reps: Repeats = current().repeats, rs: Run[] = current().runs) => {
      const isLatest = latestAsk();
      try {
        const base = baseOf(next, sheet.count);
        const answer = await api.animate.plan(payload(next, byPosition(reps, base), runsAt(rs, base)));
        if (!isLatest()) return;
        setPlan(answer);
        play.restart();
      } catch (error) {
        if (!isLatest()) return;
        setPlan(null);
        showBanner.error(error as Error);
      }
    },
    { initial: true },
  );
  return { plan, play, ...knobs };
}

type Live = { current: Snapshot | null };

// What is not saved goes back to the list as it changes (which holds it for the session, so a
// reload keeps it) and when the editor closes. A layout effect, so it is told before the paint:
// a reload right after an edit finds it held.
function useDraftKept(live: Live, onDraft: (draft: Draft) => void) {
  const tell = () => {
    const now = live.current!; // set on every render
    if (now.dirty) onDraft({ name: now.name, knobs: now.knobs, repeats: now.repeats, runs: now.runs, dirty: true });
  };
  const { knobs, repeats, runs, name, dirty } = live.current!;
  useLayoutEffect(tell, [knobs, repeats, runs, name, dirty]);
  useEffect(() => tell, []);
}

type Restorable = {
  setKnobs: (knobs: AnimKnobs) => void; setRepeats: (repeats: Repeats) => void; runs: { restore: (runs: Run[]) => void };
  setFine: (fine: Set<string>) => void; setDirty: (dirty: boolean) => void; notify: (knobs: AnimKnobs, repeats: Repeats, runs: Run[]) => void;
};

// Undo and redo through the snapshots: each puts the knobs, repeats, runs, seams and dirt back.
function useDraftUndo(history: ReturnType<typeof useHistory<Snapshot>>, before: () => Snapshot, to: Restorable) {
  const restore = (state: Snapshot) => {
    to.setKnobs(state.knobs);
    to.setRepeats(state.repeats);
    to.runs.restore(state.runs);
    to.setFine(state.fine);
    to.setDirty(state.dirty);
    to.notify(state.knobs, state.repeats, state.runs);
  };
  useUndoKeys(
    () => { const state = history.undo(before()); if (state) restore(state); },
    () => { const state = history.redo(before()); if (state) restore(state); },
    "animate",
  );
}

// `item` is the saved animation (null for a new one); `start` what to open with (a draft left
// unsaved, or a copy).
export function useDraft(sheet: SheetState, item: AnimRow | null, start: Draft | null, onDraft: (draft: Draft) => void) {
  const showBanner = useBanner();
  const [first] = useState(() => start || opened(item, sheet.count, sheet.sets));
  const [name, setName] = useState(first.name ?? (item ? item.name : ""));
  const [repeats, setRepeats] = useState<Repeats>(first.repeats);
  const [fine, setFine] = useState<Set<string>>(() => new Set());
  const [dirty, setDirty] = useState(!!start && !!start.dirty);
  const { plan, play, knobs, set: setKnob, setKnobs, notify } = useDraftPlan(sheet, first, () => ({ repeats, runs: runs.runs }));
  const base = baseOf(knobs, sheet.count);
  // Undo steps through the knobs, the frames, the repeats and the seams waved through: this
  // editor's own, never another new draft's.
  const live = useRef<Snapshot | null>(null);
  const [mount] = useState(() => (drafted += 1));
  const history = useHistory<Snapshot>(`${sheet.revision}:${item ? item.name : `new ${mount}`}`);
  const before = (): Snapshot => ({ ...live.current! }); // set on every render
  const changed = () => setDirty(true);
  const runs = useRuns(first.runs || [], base, (sorted, group) => {
    history.record(before(), group);
    changed();
    notify(knobs, repeats, sorted);
  }, (message) => showBanner.error(message));
  live.current = { knobs, repeats, runs: runs.runs, fine, name, dirty };
  useDraftKept(live, onDraft);
  const set = <N extends keyof AnimKnobs>(key: N, value: AnimKnobs[N]) => {
    if (live.current!.knobs[key] === value) return; // set on every render
    history.record(before(), key);
    if (key in FILE) remember(FILE_KEY, { ...pickFile(knobs), [key]: value });
    else changed();
    setKnob(key, value);
  };
  useDraftUndo(history, before, { setKnobs, setRepeats, runs, setFine, setDirty, notify });
  return {
    sheet, item, name, setName, repeats, setRepeats, plan, fine, setFine, dirty, setDirty, live,
    play, knobs, set, setKnobs, notify, base, runs, history, before, changed,
  };
}

// What the strip does to the frames the animation plays: in or out, how often each plays where it
// stands, and where it plays (dragged, sheet canvas O1: the sheet itself does not change).
export function useFrameEdits(d: AnimDraft) {
  const { knobs, base, runs, history, before, changed, repeats } = d;
  const showBanner = useBanner();
  const count = d.sheet.count;
  // The animation made of `now` (sheet frames, in the order they play).
  const reframe = (now: number[]) => {
    if (!now.length) { showBanner.error(t("an animation plays at least one frame")); return; }
    history.record(before());
    changed();
    const next = { ...knobs, frames: isWhole(now, count) ? [] : now };
    const sorted = runs.follow(now);
    d.setKnobs(next);
    d.notify(next, repeats, sorted);
  };
  const unique = new Set(base).size === base.length;
  const reorder = useReorder((from, to) => reframe(moved(base, from, to)), { count: base.length, axis: "x", disabled: !unique });
  return {
    reframe, reorder, unique,
    // A frame put in takes its place on the strip: after the animation's frames shown before it.
    toggle: (src: number) => {
      if (base.includes(src)) { reframe(base.filter((f) => f !== src)); return; }
      const strip = stripOrder(base, count);
      const shown = strip.slice(0, strip.indexOf(src)).filter((f) => base.includes(f));
      const at = shown.length ? base.indexOf(shown[shown.length - 1]) + 1 : 0;
      reframe([...base.slice(0, at), src, ...base.slice(at)]);
    },
    // The frames from `from` to `to` (sheet frames, as they play) taken out.
    takeOut: (from: number, to: number) => reframe(base.filter((f) => runs.at(f) < runs.at(from) || runs.at(f) > runs.at(to))),
    setCount: (src: number, times: number) => {
      const next = { ...repeats };
      if (times > 1) next[src] = times;
      else delete next[src];
      history.record(before());
      changed();
      d.setRepeats(next);
      d.notify(knobs, next);
    },
  };
}
