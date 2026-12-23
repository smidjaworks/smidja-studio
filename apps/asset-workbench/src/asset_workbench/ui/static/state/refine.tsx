// The refine loops, one per prompt being refined: render it, have a vision model describe what
// came out, have the writer propose a prompt closer to what is wanted, then wait for the user (or,
// in auto-run, go round again).
//
// The loops run on the server (services/refine_runner.py), each in its own project, so a reload
// or a switch to another project leaves a round running, and a round a stopped server cut off
// comes back as "interrupted", to resume or discard. This is the page's view of them: it reads
// the active project's loops (GET /refine), polls while one runs, and asks the server to run,
// stop, resume or ask again. Each step's job is followed like any other, so it shows in the
// activity bar and strip. A loop is found again by its prompt's label, which is what survives
// the page building its rows afresh. What a loop is, and the record a row keeps, is
// refine_model.ts's.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useRef } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import type { JSX } from "preact";
import { useJobs, useProgress } from "./progress.js";
import type { TrackedJob } from "./progress.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { absorb, endedText, isBusy, localLoop } from "./refine_model.js";
import type { RefineForm, RefineLoop, RefineRecord, RefineRound } from "./refine_model.js";
import { useLoopActions, useLoopStore } from "./refine_loops.js";
import type { ImproveAsk, LoopStore, RoundSettings } from "./refine_loops.js";

export { MAX_AUTO, differing, isBusy, recordOf } from "./refine_model.js";
export type { ChosenPicture, FormPicture, RefineForm, RefineLoop, RefineRecord, RefineRound } from "./refine_model.js";
export type { RoundSettings } from "./refine_loops.js";

const NOTICE_MS = 12000;
const POLL_MS = 700;


export type RefineLoops = {
  sessions: RefineLoop[];
  find: (label: string, slot: number | null) => RefineLoop | null;
  ensure: (label: string, slot: number | null, initial: RefineRecord | null) => RefineLoop;
  update: (loop: RefineLoop, patch: Partial<RefineLoop>) => void;
  run: (loop: RefineLoop, form: RefineForm, settings: RoundSettings, rounds: number) => void;
  stop: (loop: RefineLoop) => void;
  improveAgain: (loop: RefineLoop, ask: ImproveAsk, round: RefineRound) => void;
  resume: (loop: RefineLoop) => void;
  discard: (loop: RefineLoop) => void;
  reset: (hasProject?: boolean) => void;
  setOpener: (open: () => void) => void;
  jobOf: (loop: RefineLoop | null) => TrackedJob | null;
};

const RefineContext = createContext<RefineLoops | null>(null);


// The toast of the last loop that ended unwatched, and its "show", which asks the prompts step
// (through `opener`) to open that loop's panel. It is one keyed toast, so the next loop's news
// takes its place.
function useLoopNotice(store: LoopStore) {
  const showBanner = useBanner();
  const closeNotice = useRef<(() => void) | null>(null);
  const opener = useRef<(() => void) | null>(null);
  const setNotice = (next: { id: string; text: string } | null) => {
    if (!next) {
      if (closeNotice.current) closeNotice.current();
      closeNotice.current = null;
      return;
    }
    closeNotice.current = showBanner.info(next.text,
      { key: "refine-notice", ms: NOTICE_MS, action: { label: t("show"), onClick: () => show(next.id) } });
  };
  const show = (id: string) => {
    const loop = store.loops.current.find((one) => one.id === id);
    setNotice(null);
    if (!loop) return;
    store.update(loop, { wantsOpen: true });
    if (opener.current) opener.current();
  };
  // A loop that ended with nobody watching says so wherever the user is.
  const ended = (loop: RefineLoop) => {
    if (loop.open) return;
    loop.unseen = true;
    setNotice({ id: loop.id, text: endedText(loop) });
  };
  const setOpener = useCallback((open: () => void) => { opener.current = open; }, []);
  return { setNotice, ended, setOpener };
}

// Each step's job is followed as one of the page's own, under the id the server opened it with.
function useLoopJobs(store: LoopStore) {
  const track = useProgress();
  const followed = useRef(new Map<string, () => void>()); // job id -> how to settle its tracked promise
  const follow = (loop: RefineLoop) => {
    if (!loop.jobId || followed.current.has(loop.jobId)) return;
    const id = loop.jobId;
    track(loop.phase || t("refining"), () => new Promise<void>((resolve) => { followed.current.set(id, resolve); }),
      { stage: "refine", id });
  };
  const settleJobs = () => {
    const live = new Set(store.loops.current.filter(isBusy).map((loop) => loop.jobId));
    for (const [id, resolve] of followed.current) {
      if (!live.has(id)) { resolve(); followed.current.delete(id); }
    }
  };
  const forgetJobs = () => {
    for (const resolve of followed.current.values()) resolve();
    followed.current.clear();
  };
  return { follow, settleJobs, forgetJobs };
}

