// The guide inside the app (design canvas 2026-11-16, TC): the guide's pages (docs/guide/, which
// the project site shows too), served by the workbench under /guide/
// (features/core/routes/guide.py), in a drawer over the window's right edge, opened at the
// section a HelpTip's "read more in the guide →" names, or at the overview from the palette's
// "open the guide". "open in a window ↗" opens the same page in a browser tab, with the guide's
// side list and links.
//
// The page is an iframe of the served page, not its HTML fetched and drawn here: the docs keep
// their own stylesheet, links between pages, anchors and the guide's clips and script, and
// nothing of theirs can reach the app's styles or keys. Being the same origin, the frame is
// dressed as it loads: the app's theme tokens (the guide uses the same names) set on its root,
// guide_frame.css hiding the guide's bar and foot, links that leave the docs opening a tab, and
// Escape inside it closing the drawer. It is dressed again when the app's theme changes.

import type { JSX, RefObject } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { guideUrl } from "../lib/guide_link.js";
import type { GuidePlace } from "../lib/guide_link.js";
import { Drawer } from "../ui/drawer.js";
import { IconExternal } from "../ui/icons.js";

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

// The app's theme on the frame's root, and its own stylesheet once.
function dressTheme(doc: Document): void {
  const root = doc.documentElement;
  const app = getComputedStyle(document.documentElement);
  for (const name of FRAME_TOKENS) {
    const value = app.getPropertyValue(name).trim();
    if (value) root.style.setProperty(name, value);
  }
  // The site's pixel headings take the app's own face: the drawer is part of the app.
  root.style.setProperty("--font-pixel", app.getPropertyValue("--font-ui").trim());
  root.classList.add("in-app");
  if (doc.querySelector(`link[href="${FRAME_CSS}"]`)) return;
  const sheet = doc.createElement("link");
  sheet.rel = "stylesheet";
  sheet.href = FRAME_CSS;
  doc.head.append(sheet);
}

// Links out of the docs open a tab of their own; Escape in the frame closes the drawer.
function dressLinks(doc: Document, onEscape: () => void): void {
  for (const link of Array.from(doc.querySelectorAll<HTMLAnchorElement>("a[href]"))) {
    if (link.origin !== window.location.origin || !link.pathname.startsWith("/guide/docs/")) {
      link.target = "_blank";
      link.rel = "noopener";
    }
  }
  if (doc.documentElement.dataset.keys) return;
  doc.documentElement.dataset.keys = "1";
  doc.addEventListener("keydown", (event) => { if (event.key === "Escape") onEscape(); });
}

// The frame dressed on every load and whenever the app's theme changes; the page's name, for the head.
function useDressedFrame(frameRef: RefObject<HTMLIFrameElement | null>, onEscape: () => void) {
  const [pageName, setPageName] = useState("");
  const escape = useRef(onEscape);
  escape.current = onEscape;
  const dress = () => {
    const doc = frameRef.current?.contentDocument;
    if (!doc?.head) return;
    dressTheme(doc);
    dressLinks(doc, () => escape.current());
    setPageName(doc.title.replace(TITLE_TAIL, ""));
  };
  useEffect(() => {
    const watch = new MutationObserver(dress);
    watch.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "class"] });
    return () => watch.disconnect();
  }, []);
  return { pageName, dress };
}

// Asked again for the page already shown, the frame goes back to the section (it may have
// scrolled away, and the same address would not move it).
function useSectionShown(frameRef: RefObject<HTMLIFrameElement | null>, place: GuidePlace, asked: number): void {
  useEffect(() => {
    const doc = frameRef.current?.contentDocument;
    if (!place.anchor || !doc || !doc.location.pathname.endsWith(`/${place.page}.html`)) return;
    doc.getElementById(place.anchor)?.scrollIntoView();
  }, [asked]);
}

type GuideDrawerProps = { place: GuidePlace; asked: number; open: boolean; onClose: () => void };

export function GuideDrawer({ place, asked, open, onClose }: GuideDrawerProps): JSX.Element {
  const frameRef = useRef<HTMLIFrameElement | null>(null);
  const { pageName, dress } = useDressedFrame(frameRef, onClose);
  useSectionShown(frameRef, place, asked);
  const url = guideUrl(place);
  const toWindow = (
    <a class="btn text small" href={url} target="_blank" rel="noopener">{t("open in a window")} <IconExternal size="sm" /></a>
  );
  return (
    <Drawer open={open} autoFocus className="guide-drawer" title={t("guide")} hint={pageName} label={t("the guide")}
      actions={toWindow} closeLabel={t("close the guide")} onClose={onClose}>
      <iframe ref={frameRef} class="guide-frame" title={t("the guide")} src={url} onLoad={dress}></iframe>
    </Drawer>
  );
}
