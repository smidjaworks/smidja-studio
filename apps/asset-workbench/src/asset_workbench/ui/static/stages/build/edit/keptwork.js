"use strict";

// Edit's hand work kept on the server as it changes (sprite_workbench/work.py): picked up once per
// set and revision when the page opens, sent a moment after every finished op (keepSoon) and on the
// way out, and waited for before a save or a new set (keepWork). `keep` is what the panel's foot says.

import { useEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import * as api from "../api.js";
import { plural } from "../../../lib/format.js";
import { thumbOf } from "./pixels.js";
import { dirtyWork, ensureLoaded, restoreFrame, storeFor } from "./store.js";
import { conform, takeLayout } from "./model/layout.js";

export function useKeptWork({ store, folder, stage, setBusy, setSaved, showBanner, bump }) {
  // The hand work kept on the server (work.py): { state: "kept" | "keeping" | "failed", at, error }.
  const [keep, setKeep] = useState(() => (store.keptAt ? { state: "kept", at: store.keptAt } : null));
  const keepTimer = useRef(0);
  const keeping = useRef(Promise.resolve());

  // The work kept for this set, picked up once per set and revision. Busy until it is: a save
  // before then would be made without what the page has not laid over its frames yet.
  useEffect(() => {
    if (store.restored) return;
    store.restored = true;
    setBusy(true);
    api.edit
      .work()
      .then(async (found) => {
        // The set's layout first: every frame's work is laid out by it.
        if (found.layout) {
          takeLayout(store.layout, found.layout);
          store.layout.kept = store.layout.version;
          store.frames.forEach((f) => conform(f, store.layout));
        }
        for (const [index, entry] of Object.entries(found.frames)) {
          const f = await ensureLoaded(folder, Number(index));
          if (storeFor(folder) !== store) return;
          await restoreFrame(f, entry);
          f.thumb = thumbOf(f);
        }
        if (found.set_aside.length) {
          showBanner.error(`kept work on ${plural(found.set_aside.length, "frame")} not put back: the frame changed since (${found.set_aside.join(", ")})`);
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
        bump();
      })
      .catch((error) => {
        store.restored = false;
        showBanner.error(error);
      })
      .finally(() => setBusy(false));
  }, []);

  // Keep what is left to keep on the way out of the page or the step.
  useEffect(() => {
    const flush = () => keepWork();
    window.addEventListener("pagehide", flush);
    return () => {
      window.removeEventListener("pagehide", flush);
      flush();
    };
  }, []);

  // Send the frames changed since they were last kept, one send after another. Whatever save or
  // a new set does next waits for it, so it is made of the work as it is on screen.
  function keepWork() {
    clearTimeout(keepTimer.current);
    keeping.current = keeping.current.then(async () => {
      const { frames: changed, versions, layout, layoutVersion } = dirtyWork(store);
      if (!versions.size && !layout) return;
      setKeep((was) => ({ ...was, state: "keeping" }));
      try {
        const answer = await api.edit.keep(changed, stage.revision, layout);
        versions.forEach((version, f) => (f.kept = version));
        if (layout) store.layout.kept = layoutVersion;
        store.keptAt = answer.at;
        setKeep({ state: "kept", at: answer.at });
      } catch (error) {
        setKeep({ state: "failed", error: error.message || String(error) });
      }
    });
    return keeping.current;
  }

  const keepSoon = () => {
    clearTimeout(keepTimer.current);
    keepTimer.current = setTimeout(keepWork, 600);
  };

  return { keep, keepWork, keepSoon };
}
