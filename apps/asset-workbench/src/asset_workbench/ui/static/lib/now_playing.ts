// One thing heard at a time, page-wide. Every <audio> and <video> the page plays with sound
// registers here (useNowPlaying): a track on a tile, a row or a board card, the viewer's track or
// clip, a clip in compare. The moment one plays with its sound on, or its sound comes on while it
// plays, whatever else was heard is paused. A muted clip (a tile's hover preview, a viewer clip
// with mute on), or one at volume 0, is not heard: it neither stops the others nor is stopped by them.
// A registered element is paused when it goes, so closing a viewer stops what it played. A hover
// preview is heard only when settings › playback lets it, and then only while nothing else is.

import type { RefObject } from "preact";
import { useEffect } from "../vendor/hooks.module.js";

const registered = new Set<HTMLMediaElement>();

const isHeard = (element: HTMLMediaElement): boolean => !element.paused && !element.muted && element.volume > 0;

// Whether anything registered is heard now: a hover preview with sound (settings › playback) stays
// silent while something else is.
export const isAnythingHeard = (): boolean => [...registered].some(isHeard);

// Pauses every other registered element that is heard.
function quietOthers(element: HTMLMediaElement): void {
  for (const other of registered) if (other !== element && isHeard(other)) other.pause();
}

// Follows `element` until the returned function is called, which pauses it and lets it go.
export function register(element: HTMLMediaElement): () => void {
  const handleChange = () => { if (isHeard(element)) quietOthers(element); };
  element.addEventListener("play", handleChange);
  element.addEventListener("volumechange", handleChange);
  registered.add(element);
  return () => {
    element.removeEventListener("play", handleChange);
    element.removeEventListener("volumechange", handleChange);
    registered.delete(element);
    element.pause();
  };
}

// Registers the element `ref` holds for as long as the component is shown.
export function useNowPlaying(ref: RefObject<HTMLMediaElement | null>): void {
  useEffect(() => {
    const element = ref.current;
    return element ? register(element) : undefined;
  }, []);
}
