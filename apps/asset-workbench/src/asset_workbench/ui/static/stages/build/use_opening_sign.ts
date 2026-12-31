// The one sign of a set (or a sheet) opening on the frame places (canvas "One loading sign", C and D,
// 2026-12-29). While a place shows nothing yet, its anvil has the words, the bar and the count
// (`reading`, for `Loading`); with the last set still on screen it is one toast, from the click until the
// new frames show: the opening itself and the measuring after it are one wait, so they are said as one.

import { useContext, useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { JobContext } from "../../state/progress_context.js";
import type { TrackOptions } from "../../state/progress_context.js";
import { stripDetail } from "../../state/progress_model.js";
import { toastOfJob } from "../../state/working_toasts.js";
import { WORKING_DELAY } from "../../ui/banner.js";
import type { CloseToast, Toaster } from "../../ui/banner.js";
import type { Reading } from "../../lib/boot.js";
import { openingText } from "../../shared/game_names.js";

// `words` in one toast once they have stood a moment, changed in place as the job moves on.
function useOneToast(showBanner: Toaster, words: string | null, options: Parameters<Toaster["working"]>[1]): void {
  const close = useRef<CloseToast | null>(null);
  const [isRipe, setRipe] = useState(false);
  const isWaiting = words !== null;
  useEffect(() => {
    if (!isWaiting) return undefined;
    const timer = setTimeout(() => setRipe(true), WORKING_DELAY);
    return () => { clearTimeout(timer); setRipe(false); close.current?.(); close.current = null; };
  }, [isWaiting]);
  useEffect(() => {
    if (isRipe && words !== null) close.current = showBanner.working(words, { ...options, key: "opening-set" });
  }, [isRipe, words, options?.progress, options?.detail]);
}

// `isShown`: whether the place has something on screen already.
export function useOpeningSign(showBanner: Toaster, isShown: boolean) {
  // The set on its way, by name; and the measuring being watched, by its job's id.
  const [name, setName] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const { jobs, cancel } = useContext(JobContext);
  const job = jobs.find((one) => one.id === jobId && one.running) ?? null;
  const told = stripDetail(job, 0);
  const reading: Reading = job && told.known ? { percent: told.percent, note: told.detail } : {};
  const watched: TrackOptions<unknown> = { isSaid: true, onId: setJobId };
  const words = name !== null ? openingText(name) : job && job.label;
  useOneToast(showBanner, isShown ? words : null, job ? toastOfJob(job, cancel) : { progress: null });
  return {
    reading, watched,
    start: (set: string) => setName(set),
    // Shown, refused or overtaken; `set` ends only its own opening, not one begun since.
    end: (set?: string) => setName((now) => (set === undefined || now === set ? null : now)),
  };
}

export type OpeningSign = ReturnType<typeof useOpeningSign>;
