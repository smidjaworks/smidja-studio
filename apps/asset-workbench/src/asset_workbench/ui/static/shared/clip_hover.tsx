// A clip that plays where its still is (todo canvas 2026-11-15, 3A): pointing at a tile that holds
// a clip, or focusing it, plays the clip over the still, looping and muted (with its sound only
// when settings › sound says hover previews play sound and nothing else is heard), with a thin line at
// the tile's foot for how far it is and a small readout ("1.2 / 3.0 s"); leaving shows the still
// again. The <video> exists only while it plays, so a grid of clips loads none of them. Under
// prefers-reduced-motion nothing plays by itself: a play mark sits on the still and plays on a
// click. ImageTile's card and compact tile both use it (shared/imagetile.tsx).
//
// An animation (a GIF, an animated WebP or PNG the sheet saved) plays the same way: its tile shows
// the first frame (the thumbnail), and pointing at it or focusing it draws the file itself over
// that still, so it moves; leaving drops it again (TODO 2026-11-18). It has no line or readout:
// a picture that moves says nothing of how far it is. Its frames are see-through, so once the file
// has loaded the still under it is hidden (style.css, .clip-hover-anim.is-ready): left showing, the
// first frame trailed through every other like an onion skin. The file is asked for as soon as
// the pointer arrives, not after the wait, so it is there by the time it plays.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { IconPause, IconPlay } from "../ui/icons.js";
import { percentOf } from "../lib/format.js";
import { isAnythingHeard, register } from "../lib/now_playing.js";
import { gainOf, sound } from "../lib/sound.js";
import { t } from "../lib/i18n.js";

// A pointer passing over a tile on its way elsewhere starts nothing.
const WAIT_MS = 120;

// Whether the person asked for less motion: then no clip plays by itself (here, or opened in the
// viewer, clip_player.tsx). A hover preview is muted unless settings › sound lets it play its sound,
// and even then it stays silent while anything else is heard; heard, it is registered with
// lib/now_playing.ts, so a track started over it pauses it.
export const isStill = (): boolean =>
  typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

// "1.2 / 3.0 s": how far a clip is and how long; the length is "–" until the file has said it.
export function clipTimeText(time: number, length: number): string {
  const known = Number.isFinite(length) && length > 0;
  return t("{at} / {length} s", { at: (known ? Math.min(time, length) : time).toFixed(1), length: known ? length.toFixed(1) : "–" });
}

// Whether a hover preview may be heard now: settings › sound lets it, it is not muted there, and
// nothing else is being heard.
function mayHearHover(): boolean {
  const { hoverSound, muted, volume } = sound();
  return hoverSound && !muted && volume > 0 && !isAnythingHeard();
}

// Sets a hover preview's sound as it starts: muted, or at the shared volume and registered, so
// one thing is heard at a time. Gives back what lets it go.
function hearHover(element: HTMLVideoElement): () => void {
  const isHeard = mayHearHover();
  element.muted = !isHeard;
  if (!isHeard) return () => {};
  element.volume = gainOf(sound().volume);
  return register(element);
}

// Plays it; a browser that will not start it with sound gets it muted, and one that cannot play
// it at all leaves it on its first frame.
function playHover(element: HTMLVideoElement): void {
  element.play().catch((error: Error) => {
    if (error.name !== "NotAllowedError" || element.muted) return;
    element.muted = true;
    element.play().catch(() => {});
  });
}

// The clip over its still, the line at the tile's foot and the readout.
function ClipHoverLayer({ src, label }: { src: string; label: string }): JSX.Element {
  const video = useRef<HTMLVideoElement | null>(null);
  const [clock, setClock] = useState({ time: 0, length: NaN });
  useEffect(() => {
    const element = video.current;
    if (!element) return undefined;
    let request = 0;
    const tick = () => {
      setClock({ time: element.currentTime, length: element.duration });
      request = requestAnimationFrame(tick);
    };
    const release = hearHover(element);
    playHover(element);
    request = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(request);
      release();
      // Let go of the file: a clip left half-loaded would go on downloading.
      element.pause();
      element.removeAttribute("src");
      element.load();
    };
  }, [src]);
  return <>
    <video ref={video} class="clip-hover-video" src={src} muted loop playsInline preload="auto" aria-label={label}></video>
    <span class="clip-hover-time mono">{clipTimeText(clock.time, clock.length)}</span>
    <span class="clip-hover-bar" role="progressbar" aria-label={t("how far the clip is")} aria-valuemin={0} aria-valuemax={100}
      aria-valuenow={percentOf(clock.time, clock.length)}><span style={`width: ${percentOf(clock.time, clock.length)}%`}></span></span>
  </>;
}

