// Clip to sheet, one lane (canvas C7): once a clip's frames are extracted, the lane runs the
// build steps that each take a visit otherwise -- pick the frames that stand out, remove the
// background, pack the sheet -- with the knobs each step's page last remembered, and stops at
// the first one that needs a person, which it then opens. The steps are the routes the pages
// use; the knobs come from the build pages' own module (lane.ts). Closed while
// it runs, it stops once the step under way is done.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { errorText, t, tn } from "../../lib/i18n.js";
import { folderName } from "../../lib/format.js";
import { laneKnobs } from "./lane.js";

type Status = "waiting" | "running" | "done" | "stopped";
type Step = { status: Status; text: string };
type StepId = "extract" | "pick" | "background" | "sheet";
type Opens = "pick" | "edit" | "pack";
// A frame set the lane works on: the extract's, then the one the background removal made.
export type LaneSet = { name: string; frames: unknown[] };
// Where the lane ended: the set, the build step to open, and whether it stopped short.
type LaneEnd = { result: LaneSet; stage: Opens; stopped: boolean };

// Each step and the build step it opens when it stops there.
const STEPS: { id: StepId; label: () => string; opens: Opens }[] = [
  { id: "extract", label: () => t("extract frames"), opens: "pick" },
  { id: "pick", label: () => t("pick the frames that stand out"), opens: "pick" },
  { id: "background", label: () => t("remove background"), opens: "edit" },
  { id: "sheet", label: () => t("pack the sheet"), opens: "pack" },
];

// The button that opens the build step the lane ended on.
const OPEN: Record<Opens, () => string> = {
  pick: () => t("open pick →"),
  edit: () => t("open edit →"),
  pack: () => t("open the sheet →"),
};

const STATUS: Record<Status, () => string> = {
  waiting: () => t("waiting"),
  running: () => t("running"),
  done: () => t("done"),
  stopped: () => t("stopped"),
};

// How far the heights of a set's frames stray from their median, in percent.
export function heightSpread(frames: { height: number }[]): number {
  const heights = frames.map((frame) => frame.height).filter((height) => height > 0).sort((a, b) => a - b);
  if (heights.length < 2) return 0;
  const median = heights[Math.floor(heights.length / 2)];
  return Math.round((Math.max(...heights.map((height) => Math.abs(height - median))) / median) * 100);
}

// What a run of the lane tells the page: a step marked, the lane stopped at a step, the lane done.
type LaneRun = {
  isLive: () => boolean;
  mark: (id: StepId, status: Status, text?: string) => void;
  stop: (id: StepId, text: string) => void;
  finish: () => void;
  result: LaneSet;
};

// Pick the frames that stand out, by the grouping knobs; false when too few do.
async function pickStep(lane: LaneRun, knobs: ReturnType<typeof laneKnobs>): Promise<boolean> {
  lane.mark("pick", "running");
  const grouped = await api.postJson<Answer<"regroupFrames">>("/build/pick/group", knobs.pick);
  const picks = grouped.frames.filter((frame) => frame.suggested).map((frame) => frame.index);
  if (picks.length < 2) {
    lane.stop("pick", tn(picks.length, "only {n} frame stands out: pick them by hand", "only {n} frames stand out: pick them by hand"));
    return false;
  }
  await api.postJson("/build/pick/save", { indices: picks });
  lane.mark("pick", "done", t("{picked} of {count}", { picked: picks.length, count: grouped.count }));
  return true;
}

// Pack the sheet, unless the heights differ too much to pack without a look.
async function sheetStep(lane: LaneRun, knobs: ReturnType<typeof laneKnobs>): Promise<void> {
  lane.mark("sheet", "running");
  const sizes = await api.getJson<Answer<"getPickSizes">>("/build/pick/sizes.json");
  const spread = heightSpread(sizes.frames);
  if (spread > sizes.flag) {
    lane.stop("sheet", t("heights differ by {spread}%: look before packing", { spread }));
    return;
  }
  const saved = await api.postJson<Answer<"saveSheet">>("/build/pack/save", knobs.pack);
  lane.mark("sheet", "done", t("written to {sheet}", { sheet: folderName(saved.output) }));
  lane.finish();
}

