// Which version this is and whether a newer one is out (update check canvas 2026-10-28, A + B2),
// asked of the server once the page is up and again every few hours; the server only asks the
// release feed when the check setting says it is time. The status bar's icon (app/status_feeds.ts),
// the one toast per version (app/update_notices.ts) and settings › updates (panels/settings/) read the same answer. While
// the setup downloads, its progress is asked for a few times a second.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useState } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import * as api from "../lib/api.js";

const AGAIN_MS = 3 * 60 * 60 * 1000;
const PROGRESS_MS = 400;

export type UpdateStatus = Schema<"UpdateStatus">;
type Call<Args extends unknown[]> = (...args: Args) => Promise<UpdateStatus>;
// An action as the page holds it: without a provider it answers null.
type Act<Args extends unknown[]> = (...args: Args) => Promise<UpdateStatus | null>;

// `status` is GET /updates's answer, null until the first; each action answers the new status,
// and throws what the server refused for the caller to show.
export type Updates = {
  status: UpdateStatus | null;
  read: (auto?: boolean) => Promise<void>;
  check: Act<[]>;
  skip: Act<[version: string]>;
  unskip: Act<[]>;
  seenUpdated: Act<[]>;
  download: Act<[]>;
  cancel: Act<[]>;
  install: () => Promise<unknown>;
};

const UpdatesContext = createContext<Updates | null>(null);

// The status, read now and every few hours, and a few times a second while the setup downloads.
function useUpdateStatus() {
  const [status, setStatus] = useState<UpdateStatus | null>(null);
  const read = useCallback((auto = false) => api.updates.read(auto).then(setStatus, () => {}), []);
  useEffect(() => {
    read(true);
    const timer = setInterval(() => read(true), AGAIN_MS);
    return () => clearInterval(timer);
  }, [read]);

  const isDownloading = status?.download?.state === "downloading";
  useEffect(() => {
    if (!isDownloading) return undefined;
    const timer = setInterval(() => read(), PROGRESS_MS);
    return () => clearInterval(timer);
  }, [isDownloading, read]);
  return { status, setStatus, read };
}

type UpdatesProviderProps = { children: Children };

export function UpdatesProvider({ children }: UpdatesProviderProps): JSX.Element {
  const { status, setStatus, read } = useUpdateStatus();
  // Each answers the new status, and throws what the server refused for the caller to show.
  const act = <Args extends unknown[]>(call: Call<Args>): Call<Args> => (...args: Args) =>
    call(...args).then((answer) => { setStatus(answer); return answer; });
  const value: Updates = {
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
  return <UpdatesContext.Provider value={value}>{children}</UpdatesContext.Provider>;
}

const NONE: Updates = {
  status: null, read: async () => {}, check: async () => null, skip: async () => null, unskip: async () => null,
  seenUpdated: async () => null, download: async () => null, cancel: async () => null, install: async () => null,
};

// `{ status, read, check, skip, unskip, seenUpdated, download, cancel, install }`.
export function useUpdates(): Updates {
  return useContext(UpdatesContext) || NONE;
}

// The version the toast told of, and the one settings › updates was opened on (the gear's dot).
export const UPDATE_TOLD_PREF = "updates.told";
export const UPDATE_SEEN_PREF = "updates.seen";

// The newer version on offer, or null: out and not skipped.
export const offered = (status: UpdateStatus | null | undefined): Schema<"Release"> | null =>
  (status?.state === "out" ? status.latest : null);
