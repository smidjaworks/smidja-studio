// The page inside the desktop window (apps/desktop-shell, a WebView2 that loads this server's
// address). There a link meant for a new window (`target="_blank"`, `window.open`) goes to the
// user's own browser, and the window is told whether closing it now would throw away work only
// this page holds (lib/unsaved.ts), so it can ask first. In a browser none of this runs: only
// WebView2 gives the page `chrome.webview`. The messages are plain strings, read in the shell's
// `internal/page` package: `open:<url>`, `unsaved:1`, `unsaved:0`.

import { holdsUnsaved } from "./unsaved.js";

type WindowHost = { postMessage(message: string): void };

const host: WindowHost | null =
  typeof window === "undefined"
    ? null
    : ((window as unknown as { chrome?: { webview?: WindowHost } }).chrome?.webview ?? null);

export const inDesktopWindow = (): boolean => host !== null;

// An address for the user's browser: absolute, and only http(s).
function browserAddress(address: string): string | null {
  try {
    const url = new URL(address, location.href);
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

function openInBrowser(address: string): void {
  const url = browserAddress(address);
  if (url && host) host.postMessage(`open:${url}`);
}

function sendNewWindowLinksOut(): void {
  const pick = (event: MouseEvent) => {
    if (event.defaultPrevented || (event.type === "auxclick" && event.button !== 1)) return;
    const link = (event.target as Element | null)?.closest?.("a[target=_blank][href]");
    if (!(link instanceof HTMLAnchorElement) || link.hasAttribute("download")) return;
    event.preventDefault();
    openInBrowser(link.href);
  };
  document.addEventListener("click", pick);
  document.addEventListener("auxclick", pick);
  window.open = (address?: string | URL) => {
    if (address) openInBrowser(String(address));
    return null;
  };
}

// Told when it changes: at once after the user's own input (which is how work becomes unsaved),
// and every second for what settles later (a save's answer).
function reportUnsaved(): void {
  let told: boolean | null = null;
  const tell = () => {
    const holds = holdsUnsaved();
    if (holds === told || !host) return;
    told = holds;
    host.postMessage(holds ? "unsaved:1" : "unsaved:0");
  };
  for (const kind of ["input", "change", "keyup", "pointerup"]) {
    document.addEventListener(kind, () => queueMicrotask(tell), true);
  }
  setInterval(tell, 1000);
  tell();
}

export function startDesktopWindow(): void {
  if (!host) return;
  sendNewWindowLinksOut();
  reportUnsaved();
}
