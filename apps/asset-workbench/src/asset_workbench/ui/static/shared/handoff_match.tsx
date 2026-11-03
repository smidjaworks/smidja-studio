// "Check they match": the describe pipeline reads renders and says whether they show the same
// character, and which differ and why. The build sheet (handoff.tsx) and add to the catalog
// (make_dialog.tsx) both ask it; this is the check and its summary.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { jobLine, useJob, useProgress } from "../state/progress.js";
import { pipelineName, useDescribePipelines } from "./describe_pick.js";
import * as api from "../lib/api.js";

export const CHECK_MIN = 3;
const CHECK_MAX = 32;

// What a check found: the ids it read, the odd ones with why, what they agree on, and the pipeline.
export type MatchResult = Exclude<Answer<"checkRenderLikeness">, { cancelled: true }>;
export type OddRender = MatchResult["odd"][number];

// Why the check cannot run now, or "".
function whyNot(pick: { none: boolean }, count: number): string {
  if (pick.none) return "no describe pipeline is set up; add one in settings";
  if (count < CHECK_MIN) return `there must be at least ${CHECK_MIN} images to compare`;
  if (count > CHECK_MAX) return `check at most ${CHECK_MAX} images at a time`;
  return "";
}

// The likeness check of the renders in the sheet: run it, what it found, and its progress.
export function useMatchCheck(ids: string[]) {
  const track = useProgress();
  const showBanner = useBanner();
  const pick = useDescribePipelines();
  const { job, cancel } = useJob("likeness-renders");
  const [result, setResult] = useState<MatchResult | null>(null);
  const [isRunning, setRunning] = useState(false);
  const run = () => {
    setRunning(true);
    track("checking likeness", (progressId: string) => api.generate.likeness({ ids, workflow: pick.workflow || null }, progressId),
      { stage: "likeness-renders" })
      .then((answer) => { if (!("cancelled" in answer)) setResult(answer); })
      .catch((error: Error & { cancelled?: boolean }) => { if (!error.cancelled) showBanner.error(error); })
      .finally(() => setRunning(false));
  };
  const progress: string = job && job.running ? jobLine(job) : "";
  const oddOf = (id: string): OddRender | null => (result ? result.odd.find((odd) => odd.id === id) || null : null);
  const checked = (id: string): boolean => !!result && result.checked.includes(id);
  return { pick, result, running: isRunning, why: whyNot(pick, ids.length), run, stop: () => cancel(), progress, oddOf, checked };
}

export type MatchCheck = ReturnType<typeof useMatchCheck>;

export function MatchSummary({ result }: { result: MatchResult }): JSX.Element {
  const same = result.checked.length - result.odd.length;
  return (
    <p class="hint lk-summary" role="status">
      {result.odd.length
        ? `${same} of ${result.checked.length} look like the same character`
        : `all ${result.checked.length} look like the same character`}{
        result.agree ? ` · they agree on ${result.agree}` : ""} · checked with {pipelineName(result.workflow)}</p>
  );
}
