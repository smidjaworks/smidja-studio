// How the page reaches the desktop window it is shown in, one finder per window engine (ADR 0010).
// Each engine hands the page its own way to post a message: WebView2 (the Windows window) gives
// `chrome.webview`, WebKitGTK (the Linux window) `webkit.messageHandlers.external`. A window on
// another system adds its engine's finder here, and nothing else in the page changes: lib/shell.ts
// speaks to whichever host was found. In a browser none is found. The shell's own pages
// (apps/desktop-shell's splash.html and failed.html) carry the same finders inline.

export type WindowHost = { postMessage(message: string): void };

type HostFinder = (page: Window) => WindowHost | null;

// WebView2, the window on Windows.
const webView2: HostFinder = (page) =>
  (page as unknown as { chrome?: { webview?: WindowHost } }).chrome?.webview ?? null;

// WebKitGTK, the Linux window. It tells the window nothing of which frame posted, so only the top
// document finds it: the window takes every message as its top document's (internal/page).
const webKitGtk: HostFinder = (page) => {
  if (page !== page.top) return null;
  const webkit = (page as unknown as { webkit?: { messageHandlers?: { external?: WindowHost } } }).webkit;
  const external = webkit?.messageHandlers?.external;
  return external && typeof external.postMessage === "function" ? external : null;
};

// Each engine by the name about gives it (settings › about).
const FINDERS: readonly [engine: string, find: HostFinder][] = [["WebView2", webView2], ["WebKitGTK", webKitGtk]];

type FoundWindow = { engine: string; host: WindowHost };

// The window this page is shown in, or null in a browser.
export function findWindow(page: Window | undefined): FoundWindow | null {
  if (page === undefined) return null;
  for (const [engine, find] of FINDERS) {
    const host = find(page);
    if (host) return { engine, host };
  }
  return null;
}
