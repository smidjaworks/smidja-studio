"use strict";

// Whether ComfyUI answers, asked of the server (GET /comfy/health) every few seconds for the
// whole page, so the title bar and every step that renders say the same thing. Asked more often
// while it is down, so it turns green soon after ComfyUI starts; not asked while the tab is
// hidden, and asked at once when it shows again. `ok` is null until the first answer, and an
// unknown state warns of nothing.

import { createContext } from "../vendor/preact.module.js";
import { useCallback, useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { errorText } from "../lib/i18n.js";

const UP_MS = 15000;
const DOWN_MS = 5000;

const ComfyContext = createContext(null);

export function ComfyHealthProvider({ children }) {
  const [health, setHealth] = useState({ ok: null, host: "", error: "", version: null });
  const [checking, setChecking] = useState(false);
  const [asked, setAsked] = useState(0); // counts answers, so a failed ask still sets the next one
  const timer = useRef(null);
  const asking = useRef(false);

  const check = useCallback(async (force = false) => {
    if (asking.current) return;
    asking.current = true;
    setChecking(true);
    try {
      // error is the Error object; what the page shows is its sentence, in the person's language.
      const answer = await api.comfy.health(force);
      setHealth({ ...answer, error: errorText(answer.error) });
    } catch {
      // The workbench's own server not answering is not ComfyUI's state; keep what was known.
    } finally {
      asking.current = false;
      setChecking(false);
      setAsked((n) => n + 1);
    }
  }, []);

  useEffect(() => {
    if (document.hidden) return undefined;
    timer.current = setTimeout(() => check(), asked === 0 ? 0 : health.ok ? UP_MS : DOWN_MS);
    return () => clearTimeout(timer.current);
  }, [asked, check]); // health is read as it was after the last ask

  useEffect(() => {
    const shown = () => { if (!document.hidden) check(); };
    document.addEventListener("visibilitychange", shown);
    return () => document.removeEventListener("visibilitychange", shown);
  }, [check]);

  const recheck = useCallback(() => check(true), [check]);
  return html`<${ComfyContext.Provider} value=${{ ...health, checking, recheck }}>${children}<//>`;
}

const UNKNOWN = { ok: null, host: "", error: "", version: null, checking: false, recheck() {} };

// `{ ok, host, version, error, checking, recheck }`; `recheck()` asks ComfyUI now.
export function useComfyHealth() {
  return useContext(ComfyContext) || UNKNOWN;
}
