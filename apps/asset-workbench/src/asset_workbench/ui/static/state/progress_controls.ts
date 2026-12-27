// The progress provider's controls (state/progress.tsx): stopping a job, the render line's
// pause, resume and stops, and which stage on screen shows its own job panel.

import { useCallback, useRef, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import type { RenderLine } from "./progress_model.js";
import type { JobStore, LineStore } from "./progress_store.js";
import type { GivingUp } from "./progress_track.js";
import type { ApplyLine } from "./progress_line.js";
import type { RenderControls } from "./progress_context.js";

// The job a control belongs to; with no id, the newest one running (not waiting).
// For a render, stop means "after the image it is on"; `abort` stops it at once.
export function useCancel(store: JobStore, givingUp: GivingUp, adopt: (line: RenderLine) => void) {
  const showBanner = useBanner();
  return useCallback((id?: string | null) => {
    const all = store.latest.current;
    const current = id ? all.find((job) => job.id === id) : [...all].reverse().find((job) => job.running && !job.queued);
    if (!current || !current.running) return;
    if (current.render) {
      if (current.queued) {
        api.renders.remove(current.id).then(adopt).catch((error) => showBanner.error(error));
      } else {
        api.renders.stopOne(current.id, false).catch((error) => showBanner.error(error));
      }
      store.change(current.id, (job) => ({ ...job, cancelling: true }));
      return;
    }
    // With the server not answering there is nothing to ask it to stop: stop waiting instead.
    const giveUp = givingUp.current.get(current.id);
    if (current.stalled && giveUp) {
      giveUp();
      return;
    }
    api.cancelJob(current.id).catch((error) => showBanner.error(error));
    store.change(current.id, (job) => ({ ...job, cancelling: true }));
  }, [showBanner]);
}

// The line's controls; each answer that carries the line is taken in at once.
export function useRenderControls(store: JobStore, lineStore: LineStore, applyLine: ApplyLine,
  setProject: (key: string | null) => void): RenderControls & { adopt: (line: RenderLine) => void } {
  const adopt = (line: RenderLine) => { if (line && line.entries) applyLine(line, lineStore.project.current); };
  return {
    adopt,
    setProject,
    pause: useCallback(() => api.renders.pause().then(adopt), []),
    resume: useCallback(() => api.renders.resume().then(adopt), []),
    // Stop the render now, interrupting the image ComfyUI is on.
    abort: useCallback((id: string) => {
      store.change(id, (job) => ({ ...job, cancelling: true, aborting: true }));
      return api.renders.stopOne(id, true).then(() => lineStore.wakeLine.current());
    }, []),
    // The whole line: the running render (now, or after its image) and everything waiting.
    stopAll: useCallback((now = true) => api.renders.stop({ now, clear: true }).then(adopt), []),
    look: useCallback(() => lineStore.wakeLine.current(), []),
    // What a restart left in the line, thrown away.
    clear: useCallback(() => api.renders.stop({ now: false, clear: true }).then(adopt), []),
    prompt: useCallback((id: string, promptIndex: number, action: string) =>
      api.renders.prompt(id, promptIndex, action).then((progress) =>
        store.change(id, (job) => ({ ...job, held: progress.held || [], stopped_prompts: progress.stopped_prompts || [] }))), []),
  };
}

// A stage that draws its own panel says so, and the strip steps aside; `viewer` is how the
// strip's "view" gets back to a stage.
export function useShownStage(store: JobStore) {
  const [, tick] = useState(0);
  const viewer = useRef<((stage: string) => void) | null>(null);
  const show = useCallback((stage: string) => {
    // A panel inside a stage (the refine panel on the prompts stage) claims the slot while it is open
    // and hands it back to the stage under it when it closes, instead of leaving it empty.
    const under = store.visible.current;
    store.visible.current = stage;
    tick((count) => count + 1);
    // A finished job this stage was keeping a problem for is looked at now.
    const seen = store.latest.current.filter((job) => !job.running && job.stage === stage).map((job) => job.id);
    for (const id of seen) store.live.current.delete(id);
    if (seen.length) store.setJobs((all) => all.filter((job) => !seen.includes(job.id)));
    return () => {
      if (store.visible.current === stage) store.visible.current = under;
      tick((count) => count + 1);
    };
  }, []);
  const setViewer = useCallback((view: (stage: string) => void) => { viewer.current = view; }, []);
  const view = useCallback((stage: string) => { if (viewer.current) viewer.current(stage); }, []);
  return { show, setViewer, view };
}
