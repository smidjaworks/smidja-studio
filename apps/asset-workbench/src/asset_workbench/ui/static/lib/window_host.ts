// How the page reaches the desktop window it is shown in, one finder per window engine (ADR 0010).
// Each engine hands the page its own way to post a message: WebView2 (the Windows window) gives
// `chrome.webview`. A window on another system adds its engine's finder here, and nothing else in
// the page changes: lib/shell.ts speaks to whichever host was found. In a browser none is found.

export type WindowHost = { postMessage(message: string): void };

type HostFinder = (page: Window) => WindowHost | null;

// WebView2, the window on Windows.
const webView2: HostFinder = (page) =>
  (page as unknown as { chrome?: { webview?: WindowHost } }).chrome?.webview ?? null;

const FINDERS: readonly HostFinder[] = [webView2];

// The window this page is shown in, or null in a browser.
export function findWindowHost(page: Window | undefined): WindowHost | null {
  if (page === undefined) return null;
  for (const find of FINDERS) {
    const host = find(page);
    if (host) return host;
  }
  return null;
}