type LoopJobs = ReturnType<typeof useLoopJobs>;

// The server's loops onto the page's: a loop that ended since the last look is news.
function takeLoops(store: LoopStore, answer: Answer<"listRefineLoops">, ended: (loop: RefineLoop) => void): void {
  for (const server of answer.sessions) {
    const loop = store.loops.current.find((one) => one.id === server.id)
      || store.loops.current.find((one) => one.local && one.label === server.label);
    if (loop) {
      const wasBusy = isBusy(loop);
      const made = loop.rounds.length;
      absorb(loop, server);
      // A stop ends a round with nothing to say; a new round, a failure or a cut-off one is news.
      if (wasBusy && !isBusy(loop) && (loop.rounds.length > made || loop.step === "failed" || loop.step === "interrupted")) ended(loop);
    } else {
      const fresh = localLoop(server.label, server.slot, null);
      absorb(fresh, server);
      // A round cut off while no page was watching is news.
      if (fresh.step === "interrupted") fresh.unseen = true;
      store.loops.current = [...store.loops.current, fresh];
    }
  }
}

// Reading the active project's loops: `project` is bumped on a switch, so an answer for the last
// project is dropped. Polled while a loop runs, here or (after a reload) found running on the server.
function useLoopLoad(store: LoopStore, jobs: LoopJobs, ended: (loop: RefineLoop) => void) {
  const showBanner = useBanner();
  const project = useRef(0);
  const load = useCallback(() => {
    const asked = project.current;
    return api.refine.list().then((answer) => {
      if (asked !== project.current) return;
      takeLoops(store, answer, ended);
      for (const loop of store.loops.current) if (isBusy(loop)) jobs.follow(loop);
      jobs.settleJobs();
      store.redraw();
    }).catch((error) => { if (asked === project.current) showBanner.error(error); });
  }, []);

  const isAnyBusy = store.loops.current.some(isBusy);
  useEffect(() => {
    if (!isAnyBusy) return undefined;
    const timer = setInterval(load, POLL_MS);
    return () => clearInterval(timer);
  }, [isAnyBusy, load]);
  return { project, load };
}

// The loop for a prompt, if there is one. Labels are nearly always unique; when they are not,
// the one under this number wins.
function findLoop(loops: ReadonlyArray<RefineLoop>, label: string, slot: number | null): RefineLoop | null {
  const all = loops.filter((loop) => loop.label === label);
  return all.find((loop) => loop.slot === slot) || all[0] || null;
}

type RefineProviderProps = { children: Children };

export function RefineProvider({ children }: RefineProviderProps): JSX.Element {
  const store = useLoopStore();
  const { jobs } = useJobs();
  const notice = useLoopNotice(store);
  const loopJobs = useLoopJobs(store);
  const loader = useLoopLoad(store, loopJobs, notice.ended);
  const actions = useLoopActions(store, loader);
  const ensure = (label: string, slot: number | null, initial: RefineRecord | null) => {
    let loop = findLoop(store.loops.current, label, slot);
    if (!loop) {
      loop = localLoop(label, slot, initial);
      store.loops.current = [...store.loops.current, loop];
    }
    return loop;
  };
  // Another project (or none): its loops are not these. They carry on on the server; the page lists
  // the new one's.
  const reset = useCallback((hasProject = true) => {
    loader.project.current += 1;
    loopJobs.forgetJobs();
    store.loops.current = [];
    notice.setNotice(null);
    store.redraw();
    if (hasProject) loader.load();
  }, [loader.load]);
  const value: RefineLoops = {
    sessions: store.loops.current, find: (label, slot) => findLoop(store.loops.current, label, slot), ensure,
    update: store.update, ...actions, reset, setOpener: notice.setOpener,
    jobOf: (loop) => (loop && loop.jobId ? jobs.find((job) => job.id === loop.jobId) || null : null),
  };
  return <RefineContext.Provider value={value}>{children}</RefineContext.Provider>;
}

const NO_REFINE: RefineLoops = {
  // Without a provider (never so on the page) there is no loop to hand out.
  sessions: [], find: () => null, ensure: () => null as never, update() {}, run() {}, stop() {}, improveAgain() {},
  resume() {}, discard() {}, reset() {}, setOpener() {}, jobOf: () => null,
};

export function useRefineLoops(): RefineLoops {
  return useContext(RefineContext) || NO_REFINE;
}
