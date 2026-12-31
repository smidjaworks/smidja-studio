// The page inside the desktop window (apps/desktop-shell: a WebView2 on Windows, a WebKitGTK view
// on Linux, that loads this server's address). There a link meant for a new window (`target="_blank"`, `window.open`), or to another
// site, goes to the user's own browser; WebView2's own right-click menu (back, reload, save as,
// print) shows only where text is edited or selected, and a file dropped outside a drop well is
// refused rather than opened in place of the page (lib/window_guards.ts). The window is told whether closing it now would throw away work only this
// page holds (lib/unsaved.ts), so it can ask first, and it is told the theme painted, so its
// frame wears the same colours. The window has no Windows caption: the page's title bar is its
// caption, and what a caption does (minimise, maximise, close, drag, resize at the edges) the
// page asks of the window (lib/window_frame.ts). In a browser none of this runs: only a window
// hands the page a host to post to (lib/window_host.ts). The messages are plain strings, read in the shell's
// `internal/page`, `internal/look` and `internal/frame` packages: `open:<url>`, `unsaved:1`,
// `unsaved:0`, `theme:<dark|light>:<--bg-app>:<--bg-bar>:<--text-primary>:<--border-strong>`,
// `window:<minimise|maximise|close|drag>`, `window:resize:<edge>`, and `pick:<json>` for a folder or
// a file picked in the system's own window (shell_pick.ts), the one message the window answers.
// A window per game (ADR 0009): `game:open:<id>` shows that game's window or makes one,
// `game:here:<id>` tells the window that sent it that it shows that game now, `game:games`
// shows the games window, and `game:shows:<id>` (no id for the games page) says the page moved to
// another game by itself, a folder opened in it; the shell's `internal/windows` reads them.

import { addressGame, onShownGame } from "./api.js";
import { holdsUnsaved } from "./unsaved.js";
import { guardWindow } from "./window_guards.js";
import { startWindowFrame } from "./window_frame.js";
import type { WindowAsk } from "./window_frame.js";
import { findWindow } from "./window_host.js";
import type { WindowHost } from "./window_host.js";

const found = findWindow(typeof window === "undefined" ? undefined : window);
const host: WindowHost | null = found?.host ?? null;

export const inDesktopWindow = (): boolean => host !== null;

// The engine the desktop window draws the page with (WebView2, WebKitGTK); null in a browser.
export const windowEngine = (): string | null => found?.engine ?? null;

// A message only the desktop window hears (shell_pick.ts's); nothing in a browser.
export function postToWindow(message: string): void {
  host?.postMessage(message);
}

// The game `id` in a window of its own: shown when it has one, made otherwise.
export function openGameWindow(id: string): void {
  host?.postMessage(`game:open:${id}`);
}

// This window shows the game `id` from now on: the shell loads its page here. The caller covers this
// one meanwhile (lib/boot.ts), unless the game has a window already, which is shown instead.
export function loadGameHere(id: string): void {
  host?.postMessage(`game:here:${id}`);
}

// The games window, every game as a card.
export function showGamesWindow(): void {
  host?.postMessage("game:games");
}

// Asks the window for what its caption does (the title bar's window buttons); nothing in a browser.
export function askWindow(ask: WindowAsk): void {
  host?.postMessage(`window:${ask}`);
}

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

// A link that would leave the page: one for a new window, or one to another site, which would
// otherwise take the whole window away from the workbench.
function leavingLink(target: EventTarget | null): HTMLAnchorElement | null {
  const link = (target as Element | null)?.closest?.("a[href]");
  if (!(link instanceof HTMLAnchorElement) || link.hasAttribute("download")) return null;
  return link.target === "_blank" || new URL(link.href, location.href).origin !== location.origin ? link : null;
}

// Ctrl, Shift or the middle button on a link asks for a new window, which WebView2 would open bare
// (no caption, no shell); the page has one window, so such a link opens in it.
const asksNewWindow = (event: MouseEvent): boolean =>
  event.ctrlKey || event.shiftKey || event.metaKey || event.button === 1;

function sendLeavingLinksOut(): void {
  const pick = (event: MouseEvent) => {
    if (event.defaultPrevented || (event.type === "auxclick" && event.button !== 1)) return;
    const link = leavingLink(event.target);
    if (link) {
      event.preventDefault();
      openInBrowser(link.href);
      return;
    }
    const own = asksNewWindow(event) ? (event.target as Element | null)?.closest?.("a[href]") : null;
    if (!(own instanceof HTMLAnchorElement) || own.hasAttribute("download")) return;
    event.preventDefault();
    location.assign(own.href);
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

// The colours the window's frame takes from the theme painted (style.css's tokens).
const THEME_TOKENS = ["--bg-app", "--bg-bar", "--text-primary", "--border-strong"];

function themeMessage(): string | null {
  const style = getComputedStyle(document.documentElement);
  const colours = THEME_TOKENS.map((token) => style.getPropertyValue(token).trim().toLowerCase());
  if (!colours.every((colour) => /^#[0-9a-f]{6}$/.test(colour))) return null;
  const mode = document.documentElement.dataset.theme === "light" ? "light" : "dark";
  return `theme:${[mode, ...colours].join(":")}`;
}

// Told now and on every change of <html data-theme> (lib/hooks.ts paints it).
function reportTheme(): void {
  let told: string | null = null;
  const tell = () => {
    const message = themeMessage();
    if (!message || message === told || !host) return;
    told = message;
    host.postMessage(message);
  };
  new MutationObserver(tell).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  tell();
}

// The window sends a page to a game itself; it cannot see the page move to another (a folder
// opened in it, Back), so it is told, and finds the game's window by it.
function reportShownGame(): void {
  let told = addressGame();
  const tell = () => {
    const shown = addressGame();
    if (shown === told) return;
    told = shown;
    host?.postMessage(`game:shows:${shown ?? ""}`);
  };
  onShownGame(tell);
  addEventListener("popstate", tell);
}

export function startDesktopWindow(): void {
  if (!host) return;
  sendLeavingLinksOut();
  guardWindow();
  reportShownGame();
  reportUnsaved();
  reportTheme();
  startWindowFrame((message) => host?.postMessage(message));
}
