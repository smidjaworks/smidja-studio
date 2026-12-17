// How many renders wait for review in the open game (the assets' badge and generate's hand-off),
// and the toast a render that ends well puts up, with a link into the review stage.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { tn } from "../lib/i18n.js";
import { useJobs } from "../state/progress.js";
import { jobTerm, reviewOf } from "../shared/run_review.js";
import type { TrackedJob } from "../state/progress.js";
import { isWatchedJob } from "../state/dialog_sessions.js";
import type { ShellCore } from "./core.js";

type VisitAssets = (params: Record<string, string>) => void;
type Counts = Answer<"assetsCounts">;

// Asked with a state:… search, the answer always counts the states.
const statesOf = (answer: Counts) => answer.states as NonNullable<Counts["states"]>;

// A render that ends well says so with a link into the review stage (assets canvas U2): the
// review of the jobs that just ended, just their renders (shared/run_review.ts). One toast,
// replaced by the next run's.
function useRenderEndedToast(core: ShellCore, visitAssets: VisitAssets): void {
  const { jobs } = useJobs();
  const rendering = useRef(new Set<string>());
  useEffect(() => {
    const now = new Set(jobs.filter((job) => job.render && job.running).map((job) => job.id));
    // One whose page shows what came in needs no toast (state/dialog_sessions.ts, watchSession).
    // An ended job is forgotten, or kept with its problem when its stage is not on screen.
    const ended = [...rendering.current].filter((id) => !now.has(id) && !isWatchedJob(id) && !jobs.some((job) => job.id === id && job.problem));
    rendering.current = now;
    if (!ended.length || !core.projects.studio) return;
    Promise.all([api.assets.facets("state:review"), api.assets.search("state:review " + jobTerm(ended), { limit: 1 })]).then(([all, mine]) => {
      if (!mine.total) return;
      core.showBanner.done(tn(statesOf(all).to_review, "rendered; {n} waits for review", "rendered; {n} wait for review"), {
        key: "review",
        action: { label: tn(mine.total, "review {n} →", "review {n} →"), onClick: () => visitAssets(reviewOf(ended)) },
      });
    }).catch(() => {}); // the toast is a way in; the renders wait in assets all the same
  }, [jobs]);
}

export function useReview(core: ShellCore, liveJob: TrackedJob | null, visitAssets: VisitAssets) {
  const { studio, version } = core.projects;
  const [toReview, setToReview] = useState(0);
  // Bumped when the assets change something, so the count is read again.
  const [assetsTick, setAssetsTick] = useState(0);
  useEffect(() => {
    if (!studio) { setToReview(0); return; }
    // A count that cannot be read stays as it was; the next change of the assets reads it again.
    api.assets.facets("state:review").then((answer) => setToReview(statesOf(answer).to_review)).catch(() => {});
  }, [studio && studio.folder, version, assetsTick, liveJob && liveJob.id, liveJob && liveJob.running]);
  useRenderEndedToast(core, visitAssets);
  // `assetsTick`: bumped whenever the assets changed something, for counts read elsewhere.
  return { toReview, assetsTick, bumpAssets: () => setAssetsTick((count) => count + 1) };
}
