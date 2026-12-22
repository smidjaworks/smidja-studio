// The start's cover (index.html's #boot, TODO 2026-12-22, 1): the desktop window's splash continued
// while app.js and its modules load and the shell reads what it opens on. The shell ends it once it
// knows whether a game is open (app/app_shell.tsx), whatever the answer, so a place's own empty or
// failed state is what shows next; index.html takes it away at once on an error before then.

import { useEffect } from "../vendor/hooks.module.js";

const FADE_MS = 400; // past the .25s fade, for a window where no transitionend comes

// The cover faded out, then taken out of the page.
export function endBoot(): void {
  const cover = document.getElementById("boot");
  if (!cover || cover.classList.contains("gone")) return;
  cover.classList.add("gone");
  window.setTimeout(() => cover.remove(), FADE_MS);
}

// Ends the cover the first time `isReady` is true.
export function useBootEnd(isReady: boolean): void {
  useEffect(() => { if (isReady) endBoot(); }, [isReady]);
}
