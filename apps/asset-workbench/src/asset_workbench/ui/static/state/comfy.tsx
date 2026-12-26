// Whether ComfyUI answers, asked of the server (GET /comfy/health) every few seconds for the
// whole page, so the title bar and every step that renders say the same thing. Asked more often
// while it is down, so it turns green soon after ComfyUI starts; not asked while the tab is
// hidden, and asked at once when it shows again. `ok` is null until the first answer, and an
// unknown state warns of nothing. A hosted ComfyUI that would not take the key answers, so it is
// not called offline: `code` says so, and `downWord` what to call it. That is the host in use;
// work that goes to another saved one (its pipeline runs there, or it was asked for) is judged by
// that one (state/comfy_hosts.tsx): give `useComfyHealth` and `useComfyDown` where it goes.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useRef, useState } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { errorText, t } from "../lib/i18n.js";
import { usePolling } from "../lib/hooks.js";
import { hostFor, useComfyHosts } from "./comfy_hosts.js";
import type { ComfyHostNow, ComfyTarget } from "./comfy_hosts.js";

const UP_MS = 15000;
const DOWN_MS = 5000;

// What the last answer said; `error` is its sentence, in the person's language, and `code` its
// code.
type Health = { ok: boolean | null; host: string; error: string; code?: string; version?: string | null; ms?: number };
type InUse = Health & { checking: boolean; recheck: () => void };
// `name` is the saved host's when it is not the one in use, null for that one.
export type ComfyHealth = InUse & { name: string | null };

const ComfyContext = createContext<InUse | null>(null);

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
      setHealth({ ...answer, error: errorText(answer.error), code: answer.error?.code });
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
  usePolling(check, asked, asked === 0 ? 0 : health.ok ? UP_MS : DOWN_MS);
  const recheck = useCallback(() => check(true), [check]);
  return <ComfyContext.Provider value={{ ...health, checking: isChecking, recheck }}>{children}</ComfyContext.Provider>;
}

// Whether a failed answer's code says the host would not take the key (a wrong one, or none).
export const isKeyTrouble = (code: string | undefined): boolean => code === "comfy.key_refused" || code === "comfy.key_needed";

// What to call a ComfyUI that failed to answer well: `plain` ("offline", "not reachable"), but
// for one that answers and would not take the key.
export function downWord(code: string | undefined, plain: string): string {
  return code === "comfy.key_refused" ? t("key refused") : code === "comfy.key_needed" ? t("needs a key") : plain;
}

const UNKNOWN: InUse = { ok: null, host: "", error: "", version: null, checking: false, recheck() {} };

// What the last answer of a saved host said, as the host in use's is held here.
export const healthOf = ({ health, url }: ComfyHostNow): Health =>
  (health ? { ...health, error: errorText(health.error), code: health.error?.code } : { ok: null, host: url, error: "" });

// `{ ok, host, version, error, name, checking, recheck }` of the ComfyUI work goes to: the one in
// use, or the one its `pipeline` runs on, or the `host` asked for. `recheck()` asks it now.
export function useComfyHealth(to: ComfyTarget = {}): ComfyHealth {
  const inUse = useContext(ComfyContext) || UNKNOWN;
  const { hosts, isChecking, recheck } = useComfyHosts();
  const host = hostFor(hosts, to);
  if (!host || host.in_use) return { ...inUse, name: null };
  return { ...healthOf(host), name: host.name, checking: isChecking, recheck: () => recheck(host.id) };
}

// Whether that ComfyUI is known not to answer (or not to take the key): a render action is off
// while it is, beside the notice that says why (shared/comfy_status.tsx). Unknown is not down.
export function useComfyDown(to: ComfyTarget = {}): boolean {
  return useComfyHealth(to).ok === false;
}
