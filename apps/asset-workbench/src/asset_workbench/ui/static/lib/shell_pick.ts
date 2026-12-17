// A folder or a file picked in the system's own file window, which only the desktop window can show
// (a page is never told where on the disk a file it was given is). The page posts
// `pick:{id, title, start, files, kind}` and the window answers with a `smidja:picked` event,
// {id, path}, its path empty when nothing was picked (apps/desktop-shell, internal/pick). In a
// browser there is no such window: the caller shows the folder list (shared/folder_browser.tsx).

import { inDesktopWindow, postToWindow } from "./shell.js";

// `files` is the endings a file may have (none: a folder is picked), `kind` what they are called in
// the window's filter, `start` the path to open at.
export type PickAsk = { title: string; start?: string; files?: string[]; kind?: string };

type Picked = { id: string; path: string };

const waiting = new Map<string, (path: string | null) => void>();
let isListening = false;

function listen(): void {
  if (isListening) return;
  isListening = true;
  window.addEventListener("smidja:picked", (event) => {
    const { id, path } = (event as CustomEvent<Picked>).detail;
    waiting.get(id)?.(path || null);
    waiting.delete(id);
  });
}

// The path picked, or null when the window was cancelled. Only inside the desktop window.
export function pickPath(ask: PickAsk): Promise<string | null> {
  if (!inDesktopWindow()) return Promise.resolve(null);
  listen();
  // The time in the id: an answer to the page before a reload is nobody's.
  const id = `${Date.now()}-${waiting.size}`;
  return new Promise((resolve) => {
    waiting.set(id, resolve);
    postToWindow("pick:" + JSON.stringify({ id, ...ask }));
  });
}
