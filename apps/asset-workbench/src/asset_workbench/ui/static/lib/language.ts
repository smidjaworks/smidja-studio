// Choosing the page's language: kept in this port's storage (lib/i18n.js reads it before any
// module runs) and on the server, for a page served on another port. docs/spec/i18n.md.

import { STORE_KEY, known, language, type Language } from "./i18n.js";
import { flushPrefs, pref, setPref } from "./prefs.js";

const PREF = "language";

function keepHere(id: Language): void {
  try {
    localStorage.setItem(STORE_KEY, id);
  } catch (error) {
    /* blocked storage: the server's copy still holds it */
  }
}

// Another language: kept here and on the server (for a page served on another port), then the
// page reloads in it.
export function setLanguage(id: Language): void {
  if (!known(id) || id === language) return;
  setPref(PREF, id, { scope: "global" });
  keepHere(id);
  flushPrefs().finally(() => location.reload());
}

// The language chosen last, wherever the page was served from: this port's storage may not have
// it. Called once the server's choices are read; reloads when they differ from this load's.
export function applyRememberedLanguage(): void {
  const saved = pref<Language | null>(PREF, null, known);
  if (saved && saved !== language) {
    keepHere(saved);
    location.reload();
  }
}
