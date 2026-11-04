// "Do these frames show the same character?" on the pick page. The describe pipeline
// describes each frame, the writer's model reads the descriptions side by side, and the
// frames that do not look like the rest are tagged "odd" with what differs. A filter beside
// pick's own knobs shows just those, each with "it is fine" and "unpick it".
//
// The pick page is sprite-workbench's; it takes the tags and the filter as props and draws
// this bar at the end of its knob row (see its README). The check's state lives with the build page,
// so the page being made again (a frame added to the set) does not lose it.

import type { JSX } from "preact";
import { createContext } from "../../vendor/preact.module.js";
import { useContext, useEffect, useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { jobLine, useJob, useProgress } from "../../state/progress.js";
import { Segmented } from "../../ui/toggles.js";
import { Select } from "../../ui/select.js";
import { describeOption } from "../../shared/pipeline_kind.js";
import * as api from "../../lib/api.js";
import { Thumb } from "../../shared/thumb.js";
import { toggled } from "../../lib/collections.js";

const MIN = 3;
const MAX = 32;

type LikenessResult = Schema<"FrameLikeness">;
type OddFrame = LikenessResult["odd"][number];
type Pipelines = Answer<"getDescribeState">["workflows"];
// A frame tagged on the pick page: the word and why.
export type FrameMark = { text: string; title: string };
type Selected = Set<number>;
type SetSelected = (change: (now: Selected) => Selected) => void;

// The check for the open set, as useLikeness gives it.
export type Likeness = ReturnType<typeof useLikeness>;

const LikenessContext = createContext<Likeness | null>(null);
export const LikenessProvider = LikenessContext.Provider;

// The check for the open set: run it, and what it found. `set` is the open set's name;
// another set starts with no result.
export function useLikeness(set: string | null) {
  const track = useProgress();
  const showBanner = useBanner();
  const [result, setResult] = useState<LikenessResult | null>(null);
  const [filter, setFilter] = useState("all");
  const [fine, setFine] = useState<number[]>([]); // odd frames said to be fine
  const [isRunning, setRunning] = useState(false);
  useEffect(() => { setResult(null); setFilter("all"); setFine([]); }, [set]);

  const run = (indices: number[], workflow: string) => {
    setRunning(true);
    return track("checking likeness", (id: string) => api.build.likeness({ indices, workflow: workflow || null }, id), { stage: "likeness" })
      .then((data: Answer<"checkFrameLikeness">) => {
        if ("cancelled" in data) return;
        setResult(data);
        setFine([]);
        setFilter(data.odd.length ? "odd" : "all");
      })
      .catch((error: Error & { cancelled?: boolean }) => { if (!error.cancelled) showBanner.error(error); })
      .finally(() => setRunning(false));
  };

  const odd = result ? result.odd.filter((frame) => !fine.includes(frame.index)) : [];
  const marks: Record<number, FrameMark> | null = odd.length
    ? Object.fromEntries(odd.map((frame) => [frame.index, { text: "odd", title: frame.reason }]))
    : null;
  const only = filter === "odd" && odd.length ? odd.map((frame) => frame.index) : null;
  return {
    result, odd, filter, setFilter, running: isRunning, run, marks, only,
    markFine: (index: number) => setFine((now) => [...now, index]),
  };
}

// The describe pipelines to choose from (null while read), and the one chosen.
function useDescribePipelines() {
  const [pipelines, setPipelines] = useState<Pipelines | null>(null);
  const [workflow, setWorkflow] = useState("");
  useEffect(() => {
    api.describe.state().then((state) => { setPipelines(state.workflows); setWorkflow(state.workflow || ""); }).catch(() => setPipelines([]));
  }, []);
  return { pipelines, workflow, setWorkflow };
}

// Why the check cannot run yet, or "".
function blockedBy(count: number, pipelines: Pipelines | null): string {
  if (pipelines !== null && pipelines.length === 0) return "no describe pipeline is set up; import one on the pipeline step";
  if (count > MAX) return `pick at most ${MAX} frames to check`;
  if (count < MIN) return `there must be at least ${MIN} frames to compare`;
  return "";
}

type LikenessBarProps = { frames: unknown[]; selected: Selected; setSelected: SetSelected };

// The bar the pick page draws in its knob row; it is handed the frames and the selection.
// Why the check cannot run yet is the button's title, so the row stays one line.
export function LikenessBar({ frames, selected, setSelected }: LikenessBarProps): JSX.Element | null {
  const like = useContext(LikenessContext);
  const { job, cancel } = useJob("likeness");
  const { pipelines, workflow, setWorkflow } = useDescribePipelines();
  if (!like) return null;
  const { result, odd, filter, running } = like;

  // The picked frames when there are enough of them to compare, else every frame.
  const isPicked = selected.size >= MIN;
  const indices = isPicked ? [...selected].sort((a, b) => a - b) : frames.map((_, i) => i);
  const why = blockedBy(indices.length, pipelines);
  const progress = job && job.running ? jobLine(job) : "";

  return (
    <div class="likeness" role="region" aria-label="likeness">
      <div class="likeness-row">
        <button type="button" class="btn tonal small" disabled={running || !!why} title={why}
          onClick={() => like.run(indices, workflow)}>
          {result ? "check again" : "check likeness"}{why ? "" : `${result ? " ·" : " of"} ${indices.length} ${isPicked ? "picked" : "frames"}`}</button>
        {pipelines && pipelines.length > 1 && <Select label="describe pipeline" value={workflow} disabled={running}
          options={pipelines.map(describeOption)} onChange={(e) => setWorkflow(e.currentTarget.value)} />}
        {running && <><span class="hint">{progress || "describing the frames…"}</span>
          <button type="button" class="btn text small" onClick={() => cancel()}>stop</button></>}
        {!running && result && <LikenessSummary like={like} result={result} count={frames.length} />}
      </div>
      {!running && filter === "odd" && odd.length > 0 && <div class="likeness-cards">
        {odd.map((frame) => <OddCard key={frame.index} frame={frame} selected={selected} setSelected={setSelected}
          onFine={() => like.markFine(frame.index)} />)}
      </div>}
    </div>
  );
}

type LikenessSummaryProps = { like: Likeness; result: LikenessResult; count: number };

// The filter between every frame and the odd ones out, and what the check found.
function LikenessSummary({ like, result, count }: LikenessSummaryProps): JSX.Element {
  const { odd, filter, setFilter } = like;
  return (
    <>
      <Segmented className="likeness-filter" label="show" value={filter} onChange={setFilter} options={[
        { value: "all", label: `all ${count}` },
        { value: "odd", label: `odd ones out ${odd.length}`, disabled: !odd.length }]} />
      <span class="hint">{odd.length
        ? `${odd.length} of ${result.checked.length} checked look${odd.length === 1 ? "s" : ""} different from the rest`
        : `the ${result.checked.length} checked look like the same character`}{result.agree ? ` · they agree on ${result.agree}` : ""}</span>
    </>
  );
}

type OddCardProps = { frame: OddFrame; selected: Selected; setSelected: SetSelected; onFine: () => void };

// One frame that looks different: why, "it is fine" and "unpick it".
function OddCard({ frame, selected, setSelected, onFine }: OddCardProps): JSX.Element {
  const isPicked = selected.has(frame.index);
  return (
    <div class="likeness-card" role="group" aria-label={`frame ${frame.index + 1}`}>
      <Thumb src={api.build.pickThumbUrl(frame.index, 96)} alt={frame.name} lazy={false} />
      <div class="likeness-text">
        <b>#{frame.index + 1} looks different from the rest</b>
        <span>{frame.reason || "the model did not say why"}</span>
      </div>
      <button type="button" class="btn text small" onClick={onFine}>it is fine</button>
      <button type="button" class="btn filled small" disabled={!isPicked}
        title={isPicked ? "" : "it is not picked"}
        onClick={() => setSelected((now) => toggled(now, frame.index, false))}>
        {isPicked ? "unpick it" : "not picked"}</button>
    </div>
  );
}
