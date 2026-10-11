"use strict";

// Renders that were waiting their turn when the page went away. The progress layer files
// each render it has to hold in line in the project (see `opts.again` in progress.js) and
// takes it off when it starts or is cancelled, so what is left on a fresh page is exactly
// the renders that never got their turn. This offers them back: run them again, in order,
// or throw them away.

import { useCallback, useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useIsLive, useProgress } from "./progress.js";

// `projectKey` changes when another project is opened, so the list is read for that one.
// `onSettled()` runs after each resumed render ends, for the page to read its data again;
// `onFailed(error)` for one that failed (a cancelled one is not a failure).
export function useWaitingRenders(projectKey, { onSettled, onFailed } = {}) {
  const track = useProgress();
  const isLive = useIsLive();
  const [left, setLeft] = useState([]);

  useEffect(() => {
    setLeft([]);
    if (!projectKey) return undefined;
    let current = true;
    // One this page is itself holding in line is not a leftover; it is already being followed.
    api.generate.waiting()
      .then((data) => { if (current) setLeft(data.waiting.filter((e) => !isLive(e.id))); })
      .catch(() => {});
    return () => { current = false; };
  }, [projectKey]);

  const discard = useCallback(() => {
    setLeft([]);
    api.generate.dropWaiting().catch(() => {});
  }, []);

  const resume = useCallback(() => {
    const list = left;
    setLeft([]);
    // Cleared first: each render below files itself again if it has to wait, and a clear that
    // arrived after those would take them off the file.
    return api.generate.dropWaiting().catch(() => {}).then(() => {
      for (const entry of list) {
        track(entry.label || "rendering", (id) => api.generate.again(entry.kind, entry.body, id),
          { stage: "generate", exclusive: "render", again: { kind: entry.kind, body: entry.body } })
          .then(() => onSettled && onSettled())
          .catch((error) => {
            if (!error.cancelled && onFailed) onFailed(error);
            if (onSettled) onSettled();
          });
      }
    });
  }, [left, track, onSettled, onFailed]);

  return { left, resume, discard };
}
