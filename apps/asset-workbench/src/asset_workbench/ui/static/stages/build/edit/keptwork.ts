// Edit's hand work kept on the server as it changes (sprite_workbench/work.py): picked up once per
// set and revision when the page opens, sent a moment after every finished op (keepSoon) and on the
// way out, and waited for before a save or a new set (keepWork). Another game or another set opened
// waits for it too (api.beforeProjectChange): sent after, the server would refuse it as work on
// other frames. `keep` is what the panel's foot says.

import { useEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { routes } from "./routes.js";
import { thumbOf } from "./pixels.js";
import { dirtyWork, ensureLoaded, isLeftBehind, restoreFrame, storeFor } from "./store.js";
import type { EditStore } from "./store.js";
import { conform, takeLayout } from "./model/layout.js";
import type { Toaster } from "../../../ui/banner.js";
import { beforeProjectChange } from "../../../lib/api.js";
import { errorText, tn } from "../../../lib/i18n.js";

// The hand work kept on the server, as the panel's foot says it.
export type KeepState = { state: "kept" | "keeping" | "failed"; at?: string | null; error?: string } | null;

type KeptWorkEnv = {
  store: EditStore;
  folder: string;
  stage: { revision: string };
  setBusy: StateSetter<boolean>;
  setSaved: StateSetter<boolean>;
  showBanner: Toaster;
  bump: () => void;
};

export type KeptWork = { keep: KeepState; keepWork: () => Promise<void>; keepSoon: () => void };

// The kept work laid over the frames it is for: the set's layout first, as every frame's work is
// laid out by it. False when the page moved to another set on the way.
async function layOver(store: EditStore, folder: string, found: Answer<"getEditWork">): Promise<boolean> {
  if (found.layout) {
    takeLayout(store.layout, found.layout);
    store.layout.kept = store.layout.version;
    store.frames.forEach((f) => conform(f, store.layout));
  }
  for (const [index, entry] of Object.entries(found.frames)) {
    const f = await ensureLoaded(folder, Number(index));
    if (storeFor(folder) !== store) return false;
    await restoreFrame(f, entry, store.revision);
    f.thumb = thumbOf(f);
  }
  return true;
}

// What the kept work says once it is laid over: frames it could not put back, when it was kept,
// and whether the cutouts already hold all of it.
function tellKept(env: KeptWorkEnv, found: Answer<"getEditWork">, setKeep: StateSetter<KeepState>): void {
  const { store, showBanner, setSaved } = env;
  if (found.set_aside.length) {
    showBanner.error(tn(found.set_aside.length, "kept work on {n} frame not put back: the frame changed since ({frames})",
      "kept work on {n} frames not put back: the frame changed since ({frames})", { frames: found.set_aside.join(", ") }));
  }
  if (found.at) {
    store.keptAt = found.at;
    setKeep({ state: "kept", at: found.at });
  }
  // Cutouts saved from all of this work already: the button moves on.
  if (found.cutouts && !found.behind) {
    store.saved = true;
    setSaved(true);
  }
}

// The work kept for this set, picked up once per set and revision. Busy until it is: a save
// before then would be made without what the page has not laid over its frames yet.
function useRestore(env: KeptWorkEnv, setKeep: StateSetter<KeepState>): void {
  const { store, folder, setBusy, showBanner, bump } = env;
  useEffect(() => {
    if (store.restored) return;
    store.restored = true;
    setBusy(true);
    routes
      .work(store.revision)
      .then(async (found: Answer<"getEditWork">) => {
        if (!(await layOver(store, folder, found))) return;
        tellKept(env, found, setKeep);
        bump();
      })
      .catch((error: Error) => {
        store.restored = false;
        if (!isLeftBehind(error, store.revision)) showBanner.error(error);
      })
      .finally(() => setBusy(false));
  }, []);
}

// How long a change rests before it is kept: strokes come in bursts.
const KEEP_WAIT_MS = 600;

export function useKeptWork(env: KeptWorkEnv): KeptWork {
  const { store, stage } = env;
  const [keep, setKeep] = useState<KeepState>(() => (store.keptAt ? { state: "kept", at: store.keptAt } : null));
  const keepTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const keeping = useRef<Promise<void>>(Promise.resolve());
  useRestore(env, setKeep);

  // Keep what is left to keep on the way out of the page or the step, and before the server
  // opens another game or set: the switch waits until the work has gone.
  useEffect(() => {
    const flush = () => keepWork();
    window.addEventListener("pagehide", flush);
    const stopWaiting = beforeProjectChange(flush);
    return () => {
      window.removeEventListener("pagehide", flush);
      stopWaiting();
      flush();
    };
  }, []);

  // Send the frames changed since they were last kept, one send after another. Whatever save or
  // a new set does next waits for it, so it is made of the work as it is on screen.
  function keepWork(): Promise<void> {
    clearTimeout(keepTimer.current);
    keeping.current = keeping.current.then(async () => {
      const { frames: changed, versions, layout, layoutVersion } = dirtyWork(store);
      if (!versions.size && !layout) return;
      setKeep((was) => ({ ...was, state: "keeping" }));
      try {
        const answer: Answer<"keepEditWork"> = await routes.keep(changed, stage.revision, layout);
        versions.forEach((version, f) => (f.kept = version));
        if (layout) store.layout.kept = layoutVersion;
        store.keptAt = answer.at;
        setKeep({ state: "kept", at: answer.at });
      } catch (error) {
        setKeep({ state: "failed", error: errorText(error) }); // said in the page's language, by its code
      }
    });
    return keeping.current;
  }

  const keepSoon = (): void => {
    clearTimeout(keepTimer.current);
    keepTimer.current = setTimeout(keepWork, KEEP_WAIT_MS);
  };

  return { keep, keepWork, keepSoon };
}