// The steps after the extract, in turn; closed, it stops between steps.
async function runLane(lane: LaneRun, made: LaneSet, at: { step: StepId }): Promise<void> {
  lane.mark("extract", "done", tn(made.frames.length, "{n} frame", "{n} frames"));
  const knobs = laneKnobs();
  if (!lane.isLive()) return;
  at.step = "pick";
  if (!(await pickStep(lane, knobs))) return;
  if (!lane.isLive()) return;
  at.step = "background";
  lane.mark("background", "running");
  // The remembered key knobs, as the derive route takes them.
  lane.result = await api.build.derive({ op: "remove-background", knobs: knobs.background as BodyOf<"deriveFrameSet">["knobs"] });
  lane.mark("background", "done", t("{method} · the method used last · {name}", { method: knobs.background.method, name: lane.result.name }));
  if (!lane.isLive()) return;
  at.step = "sheet";
  await sheetStep(lane, knobs);
}

// The lane run once on `made`: each step's status, and where it ended.
function useLane(made: LaneSet) {
  const [steps, setSteps] = useState<Record<string, Step>>(() => Object.fromEntries(
    STEPS.map((step) => [step.id, { status: "waiting", text: "" }])
  ));
  const [end, setEnd] = useState<LaneEnd | null>(null);
  useEffect(() => {
    let isLive = true;
    const mark = (id: StepId, status: Status, text = "") => { if (isLive) setSteps((now) => ({ ...now, [id]: { status, text } })); };
    const at = { step: "extract" as StepId };
    const lane: LaneRun = {
      isLive: () => isLive, mark, result: made,
      stop: (id, text) => {
        mark(id, "stopped", text);
        if (isLive) setEnd({ result: lane.result, stage: STEPS.find((step) => step.id === id)?.opens || "pick", stopped: true });
      },
      finish: () => { if (isLive) setEnd({ result: lane.result, stage: "pack", stopped: false }); },
    };
    runLane(lane, made, at).catch((error) => lane.stop(at.step, errorText(error)));
    return () => { isLive = false; };
  }, []);
  return { steps, end };
}

type ClipLaneProps = { made: LaneSet; onOpen: (result: LaneSet, stage: string) => void; onClose: () => void };

// The lane, run once on the set the extract made (`made`). `onOpen(result, stage)` opens the
// build step it stopped at, or the sheet when every step went through.
export function ClipLane({ made, onOpen, onClose }: ClipLaneProps): JSX.Element {
  const { steps, end } = useLane(made);
  return (
    <div class="lane">
      <div class="lane-head">
        <span class="card-label">{t("clip to sheet")}</span>
        <span class="mono hint">{made.name}{end && end.result !== made ? ` → ${end.result.name}` : ""}</span>
      </div>
      <ol class="lane-steps" aria-label={t("clip to sheet")}>
        {STEPS.map((step, i) => {
          const now = steps[step.id];
          return <li key={step.id} class={"lane-step " + now.status}>
            <span class="lane-num" aria-hidden="true">{i + 1}</span>
            <span class="lane-text"><b>{step.label()}</b>{now.text && <span class="hint">{now.text}</span>}</span>
            <span class="lane-status">{STATUS[now.status]()}</span>
          </li>;
        })}
      </ol>
      <div class="dialog-footer">
        <span class="hint grow">{end ? (end.stopped ? t("it stopped where it needs you") : t("every step went through"))
          : t("it stops at the first step that needs you")}</span>
        <button class="btn text" onClick={onClose}>{t("close")}</button>
        <button class="btn filled" disabled={!end} onClick={() => end && onOpen(end.result, end.stage)}>
          {end ? OPEN[end.stage]() : t("running…")}</button>
      </div>
    </div>
  );
}
