"use strict";

// Whether the workbench's own server answers, asked (GET /health) every few seconds for the
// whole page. A run of unanswered asks opens an error toast that stays until the server answers
// again, and then gives way to a short "answers again". Without it a crashed server only shows
// as a "Failed to fetch" after the next click. Not asked while the tab is hidden, and asked at
// once when it shows again.

import { useCallback, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";

const UP_MS = 5000;
const DOWN_MS = 3000;
// A hung server answers nothing; an ask is given up after this.
const ASK_MS = 4000;
// One missed ask is noise (a reload, a slow request); this many in a row is a server gone.
const DOWN_AFTER = 2;

export const DOWN_TEXT = "The workbench server is not answering. Start it again; the page picks up where it was.";

export function ServerHealthProvider({ children }) {
  const showBanner = useBanner();
  const [asked, setAsked] = useState(0); // counts asks, so a failed one still sets the next
  const misses = useRef(0);
  const asking = useRef(false);
  // The open toast's close, while the server is down and the toast is up.
  const closeToast = useRef(null);
  const down = misses.current >= DOWN_AFTER;

  const check = useCallback(async () => {
    if (asking.current) return;
    asking.current = true;
    try {
      await Promise.race([
        api.health(),
        new Promise((_, reject) => setTimeout(() => reject(new Error("no answer")), ASK_MS)),
      ]);
      if (misses.current >= DOWN_AFTER) {
        if (closeToast.current) closeToast.current();
        closeToast.current = null;
        showBanner("The workbench server answers again.", { kind: "done" });
      }
      misses.current = 0;
    } catch {
      misses.current += 1;
      if (misses.current === DOWN_AFTER) warn();
    } finally {
      asking.current = false;
      setAsked((n) => n + 1);
    }
  }, []);

  // "check again" closes the toast with its click; it opens again if the server still does not answer.
  const again = () => { closeToast.current = null; check().then(() => { if (misses.current >= DOWN_AFTER && !closeToast.current) warn(); }); };
  function warn() {
    closeToast.current = showBanner(DOWN_TEXT, { kind: "error", sticky: true, action: { label: "check again", onClick: again } });
  }

  useEffect(() => {
    if (document.hidden) return undefined;
    const timer = setTimeout(() => check(), asked === 0 ? UP_MS : down ? DOWN_MS : UP_MS);
    return () => clearTimeout(timer);
  }, [asked, check]);

  useEffect(() => {
    const shown = () => { if (!document.hidden) check(); };
    document.addEventListener("visibilitychange", shown);
    return () => document.removeEventListener("visibilitychange", shown);
  }, [check]);

  return children;
}
