// One animation being edited, as its editor holds it: the name, the knobs (the timing kept with
// it and the preview file's, remembered), the repeats by sheet frame, the runs, the seams waved
// through, the plan the server answers for all of it, and the undo history over them. What is not
// saved goes back to the list (`onDraft`) when another animation is opened. useFrameEdits is
// what the strip does to the frames it plays.

import { useEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { useBanner } from "../../../ui/banner.js";
import { useReorder } from "../../../ui/reorder.js";
import { moved } from "../../../lib/collections.js";
import { useHistory, useUndoKeys } from "../../../lib/history.js";
import * as api from "../api.js";
import { remember, remembered, useKnobs } from "../stage_hooks.js";
import { useLoopPlayer } from "./animate_play.js";
import { useRuns } from "./animate_runs.js";
import { FILE, FILE_KEY, baseOf, byPosition, isWhole, opened, payload, pickFile, runsAt, stripOrder } from "./animate_model.js";
import type { AnimKnobs, AnimRow, Draft, Plan, Repeats, Run, SheetState } from "./animate_model.js";

// What undo steps back to.
type Snapshot = { knobs: AnimKnobs; repeats: Repeats; runs: Run[]; fine: Set<string>; name: string; dirty: boolean };

export type AnimDraft = ReturnType<typeof useDraft>;

// Counts the editors made, so each new draft keeps an undo history of its own.
let drafted = 0;

// `item` is the saved animation (null for a new one); `start` what to open with (a draft left
// unsaved, or a copy).
export function useDraft(sheet: SheetState, item: AnimRow | null, start: Draft | null, onDraft: (draft: Draft) => void) {
  const showBanner = useBanner();
  const [first] = useState(() => start || opened(item, sheet.count, sheet.sets));
  const [name, setName] = useState(first.name ?? (item ? item.name : ""));
  const [repeats, setRepeats] = useState<Repeats>(first.repeats);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [fine, setFine] = useState<Set<string>>(() => new Set());
  const [dirty, setDirty] = useState(!!start && !!start.dirty);
  const play = useLoopPlayer(plan);
  const { knobs, set: setKnob, setKnobs, notify } = useKnobs(
    { ...first.knobs, ...remembered(FILE_KEY, FILE) } as AnimKnobs,
    async (next: AnimKnobs, reps: Repeats = repeats, rs: Run[] = runs.runs) => {
      try {
        const base = baseOf(next, sheet.count);
        setPlan(await api.animate.plan(payload(next, byPosition(reps, base), runsAt(rs, base))));
        play.restart();
      } catch (error) {
        setPlan(null);
        showBanner.error(error as Error);
      }
    },
    { initial: true },
  );
  const base = baseOf(knobs, sheet.count);

  // Undo steps through the knobs, the frames, the repeats and the seams waved through: this
  // editor's own, never another new draft's.
  const live = useRef<Snapshot | null>(null);
  const [mount] = useState(() => (drafted += 1));
  const history = useHistory<Snapshot>(`${sheet.revision}:${item ? item.name : `new ${mount}`}`);
  const before = (): Snapshot => ({ ...live.current! });
  const changed = () => setDirty(true);
  const runs = useRuns(first.runs || [], base, (sorted, group) => {
    history.record(before(), group);
    changed();
    notify(knobs, repeats, sorted);
  }, (message) => showBanner.error(message));
  live.current = { knobs, repeats, runs: runs.runs, fine, name, dirty };
  useEffect(() => () => {
    const now = live.current!;
    if (now.dirty) onDraft({ name: now.name, knobs: now.knobs, repeats: now.repeats, runs: now.runs, dirty: true });
  }, []);

  const set = <N extends keyof AnimKnobs>(key: N, value: AnimKnobs[N]) => {
    if (live.current!.knobs[key] === value) return;
    history.record(before(), key);
    if (key in FILE) remember(FILE_KEY, { ...pickFile(knobs), [key]: value });
    else changed();
    setKnob(key, value);
  };
  const restore = (state: Snapshot) => {
    setKnobs(state.knobs);
    setRepeats(state.repeats);
    runs.restore(state.runs);
    setFine(state.fine);
    setDirty(state.dirty);
    notify(state.knobs, state.repeats, state.runs);
  };
  useUndoKeys(
    () => { const state = history.undo(before()); if (state) restore(state); },
    () => { const state = history.redo(before()); if (state) restore(state); },
    "animate",
  );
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
    if (!now.length) { showBanner.error("an animation plays at least one frame"); return; }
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
