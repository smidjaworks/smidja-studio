// Whether each connection still answers, as the server's checks last found (GET /checks; the
// server asks each on its own interval, docs/spec/checks.md). Read every few seconds for the whole
// page, as state/comfy.tsx reads ComfyUI, and not while the tab is hidden: settings › connections
// draws each check's interval and last answer, the title bar's status panel has a row for each
// (app/status_feeds.ts), and a watched check that stops answering, or answers again, is said
// once in a toast. Whoever keeps what a check writes (the settings: llm_tested, which the model's
// state reads) hears each new answer with `onCheckAnswered`.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import type { Toaster } from "../ui/banner.js";
import { errorText, t } from "../lib/i18n.js";
import { useRecheckOnVisible } from "../lib/hooks.js";
import { openSettings } from "../lib/settings_link.js";

export type CheckState = Schema<"CheckState">;

const READ_MS = 10000;
// While the server is asking one (they are all asked as it starts), its answer is read soon after.
const READ_SOON_MS = 1500;

// What the page calls a check: its section's name for the workbench's own, else the server's label.
const NAMES: Record<string, () => string> = { comfyui: () => "ComfyUI", llm: () => t("LLM"), web_search: () => t("web search") };
export const checkName = (check: CheckState): string => NAMES[check.id]?.() ?? check.label;

// Why its last run found no answer, in the person's language when the server gave a code.
export const checkReason = (check: CheckState): string =>
  (check.last?.error ? errorText(check.last.error) : check.last?.message) || t("no answer");

// An interval as settings › connections' select and the status panel name it: only at start, every
// minute, every 5 min, every hour.
export function everyName(minutes: number): string {
  if (minutes === 0) return t("only at start");
  if (minutes === 1) return t("every minute");
  return minutes === 60 ? t("every hour") : t("every {n} min", { n: minutes });
}

const answeredListeners = new Set<(check: CheckState) => void>();

// `hear(check)` each time a check has a new answer; answers the way to stop hearing.
export function onCheckAnswered(hear: (check: CheckState) => void): () => void {
  answeredListeners.add(hear);
  return () => { answeredListeners.delete(hear); };
}

export type Checks = {
  checks: CheckState[];
  intervals: number[];
  asking: Set<string>;
  runNow: (id: string) => Promise<void>;
  setEvery: (id: string, every: number) => Promise<void>;
};

const ChecksContext = createContext<Checks | null>(null);

// A watched check that stopped answering, or answers again: said once, the toast keyed by check.
function sayChange(showBanner: Toaster, check: CheckState, wasOk: boolean | undefined): void {
  const key = `check:${check.id}`;
  const name = checkName(check);
  if (check.last?.ok === false && wasOk !== false && check.every > 0) {
    showBanner.warn(t("{name} does not answer: {reason}", { name, reason: checkReason(check) }),
      { key, action: { label: t("settings › connections…"), onClick: () => openSettings("connections") } });
  } else if (check.last?.ok && wasOk === false) {
    showBanner.done(t("{name} answers again.", { name }), { key });
  }
}

// What changed since the last read: each new answer is heard, and said when its state flipped.
function useAnswers() {
  const showBanner = useBanner();
  const seen = useRef(new Map<string, { at: string; ok: boolean }>());
  return useCallback((checks: CheckState[]) => {
    for (const check of checks) {
      const before = seen.current.get(check.id);
      if (!check.last || before?.at === check.last.at) continue;
      seen.current.set(check.id, { at: check.last.at, ok: check.last.ok });
      sayChange(showBanner, check, before?.ok);
      for (const hear of answeredListeners) hear(check);
    }
  }, []);
}

function useChecksRead() {
  const [state, setState] = useState<{ checks: CheckState[]; intervals: number[] }>({ checks: [], intervals: [] });
  const [asked, setAsked] = useState(0);
  const heard = useAnswers();
  const read = useCallback(async () => {
    try {
      const answer = await api.checks.list();
      setState(answer);
      heard(answer.checks);
    } catch {
      // The server not answering is said by state/server.tsx, not as a check.
    } finally {
      setAsked((count) => count + 1);
    }
  }, []);
  return { ...state, asked, read, setState, heard };
}

type ChecksProviderProps = { children: Children };

export function ChecksProvider({ children }: ChecksProviderProps): JSX.Element {
  const { checks, intervals, asked, read, setState, heard } = useChecksRead();
  const [asking, setAsking] = useState<Set<string>>(new Set());
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => {
    if (document.hidden) return undefined;
    timer.current = setTimeout(() => read(), asked === 0 ? 0 : checks.some((check) => check.running) ? READ_SOON_MS : READ_MS);
    return () => clearTimeout(timer.current);
  }, [asked, read]);
  useRecheckOnVisible(read);
  const changed = (answer: CheckState): void => {
    setState((now) => ({ ...now, checks: now.checks.map((check) => (check.id === answer.id ? answer : check)) }));
    heard([answer]);
  };
  const flag = (id: string, isOn: boolean): void => setAsking((now) => {
    const next = new Set(now);
    if (isOn) next.add(id); else next.delete(id);
    return next;
  });
  const runNow = (id: string): Promise<void> => {
    flag(id, true);
    return api.checks.run(id).then(changed).finally(() => flag(id, false));
  };
  const setEvery = (id: string, every: number): Promise<void> => api.checks.setEvery(id, every).then(changed);
  return <ChecksContext.Provider value={{ checks, intervals, asking, runNow, setEvery }}>{children}</ChecksContext.Provider>;
}

const NONE: Checks = { checks: [], intervals: [], asking: new Set(), runNow: async () => {}, setEvery: async () => {} };

// `{ checks, intervals, asking, runNow, setEvery }`, for the whole page.
export function useChecks(): Checks {
  return useContext(ChecksContext) || NONE;
}
