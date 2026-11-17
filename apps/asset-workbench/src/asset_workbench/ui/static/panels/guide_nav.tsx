// Moving about the guide (design canvas 2026-11-17, T1): back, forward and the guide's start,
// over a GuideFrame, in the guide drawer's head and over the guide place's page.
//
// The frame's own history is not used: an iframe's entries are the window's too, so its back
// could leave the app's page instead. The trail is kept here: every page and section the frame
// shows (GuideFrame's `onShown`) is a stop after the one it is on, dropping any ahead of it, as a
// browser does; back and forward put the frame on the stop before or after, in place of its entry,
// and that move is not a new stop. The start is the guide's overview, a new stop like a link.
// The drawer and the place hold their frame, trail and page shown alike (useGuideShown), and say
// "open in a window ↗" alike (OpenInWindow).

import type { JSX, RefObject } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { GUIDE_HOME, guideUrl } from "../lib/guide_link.js";
import { IconArrowLeft, IconArrowRight, IconExternal, IconHome } from "../ui/icons.js";
import { showIn } from "./guide_frame.js";
import type { GuideShown } from "./guide_frame.js";

type Stops = { urls: string[]; at: number };

// `url` as the stop after the one the trail is on, unless it is that one.
const withStop = (stops: Stops, url: string): Stops =>
  stops.urls[stops.at] === url ? stops : { urls: [...stops.urls.slice(0, stops.at + 1), url], at: stops.at + 1 };

export function useGuideTrail(frameRef: RefObject<HTMLIFrameElement | null>) {
  const [stops, setStops] = useState<Stops>({ urls: [], at: -1 });
  // Where back or forward is taking the frame: shown there, it is no new stop.
  const moving = useRef<string | null>(null);
  const visited = (url: string) => {
    const isOurs = moving.current === url;
    moving.current = null;
    if (!isOurs) setStops((now) => withStop(now, url));
  };
  const step = (by: number) => {
    const url = stops.urls[stops.at + by];
    if (url === undefined) return;
    moving.current = url;
    setStops({ ...stops, at: stops.at + by });
    showIn(frameRef.current, url);
  };
  return {
    canBack: stops.at > 0, canForward: stops.urls.length - 1 > stops.at, visited,
    back: () => step(-1), forward: () => step(1), home: () => showIn(frameRef.current, guideUrl(GUIDE_HOME)),
  };
}

export type GuideTrail = ReturnType<typeof useGuideTrail>;

type NavButtonProps = { label: string; disabled?: boolean; onClick: () => void; children: JSX.Element };

function NavButton({ label, disabled = false, onClick, children }: NavButtonProps): JSX.Element {
  return <button type="button" class="icon-btn" title={label} aria-label={label} disabled={disabled} onClick={onClick}>{children}</button>;
}

export function GuideNav({ trail }: { trail: GuideTrail }): JSX.Element {
  return (
    <div class="guide-nav" role="group" aria-label={t("move about the guide")}>
      <NavButton label={t("back")} disabled={!trail.canBack} onClick={trail.back}><IconArrowLeft size="md" /></NavButton>
      <NavButton label={t("forward")} disabled={!trail.canForward} onClick={trail.forward}><IconArrowRight size="md" /></NavButton>
      <NavButton label={t("the guide's start")} onClick={trail.home}><IconHome size="md" /></NavButton>
    </div>
  );
}

// The frame, its trail and where it is, for a GuideFrame that starts at `src`: `handleShown` is its
// `onShown`, a stop on the trail; `onShown` hears it too (the guide place writes the address).
export function useGuideShown(src: string, onShown?: (now: GuideShown) => void) {
  const frameRef = useRef<HTMLIFrameElement | null>(null);
  const trail = useGuideTrail(frameRef);
  const [shown, setShown] = useState<GuideShown>({ url: src, name: "" });
  const handleShown = (now: GuideShown) => { setShown(now); trail.visited(now.url); onShown?.(now); };
  return { frameRef, trail, shown, handleShown };
}

// "open in a window ↗": the page shown, in a browser tab, with the guide's side list and links.
export function OpenInWindow({ url }: { url: string }): JSX.Element {
  return <a class="btn text small" href={url} target="_blank" rel="noopener">{t("open in a window")} <IconExternal size="sm" /></a>;
}
