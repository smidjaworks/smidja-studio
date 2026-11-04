// Whether ComfyUI answers, asked of the server (GET /comfy/health) every few seconds for the
// whole page, so the title bar and every step that renders say the same thing. Asked more often
// while it is down, so it turns green soon after ComfyUI starts; not asked while the tab is
// hidden, and asked at once when it shows again. `ok` is null until the first answer, and an
// unknown state warns of nothing.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { errorText } from "../lib/i18n.js";
import { useRecheckOnVisible } from "../lib/hooks.js";

const UP_MS = 15000;
const DOWN_MS = 5000;

// What the last answer said; `error` is its sentence, in the person's language.
type Health = { ok: boolean | null; host: string; error: string; version?: string | null; ms?: number };
export type ComfyHealth = Health & { checking: boolean; recheck: () => void };

const ComfyContext = createContext<ComfyHealth | null>(null);

// The ask itself: one at a time, and `asked` counts answers, so a failed ask still sets the next one.
function useComfyCheck() {
  const [health, setHealth] = useState<Health>({ ok: null, host: "", error: "", version: null });
  const [isChecking, setChecking] = useState(false);
  const [asked, setAsked] = useState(0);
  const isAsking = useRef(false);
  const check = useCallback(async (force = false) => {
    if (isAsking.current) return;
    isAsking.current = true;
    setChecking(true);
    try {
      // error is the Error object; what the page shows is its sentence, in the person's language.
      const answer = await api.comfy.health(force);
      setHealth({ ...answer, error: errorText(answer.error) });
    } catch {
      // The workbench's own server not answering is not ComfyUI's state; keep what was known.
    } finally {
      isAsking.current = false;
      setChecking(false);
      setAsked((count) => count + 1);
    }
  }, []);
  return { health, isChecking, asked, check };
}

type ComfyHealthProviderProps = { children: Children };

export function ComfyHealthProvider({ children }: ComfyHealthProviderProps): JSX.Element {
  const { health, isChecking, asked, check } = useComfyCheck();
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  useEffect(() => {
    if (document.hidden) return undefined;
    timer.current = setTimeout(() => check(), asked === 0 ? 0 : health.ok ? UP_MS : DOWN_MS);
    return () => clearTimeout(timer.current);
  }, [asked, check]); // health is read as it was after the last ask

  useRecheckOnVisible(check);

  const recheck = useCallback(() => check(true), [check]);
  return <ComfyContext.Provider value={{ ...health, checking: isChecking, recheck }}>{children}</ComfyContext.Provider>;
}

const UNKNOWN: ComfyHealth = { ok: null, host: "", error: "", version: null, checking: false, recheck() {} };

// `{ ok, host, version, error, checking, recheck }`; `recheck()` asks ComfyUI now.
export function useComfyHealth(): ComfyHealth {
  return useContext(ComfyContext) || UNKNOWN;
}
