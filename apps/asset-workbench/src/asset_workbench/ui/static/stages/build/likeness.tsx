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
import { noDescribePipeline } from "../../shared/pipeline_needs.js";
import * as api from "../../lib/api.js";
import * as buildApi from "./api.js";
import { Thumb } from "../../shared/thumb.js";
import { toggled } from "../../lib/collections.js";
import { t, tn } from "../../lib/i18n.js";
import { ComfyNotice } from "../../shared/comfy_status.js";
import { useComfyDown } from "../../state/comfy.js";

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
    return track(t("checking likeness"), (id: string) => api.build.likeness({ indices, workflow: workflow || null }, id), { stage: "likeness" })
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
    ? Object.fromEntries(odd.map((frame) => [frame.index, { text: t("odd"), title: frame.reason }]))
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

// The check button's words: again or not, and how many frames go in (none while it cannot run).
function checkLabel(isAgain: boolean, count: number | null, isPicked: boolean): string {
  if (count == null) return isAgain ? t("check again") : t("check likeness");
  if (isAgain) return isPicked ? t("check again · {n} picked", { n: count }) : t("check again · {n} frames", { n: count });
  return isPicked ? t("check likeness of {n} picked", { n: count }) : t("check likeness of {n} frames", { n: count });
}

// Why the check cannot run yet, or "".
function blockedBy(count: number, pipelines: Pipelines | null): string {
  if (pipelines !== null && pipelines.length === 0) return noDescribePipeline();
  if (count > MAX) return t("pick at most {n} frames to check", { n: MAX });
  if (count < MIN) return t("there must be at least {n} frames to compare", { n: MIN });
  return "";
}

type LikenessBarProps = { frames: unknown[]; revision: string; selected: Selected; setSelected: SetSelected };

// The bar the pick page draws in its knob row; it is handed the frames and the selection.
// Why the check cannot run yet is the button's title, so the row stays one line.
export function LikenessBar({ frames, revision, selected, setSelected }: LikenessBarProps): JSX.Element | null {
  const like = useContext(LikenessContext);
  const { job, cancel } = useJob("likeness");
  const { pipelines, workflow, setWorkflow } = useDescribePipelines();
  const isComfyDown = useComfyDown(); // the check describes through a pipeline: off while ComfyUI is down
  if (!like) return null;
  const { result, odd, filter, running } = like;

  // The picked frames when there are enough of them to compare, else every frame.
  const isPicked = selected.size >= MIN;
  const indices = isPicked ? [...selected].sort((a, b) => a - b) : frames.map((_, i) => i);
  const why = blockedBy(indices.length, pipelines);
  const progress = job && job.running ? jobLine(job) : "";

  return (
    <div class="likeness" role="region" aria-label={t("likeness")}>
      <div class="likeness-row">
        <button type="button" class="btn tonal small" disabled={running || !!why || isComfyDown} title={why}
          onClick={() => like.run(indices, workflow)}>
          {checkLabel(!!result, why ? null : indices.length, isPicked)}</button>
        {pipelines && pipelines.length > 1 && <Select label={t("describe pipeline")} value={workflow} disabled={running}
          options={pipelines.map(describeOption)} onChange={(e) => setWorkflow(e.currentTarget.value)} />}
        {running && <><span class="hint">{progress || t("describing the frames…")}</span>
          <button type="button" class="btn text small" onClick={() => cancel()}>{t("stop")}</button></>}
        {!running && result && <LikenessSummary like={like} result={result} count={frames.length} />}
      </div>
      <ComfyNotice compact what={t("describing")} />
      {!running && filter === "odd" && odd.length > 0 && <div class="likeness-cards">
        {odd.map((frame) => <OddCard key={frame.index} frame={frame} revision={revision} selected={selected} setSelected={setSelected}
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
      <Segmented className="likeness-filter" label={t("show")} value={filter} onChange={setFilter} options={[
        { value: "all", label: t("all {n}", { n: count }) },
        { value: "odd", label: t("odd ones out {n}", { n: odd.length }), disabled: !odd.length }]} />
      <span class="hint">{odd.length
        ? tn(odd.length, "{n} of {checked} checked looks different from the rest", "{n} of {checked} checked look different from the rest", { checked: result.checked.length })
        : t("the {n} checked look like the same character", { n: result.checked.length })}{result.agree ? " · " + t("they agree on {what}", { what: result.agree }) : ""}</span>
    </>
  );
}

type OddCardProps = { frame: OddFrame; revision: string; selected: Selected; setSelected: SetSelected; onFine: () => void };

// One frame that looks different: why, "it is fine" and "unpick it".
function OddCard({ frame, revision, selected, setSelected, onFine }: OddCardProps): JSX.Element {
  const isPicked = selected.has(frame.index);
  return (
    <div class="likeness-card" role="group" aria-label={t("frame {n}", { n: frame.index + 1 })}>
      <Thumb src={buildApi.pick.thumbUrl(frame.index, 96, revision)} alt={frame.name} lazy={false} />
      <div class="likeness-text">
        <b>{t("#{n} looks different from the rest", { n: frame.index + 1 })}</b>
        <span>{frame.reason || t("the model did not say why")}</span>
      </div>
      <button type="button" class="btn text small" onClick={onFine}>{t("it is fine")}</button>
      <button type="button" class="btn filled small" disabled={!isPicked}
        title={isPicked ? "" : t("it is not picked")}
        onClick={() => setSelected((now) => toggled(now, frame.index, false))}>
        {isPicked ? t("unpick it") : t("not picked")}</button>
    </div>
  );
}
