// The steps of every frame held and of the set's layers, oldest first: what the history tab's "the
// set" lists. A step done on several frames at once (a transform's `group`) is one row, as undo
// takes it.

import type { EditStore } from "./store.js";
import type { LayoutOp } from "./model/types.js";
import { t, tw, w } from "../../../lib/i18n.js";

// Where a step's row jumps: a frame, to just after the step.
export type StepTarget = { index: number; cursor: number };
// One row: its label and time, the frames it jumps (null for a change to the layers), whether it is
// the one at the cursor and whether it is undone.
export type SetStep = { key: string; seq: number; at: number; label: string; targets: StepTarget[] | null; on: boolean; undone: boolean };

// What a change to the layers is called, by the op's type (model/layout.ts LAYOUT_OPS).
const LAYER_STEPS: Record<LayoutOp["type"], string> = {
  add: w("layers · add"), remove: w("layers · remove"), props: w("layers · props"), move: w("layers · move"), merge: w("layers · merge"),
};

function frameSteps(store: EditStore): SetStep[] {
  const steps: SetStep[] = [];
  const groups = new Map<number, SetStep & { targets: StepTarget[] }>();
  for (const f of store.frames.values()) {
    f.ops.forEach((op, i) => {
      if (i === 0) return;
      const target = { index: f.index, cursor: i + 1 };
      const grouped = op.group != null ? groups.get(op.group) : null;
      if (grouped) {
        grouped.targets.push(target);
        grouped.label = t("{n} frames · {what}", { n: grouped.targets.length, what: op.label });
        return;
      }
      const step = {
        key: `${f.index}:${op.seq}`, seq: op.seq, at: op.at, label: t("frame {n} · {what}", { n: f.index + 1, what: op.label }),
        targets: [target], on: i === f.cursor - 1, undone: i >= f.cursor,
      };
      if (op.group != null) groups.set(op.group, step);
      steps.push(step);
    });
  }
  return steps;
}

export function setSteps(store: EditStore): SetStep[] {
  const steps = frameSteps(store);
  store.layout.ops.forEach((op, i) => {
    steps.push({
      key: `layout:${op.seq}`, seq: op.seq, at: op.time, label: tw(LAYER_STEPS[op.type]),
      targets: null, on: i === store.layout.cursor - 1, undone: i >= store.layout.cursor,
    });
  });
  return steps.sort((a, b) => a.seq - b.seq);
}
