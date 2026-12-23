// A page of the guide inside the app (design canvas 2026-11-16, TC; 2026-11-17, T3): an iframe of
// the served page (docs/guide/, which the project site shows too; /guide/ is
// features/core/routes/guide.py), shared by the guide drawer (panels/guide_drawer.tsx) and the
// guide place (panels/guide_place.tsx).
//
// The page is an iframe, not its HTML fetched and drawn here: the docs keep their own stylesheet,
// links between pages, anchors and the guide's clips and script, and nothing of theirs can reach
// the app's styles or keys. Being the same origin, the frame is dressed as it loads: the app's
// theme tokens (the guide uses the same names) set on its root, guide_frame.css hiding the guide's
// bar and foot, links that leave the docs opening a tab, and Escape inside it handed to `onEscape`
// (the drawer closes). It is dressed again when the app's theme changes.
//
// `src` is where it was asked to be; asked again (`asked` goes up) it goes there, or back to the
// section when it is on that page already (it may have scrolled away). Where it is after a load or
// a move inside a page (a link to a section) is told to `onShown`, with the page's name.

import type { JSX, RefObject } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { GUIDE_HOME, placeOfUrl, takeTo } from "../lib/guide_link.js";
import { useLatest } from "../lib/hooks.js";
import { t } from "../lib/i18n.js";

// The guide's tokens (docs/guide/style.css) the app has too, by the same names: the frame takes the
// app's. docs/guide/README.md names this coupling: rename a token there, rename it here.
// --accent-info-bg is the app's alone, for guide_frame.css's mark on the section opened at.
const FRAME_TOKENS = [
  "--bg-app", "--bg-bar", "--bg-panel", "--bg-panel-raised", "--bg-panel-hover", "--border-subtle", "--border-strong",
  "--border-input", "--text-primary", "--text-body", "--text-secondary", "--accent-brand", "--accent-brand-text",
  "--accent-info", "--accent-info-bg", "--accent-ok", "--radius-sm", "--radius-md", "--font-ui", "--font-mono",
];
const FRAME_CSS = "/guide_frame.css";
// What docs/guide/build.py puts after a page's name in its title.
const TITLE_TAIL = / · Smidja Studio docs$/;

// Where the frame is and what its page is called.
export type GuideShown = { url: string; name: string };

// The app's theme on the frame's root, and its own stylesheet once.
function dressTheme(doc: Document): void {
  const root = doc.documentElement;
  const app = getComputedStyle(document.documentElement);
  for (const name of FRAME_TOKENS) {
    const value = app.getPropertyValue(name).trim();
    if (value) root.style.setProperty(name, value);
  }
  // The site's pixel headings take the app's own face: the frame is part of the app.
  root.style.setProperty("--font-pixel", app.getPropertyValue("--font-ui").trim());
  root.classList.add("in-app");
  if (doc.querySelector(`link[href="${FRAME_CSS}"]`)) return;
  const sheet = doc.createElement("link");
  sheet.rel = "stylesheet";
  sheet.href = FRAME_CSS;
  // The sheet resizes the page's headings and text, so a section opened at has moved by the time
  // it applies (further the longer the page above it): go back to it.
  sheet.onload = () => {
    const anchor = doc.location.hash.slice(1);
    if (anchor) doc.getElementById(anchor)?.scrollIntoView();
  };
  doc.head.append(sheet);
}

// Where a frame's page is: its path and section, as guideUrl writes them.
export const frameUrl = (win: Window): string => win.location.pathname + win.location.hash;

// What a frame's page is called: its title, but the start page is the guide, as the rail says
// (the site calls it its docs).
const pageName = (win: Window): string =>
  (placeOfUrl(frameUrl(win))?.page === GUIDE_HOME.page ? t("guide") : win.document.title.replace(TITLE_TAIL, ""));

// Links out of the docs open a tab of their own.
function dressLinks(doc: Document): void {
  for (const link of Array.from(doc.querySelectorAll<HTMLAnchorElement>("a[href]"))) {
    if (link.origin !== window.location.origin || !link.pathname.startsWith("/guide/docs/")) {
      link.target = "_blank";
      link.rel = "noopener";
    }
  }
}

// A press on a step's "open <place> →" (the guide's data-place): the place it names, or null.
function placeAsked(event: Event): string | null {
  const target = event.target as Element | null;
  return target?.closest?.("[data-place]")?.getAttribute("data-place") ?? null;
}

// What the frame hears once per page: Escape, a move to another section of it, and a step's
// place asked for, which the app goes to with the guide kept at this run.
function listenOnce(win: Window, onEscape: () => void, onMoved: () => void): void {
  const root = win.document.documentElement;
  if (root.dataset.keys) return;
  root.dataset.keys = "1";
  win.document.addEventListener("keydown", (event) => { if (event.key === "Escape") onEscape(); });
  win.addEventListener("hashchange", onMoved);
  win.document.addEventListener("click", (event) => {
    const place = placeAsked(event);
    if (place) takeTo(place, placeOfUrl(frameUrl(win)));
  });
}

type Hearing = { onEscape?: () => void; onShown: (shown: GuideShown) => void };

// The frame dressed on every load and whenever the app's theme changes; where it is, told.
function useDressedFrame(frameRef: RefObject<HTMLIFrameElement | null>, hearing: Hearing): () => void {
  const latest = useLatest(hearing);
  const dress = () => {
    const win = frameRef.current?.contentWindow;
    if (!win?.document.head) return;
    dressTheme(win.document);
    dressLinks(win.document);
    const tell = () => latest.current.onShown({ url: frameUrl(win), name: pageName(win) });
    listenOnce(win, () => latest.current.onEscape?.(), tell);
    tell();
  };
  useEffect(() => {
    const watch = new MutationObserver(dress);
    watch.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "class"] });
    return () => watch.disconnect();
  }, []);
  return dress;
}

// Show `url` in the frame: back to its section when the frame is there already, else go there,
// in place of the frame's own entry, so the window's Back is not filled by the guide.
export function showIn(frame: HTMLIFrameElement | null, url: string): void {
  const win = frame?.contentWindow;
  if (!win) return;
  if (frameUrl(win) !== url) { win.location.replace(url); return; }
  const anchor = url.split("#")[1];
  if (anchor) win.document.getElementById(anchor)?.scrollIntoView();
}

// Asked again, the frame goes where it is asked; its first address is its `src`.
function useFrameGoes(frameRef: RefObject<HTMLIFrameElement | null>, src: string, asked: number): void {
  const isFirst = useRef(true);
  useEffect(() => {
    if (isFirst.current) { isFirst.current = false; return; }
    showIn(frameRef.current, src);
  }, [src, asked]);
}

type GuideFrameProps = Hearing & { src: string; asked: number; frameRef: RefObject<HTMLIFrameElement | null> };

export function GuideFrame({ src, asked, frameRef, onEscape, onShown }: GuideFrameProps): JSX.Element {
  const [first] = useState(src);
  const dress = useDressedFrame(frameRef, { onEscape, onShown });
  useFrameGoes(frameRef, src, asked);
  return <iframe ref={frameRef} class="guide-frame" title={t("the guide")} src={first} onLoad={dress}></iframe>;
}
