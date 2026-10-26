"use strict";

// Whether the workbench's own server answers, asked (GET /health) every few seconds for the
// whole page. A run of unanswered asks opens an error toast that stays until the server answers
// again, and then gives way to a short "answers again". Without it a crashed server only shows
// as a "Failed to fetch" after the next click. Not asked while the tab is hidden, and asked at
// once when it shows again.

import { useCallback, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";

const UP_MS = 5000;
const DOWN_MS = 3000;
// A hung server answers nothing; an ask is given up after this.
const ASK_MS = 4000;
// One missed ask is noise (a reload, a slow request); this many in a row is a server gone.
const DOWN_AFTER = 2;

const TOAST_KEY = "server-health";

export const DOWN_TEXT = t("The workbench server is not answering. Start it again; the page picks up where it was.");

export function ServerHealthProvider({ children }) {
  const showBanner = useBanner();
  const [asked, setAsked] = useState(0); // counts asks, so a failed one still sets the next
  const misses = useRef(0);
  const asking = useRef(false);
  // Whether the down toast is up; the toast is keyed, so "answers again" takes its place.
  const toastUp = useRef(false);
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
        toastUp.current = false;
        showBanner.done(t("The workbench server answers again."), { key: TOAST_KEY });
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
  const again = () => { toastUp.current = false; check().then(() => { if (misses.current >= DOWN_AFTER && !toastUp.current) warn(); }); };
  function warn() {
    toastUp.current = true;
    showBanner.error(DOWN_TEXT, { key: TOAST_KEY, action: { label: t("check again"), onClick: again } });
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
