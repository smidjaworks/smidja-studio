// The generate step's renders (generate.tsx): the project's render line as this tab sees it, the
// prompts being rendered, the project's images, and what the last run made, failed or left unmade.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useJob } from "../../state/progress.js";
import { entryTab, isInLine } from "../../state/progress_model.js";
import { useBanner } from "../../ui/banner.js";
import { useRowRender } from "../../shared/row_render.js";
import { useMarked } from "../../shared/marks.js";
import { heldRenders } from "../../shared/renders.js";
import * as api from "../../lib/api.js";
import type { ComfyTarget } from "../../state/comfy_hosts.js";
import type { Prompt } from "../generate_sources.js";
import type { Render } from "./generate_model.js";

// An entry of the project's render line, as the provider reads it.
export type LineEntry = Schema<"RenderEntry">;
type LastRun = Schema<"LastRun">;
type Unfinished = NonNullable<LastRun["unfinished"]>;

// The line is the project's; this page is one tab's. A render of another tab is named in the
// "also in the line" bar instead (one this page just asked for is not in the line yet).
export function useRenderLine(tab: string) {
  const { job: anyJob, queued: allQueued, cancel, renders, line } = useJob("generate");
  const entries: LineEntry[] = (line && line.entries) || [];
  const isElsewhere = (id: string) => { const entry = entries.find((each) => each.id === id); return !!entry && entryTab(entry) !== tab; };
  const job = anyJob && !isElsewhere(anyJob.id) ? anyJob : null;
  const queued = allQueued.filter((each: { id: string }) => !isElsewhere(each.id));
  const others = entries.filter((entry) => entryTab(entry) !== tab && isInLine(entry));
  return { job, queued, others, cancel, renders, line };
}

export type RenderLine = ReturnType<typeof useRenderLine>;

// The prompts being rendered, for the per-prompt rows. The server skips blank ones, so the index
// a job item carries counts only the others.
function usePrompts(): Prompt[] {
  const showBanner = useBanner();
  const [prompts, setPrompts] = useState<Prompt[]>([]);
  useEffect(() => {
    api.prompts.read().then((answer) => setPrompts(answer.prompts.filter((prompt) => prompt.prompt.trim())))
      .catch((error) => showBanner.error(error));
  }, []);
  return prompts;
}

// The project's images and the outcome of its newest render, which the server keeps, so a run
// that finished while this page was not on screen (or was reloaded) is here when it comes back.
function useHeld() {
  const showBanner = useBanner();
  const [images, setImages] = useState<Render[]>([]);
  // Ids of the images the last render made; null until one runs this session.
  const [run, setRun] = useState<string[] | null>(null);
  // What the last run couldn't do: images that failed, or a stop part-way, and the images a stop left unmade.
  const [failed, setFailed] = useState<LastRun["failed"]>([]);
  const [isStopped, setStopped] = useState(false);
  const [unfinished, setUnfinished] = useState<Unfinished>([]);
  // The render line's jobs that made it, for the review of just this run (shared/run_review.ts).
  const [runJobs, setRunJobs] = useState<string[]>([]);
  // A render this page did not start (it was reloaded mid-render): seen from the server.
  const [isRemote, setRemote] = useState(false);
  const load = () => heldRenders().then((answer) => {
    setImages(answer.images);
    setRemote(!!answer.rendering);
    if (answer.last_run) {
      setRun(answer.last_run.image_ids);
      setFailed(answer.last_run.failed);
      setStopped(answer.last_run.stopped);
      setUnfinished(answer.last_run.unfinished || []);
      setRunJobs(answer.last_run.jobs || []);
    }
  }).catch((error) => showBanner.error(error));
  // A run starting clears the page's view of "this run".
  const clearRun = () => { setFailed([]); setStopped(false); setUnfinished([]); setRun(null); setRunJobs([]); };
  return { images, setImages, run, runJobs, failed, isStopped, unfinished, isRemote, setRemote, load, clearRun };
}

// `target` is where the tab's renders go (its pipeline, the ComfyUI asked for).
export function useRun(line: RenderLine, target: ComfyTarget, onChanged?: (() => void) | null) {
  const showBanner = useBanner();
  const prompts = usePrompts();
  const held = useHeld();
  const { job } = line;
  useEffect(() => { if (!job) held.load(); else held.setRemote(false); }, [!!job]);
  // The list on this page is the server's own, so there is nothing to apply first.
  const rr = useRowRender({ rows: prompts, target, apply: () => Promise.resolve(), onChanged: () => { held.load(); onChanged && onChanged(); } });
  // Follow a render started elsewhere until it ends; its outcome is then waiting. The provider
  // reads the project's render line while anything in it moves, so each new read is a cue to look.
  useEffect(() => { if (held.isRemote && !job) held.load(); }, [line.line]);
  // Stars and tags on this run's images, the same marks the gallery sets.
  const marked = useMarked(held.images, held.setImages as Parameters<typeof useMarked<Render>>[1], api.generate.mark, showBanner); // the list is never set to null here
  const { run, images } = held;
  return { ...held, prompts, rr, marked, isRendering: !!job || held.isRemote, runImages: run ? images.filter((image) => run.includes(image.id)) : [] };
}

export type Run = ReturnType<typeof useRun>;
