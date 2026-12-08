// The desktop window's frame, drawn by the page (desktop look canvas 2026-12-04, T5): the window
// has no Windows caption, so the title bar is its caption. What a caption does is asked of the
// window as plain messages (lib/shell.ts posts them; the shell's internal/frame reads them):
//
//   window:minimise   window:maximise (maximise, or restore when maximised)   window:close
//   window:drag       from a press on the caption, once the pointer moves with the button held
//   window:resize:<edge>   from a press within a few pixels of the window's edge (n, ne, e, …)
//
// The caption is what wears `--wails-draggable: drag` (Wails' own name for it; the title bar in
// the window, `html.in-window .title-bar`), a control in it `no-drag`. A double-click there
// maximises or restores. The edges resize only while the window is not maximised. In a browser
// none of this runs.

import { useEffect, useState } from "../vendor/hooks.module.js";

export type WindowAsk = "minimise" | "maximise" | "close" | "drag" | `resize:${Edge}`;
export type Edge = "n" | "ne" | "e" | "se" | "s" | "sw" | "w" | "nw";

type Post = (message: string) => void;

// How near the edge (CSS pixels) a press resizes, and how far along it a corner reaches.
const EDGE = 5;
const CORNER = 12;

const CURSORS: Record<Edge, string> = {
  n: "ns-resize", s: "ns-resize", e: "ew-resize", w: "ew-resize",
  ne: "nesw-resize", sw: "nesw-resize", nw: "nwse-resize", se: "nwse-resize",
};

// Whether the window fills its screen's work area: a maximised frameless window does.
export const isMaximised = (): boolean =>
  window.outerWidth >= screen.availWidth && window.outerHeight >= screen.availHeight;

// The edge a point is on, or null: corners first, then the sides.
export function edgeAt(x: number, y: number, width: number, height: number): Edge | null {
  const vertical = y < CORNER ? "n" : y >= height - CORNER ? "s" : "";
  const horizontal = x < CORNER ? "w" : x >= width - CORNER ? "e" : "";
  if (vertical && horizontal) return `${vertical}${horizontal}` as Edge;
  if (y < EDGE) return "n";
  if (y >= height - EDGE) return "s";
  if (x < EDGE) return "w";
  return x >= width - EDGE ? "e" : null;
}

// Only the very rim resizes; a corner's reach runs along the rim, not into the page.
function rimEdge(event: MouseEvent): Edge | null {
  const { clientX: x, clientY: y } = event;
  const width = window.innerWidth;
  const height = window.innerHeight;
  const onRim = x < EDGE || y < EDGE || x >= width - EDGE || y >= height - EDGE;
  return onRim && !isMaximised() ? edgeAt(x, y, width, height) : null;
}

function followEdges(post: Post): void {
  let edge: Edge | null = null;
  const root = document.documentElement;
  window.addEventListener("mousemove", (event) => {
    const now = event.buttons ? edge : rimEdge(event);
    if (now !== edge) root.style.cursor = now ? CURSORS[now] : "";
    edge = now;
  }, true);
  window.addEventListener("mousedown", (event) => {
    if (event.button !== 0 || !edge) return;
    event.preventDefault();
    event.stopPropagation();
    post(`window:resize:${edge}`);
  }, true);
}

const isCaption = (target: EventTarget | null): boolean =>
  target instanceof Element && getComputedStyle(target).getPropertyValue("--wails-draggable").trim() === "drag";

// How far (CSS pixels) a press on the caption moves before it is a drag: Windows' own 4.
const DRAG_START = 4;

// A press on the caption is armed; a move past DRAG_START with the button still held starts the
// drag, so a click or a double-click on the caption stays one, a shaky hand's too.
function dragFromCaption(post: Post): void {
  let pressedAt: { x: number; y: number } | null = null;
  window.addEventListener("mousedown", (event) => {
    pressedAt = event.button === 0 && isCaption(event.target) ? { x: event.screenX, y: event.screenY } : null;
  });
  window.addEventListener("mouseup", () => { pressedAt = null; });
  window.addEventListener("mousemove", (event) => {
    if (!pressedAt || !(event.buttons & 1)) return;
    if (Math.abs(event.screenX - pressedAt.x) < DRAG_START && Math.abs(event.screenY - pressedAt.y) < DRAG_START) return;
    pressedAt = null;
    post("window:drag");
  });
  window.addEventListener("dblclick", (event) => {
    if (event.button === 0 && isCaption(event.target)) post("window:maximise");
  });
}

// The caption's drag and the edges' resize, for the page in the window.
export function startWindowFrame(post: Post): void {
  document.documentElement.classList.add("in-window");
  followEdges(post);
  dragFromCaption(post);
}

// Whether the window is maximised now, followed as it changes size (the maximise button's glyph).
export function useMaximised(): boolean {
  const [maximised, setMaximised] = useState(isMaximised);
  useEffect(() => {
    const follow = (): void => setMaximised(isMaximised());
    window.addEventListener("resize", follow);
    return () => window.removeEventListener("resize", follow);
  }, []);
  return maximised;
}
