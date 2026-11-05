// An animation's runs as its editor holds them (sheet grid + section loops canvas, L3): the runs
// themselves (by sheet frame, in the order they play), the frames being picked for a new one,
// the run chosen, and the runs field while it is being typed. Every change goes through `commit`,
// which the editor hands in: it records the undo step, marks the draft unsaved and asks for the
// plan again.

import { useState } from "../../../vendor/hooks.module.js";
import { inOrder, parseRuns, runLabel, runsText } from "./animate_model.js";
import type { Picking, Run } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";

type Commit = (runs: Run[], group: string | null) => void;
type Change = { group?: string | null; keepDraft?: boolean };

export type Runs = ReturnType<typeof useRuns>;

export function useRuns(start: Run[], base: number[], commit: Commit, refuse: (message: string) => void) {
  const core = useRunsState(start, base, commit, refuse);
  return { ...core, ...runEdits(core) };
}

type Core = ReturnType<typeof useRunsState>;

// The runs' state, and the changes every edit is made of.
function useRunsState(start: Run[], base: number[], commit: Commit, refuse: (message: string) => void) {
  const [runs, setRuns] = useState<Run[]>(start);
  const [picking, setPicking] = useState<Picking | null>(null);
  const [selected, setSelected] = useState<number | null>(null); // the selected run's first frame
  const [draft, setDraft] = useState<string | null>(null);
  const at = (src: number) => base.indexOf(src);
  const change = (list: Run[], { group = null, keepDraft = false }: Change = {}) => {
    const sorted = inOrder(list, base);
    setRuns(sorted);
    if (!keepDraft) setDraft(null);
    commit(sorted, group);
  };
  return {
    runs, picking, selected, draft, base, at, change, setPicking, setSelected, setDraft, refuse,
    chosen: runs.find((r) => r.from === selected) || null,
    hasUntil: runs.some((r) => r.times === 0),
    loopRun: runs.find((r) => r.times === 0),
    clashes: (from: number, to: number, except: number | null = null) =>
      runs.some((r) => r.from !== except && at(r.from) <= at(to) && at(from) <= at(r.to)),
    make: (from: number, to: number, times: number) => {
      change([...runs, { from, to, times }]);
      setSelected(from);
      setPicking(null);
    },
    choose: (from: number | null) => { setPicking(null); setSelected(from); },
    // What undo hands back.
    restore: (to: Run[]) => { setRuns(to); setDraft(null); },
    // The runs that still fit the frames `now` plays: a run whose ends left goes with them, and one
    // the new order turned round or ran into another is kept the right way round or let go.
    follow: (now: number[]): Run[] => {
      const pos = (f: number) => now.indexOf(f);
      const kept: Run[] = [];
      for (const r of runs.filter((r) => now.includes(r.from) && now.includes(r.to))) {
        const run = pos(r.from) <= pos(r.to) ? r : { ...r, from: r.to, to: r.from };
        if (!kept.some((o) => pos(o.from) <= pos(run.to) && pos(run.from) <= pos(o.to))) kept.push(run);
      }
      const sorted = inOrder(kept, now);
      setRuns(sorted);
      setPicking(null);
      if (!sorted.some((r) => r.from === selected)) setSelected(null);
      return sorted;
    },
  };
}

// What the strip, the runs field and the run's row do to the runs.
function runEdits(core: Core) {
  return { ...pickEdits(core), ...changeEdits(core) };
}

// Picking frames on the strip: shift-click spans them, clicks make a run, Escape lets go.
function pickEdits(core: Core) {
  const { picking, selected, base, at } = core;
  return {
    shiftPick: (src: number) => {
      if (!base.includes(src)) return;
      core.setSelected(null);
      core.setPicking((now) => {
        const anchor = now ? now.anchor : src;
        const [from, to] = at(anchor) <= at(src) ? [anchor, src] : [src, anchor];
        return { anchor, from, to };
      });
    },
    // Picking runs: a click starts a run, a second one ends it there (the run is made, ×2, and
    // chosen to be set); the first frame clicked again lets go.
    pick: (src: number) => {
      if (!base.includes(src)) return;
      if (!picking) {
        core.setSelected(null);
        core.setPicking({ anchor: src, from: src, to: src });
        return;
      }
      if (src === picking.anchor) { core.setPicking(null); return; }
      const [from, to] = at(picking.anchor) <= at(src) ? [picking.anchor, src] : [src, picking.anchor];
      if (core.clashes(from, to)) { core.refuse(t("frames {run} share some with another run", { run: runLabel(from, to) })); return; }
      core.make(from, to, 2);
    },
    // Escape lets go of the frames picked, then of the run chosen.
    letGo: (): boolean => {
      if (picking) { core.setPicking(null); return true; }
      if (selected !== null) { core.setSelected(null); return true; }
      return false;
    },
  };
}

// Changing the runs: an end dragged, the field typed and let go of, a run's times, a run taken off.
function changeEdits(core: Core) {
  const { runs, base, at } = core;
  return {
    dragEnd: (index: number, end: "from" | "to", src: number) => {
      const run = runs[index];
      if (!run || run[end] === src) return;
      const moved = { ...run, [end]: src };
      const [from, to] = at(moved.from) <= at(moved.to) ? [moved.from, moved.to] : [moved.to, moved.from];
      if (core.clashes(from, to, run.from)) return;
      core.change(runs.map((other) => (other === run ? { ...other, from, to } : other)), { group: "drag-run" });
      core.setSelected(from);
    },
    type: (text: string) => {
      core.setDraft(text);
      const parsed = parseRuns(text, base);
      if (parsed && runsText(parsed) !== runsText(runs)) core.change(parsed, { group: "runs", keepDraft: true });
    },
    // The field let go of: a draft that does not read as runs is said, then dropped.
    blur: () => {
      if (core.draft !== null && !parseRuns(core.draft, base)) {
        core.refuse(t("runs are typed as frames and times, as the strip numbers them: 3-6x3, 8x2, or 4-6x0 to loop until the game says"));
      }
      core.setDraft(null);
    },
    setTimes: (times: number) => core.change(runs.map((other) => (other === core.chosen ? { ...other, times } : other)), { group: "run-times" }),
    takeOff: (run: Run) => { core.change(runs.filter((other) => other !== run)); core.setSelected(null); },
  };
}
