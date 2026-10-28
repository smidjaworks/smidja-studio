"use strict";

// Which version this is and whether a newer one is out (update check canvas 2026-10-28, A + B2),
// asked of the server once the page is up and again every few hours; the server only asks the
// release feed when the check setting says it is time. The gear's dot and the one toast per
// version (app.js) and settings › updates (panels/updates.js) read the same answer. While the
// setup downloads, its progress is asked for a few times a second.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";

const AGAIN_MS = 3 * 60 * 60 * 1000;
const PROGRESS_MS = 400;

const UpdatesContext = createContext(null);

export function UpdatesProvider({ children }) {
  const [status, setStatus] = useState(null);

  const read = useCallback((auto = false) => api.updates.read(auto).then(setStatus, () => {}), []);
  useEffect(() => {
    read(true);
    const timer = setInterval(() => read(true), AGAIN_MS);
    return () => clearInterval(timer);
  }, [read]);

  const downloading = status?.download?.state === "downloading";
  useEffect(() => {
    if (!downloading) return undefined;
    const timer = setInterval(() => read(), PROGRESS_MS);
    return () => clearInterval(timer);
  }, [downloading, read]);

  // Each answers the new status, and throws what the server refused for the caller to show.
  const act = useCallback((call) => (...args) => call(...args).then((answer) => { setStatus(answer); return answer; }), []);
  const value = {
    status,
    read,
    check: act(api.updates.check),
    skip: act(api.updates.skip),
    unskip: act(api.updates.unskip),
    seenUpdated: act(api.updates.seenUpdated),
    download: act(api.updates.download),
    cancel: act(api.updates.cancel),
    install: api.updates.install,
  };
  return html`<${UpdatesContext.Provider} value=${value}>${children}<//>`;
}

const NONE = {
  status: null, read() {}, check: async () => null, skip: async () => null, unskip: async () => null,
  seenUpdated: async () => null, download: async () => null, cancel: async () => null, install: async () => null,
};

// `{ status, read, check, skip, unskip, seenUpdated, download, cancel, install }`; status is
// GET /updates's answer, null until the first.
export function useUpdates() {
  return useContext(UpdatesContext) || NONE;
}

// The version the toast told of, and the one settings › updates was opened on (the gear's dot).
export const UPDATE_TOLD_PREF = "updates.told";
export const UPDATE_SEEN_PREF = "updates.seen";

// The newer version on offer, or null: out and not skipped.
export const offered = (status) => (status?.state === "out" ? status.latest : null);