// An animation over its still: the file itself, which the browser plays as it draws it.
function AnimHoverLayer({ src, label }: { src: string; label: string }): JSX.Element {
  const picture = useRef<HTMLImageElement | null>(null);
  const [isReady, setReady] = useState(false);
  useEffect(() => { if (picture.current?.complete) setReady(true); }, [src]);
  return <img ref={picture} class={`clip-hover-video clip-hover-anim${isReady ? " is-ready" : ""}`} src={src} alt={label}
    onLoad={() => setReady(true)} />;
}

// Ask for an animation's file as the pointer arrives, so the browser has it (or has started on
// it) by the time the wait is over; the cache (max-age) keeps it for the <img> that plays it.
function fetchAhead(src: string): void {
  const ahead = new Image();
  ahead.decoding = "async";
  ahead.src = src;
}

// What plays over the still: a clip (a <video>, with its line and readout) or an animation.
export type HoverPlay = "clip" | "animation";

type HoverHandlers = {
  onPointerEnter?: () => void; onPointerLeave?: () => void;
  onFocusIn?: () => void; onFocusOut?: (event: FocusEvent) => void;
};
// `on` goes on the element that holds the still; `layer` is drawn inside it, after the still;
// `mark`, the play button under reduced motion, over the still but never inside another control
// (a tile that is itself a button draws it beside, as compact tiles do).
export type ClipHover = { on: HoverHandlers; layer: JSX.Element | null; mark: JSX.Element | null; isPlaying: boolean };

// The play mark under reduced motion: the clip plays on a click of it, and stops on another.
function PlayMark({ isPlaying, as, onToggle }: { isPlaying: boolean; as: HoverPlay; onToggle: () => void }): JSX.Element {
  const handleClick = (event: MouseEvent) => { event.stopPropagation(); onToggle(); };
  const words = as === "animation" ? [t("stop the animation"), t("play the animation")] : [t("stop the clip"), t("play the clip")];
  return <button type="button" class="clip-hover-play" aria-pressed={isPlaying}
    aria-label={isPlaying ? words[0] : words[1]} onClick={handleClick}
    onKeyDown={(event) => event.stopPropagation()}>{isPlaying ? <IconPause size="md" /> : <IconPlay size="md" />}</button>;
}

/**
 * `src` is the clip's (or the animation's) file, or nothing for a tile that holds neither (then
 * nothing is drawn or heard); `label` names it for a screen reader; `as` says which it is.
 */
export function useClipHover(src: string | null | undefined, label: string = t("a video clip"), as: HoverPlay = "clip"): ClipHover {
  const [isPlaying, setPlaying] = useState(false);
  const timer = useRef(0);
  const still = isStill();
  const stop = () => { clearTimeout(timer.current); setPlaying(false); };
  const start = () => {
    if (still) return;
    if (src && as === "animation") fetchAhead(src);
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setPlaying(true), WAIT_MS);
  };
  // Focus moving between the tile's own marks is not leaving it.
  const handleFocusOut = (event: FocusEvent) => {
    if (!(event.currentTarget as Element).contains(event.relatedTarget as Node | null)) stop();
  };
  useEffect(() => stop, [src]);
  if (!src) return { on: {}, layer: null, mark: null, isPlaying: false };
  const layer = isPlaying ? (as === "animation" ? <AnimHoverLayer src={src} label={label} /> : <ClipHoverLayer src={src} label={label} />) : null;
  const mark = still ? <PlayMark isPlaying={isPlaying} as={as} onToggle={() => setPlaying((now) => !now)} /> : null;
  return { on: { onPointerEnter: start, onPointerLeave: stop, onFocusIn: start, onFocusOut: handleFocusOut }, layer, mark, isPlaying };
}
