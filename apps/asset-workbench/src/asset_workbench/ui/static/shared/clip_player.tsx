// A clip on the viewer's stage (players canvas 2026-10-23, V3 with V2's frame tools). The clip
// sits above one panel, as a track sits above its own: a plain seek bar (pointing at it shows
// that frame above the pointer, TODO canvas 2026-11-16, SA), then play and frame steps, which
// frame it is on, speed, loop and the volume; zoom and full screen sit on the clip's top-right
// corner, so the controls stay on one line. The player is as wide as the clip is shown, at least
// 640, centred under it (TODO canvas 2026-12-19, t12a). A clip is raw material for sprites, so a
// range is set on the bar by dragging its ends ([ and ] set them at the frame shown); loop plays
// the range, *build sprites* opens with the range filled in, and *save this frame* adds the frame
// shown to the gallery as a picture. The frame facts come from GET /generate/clip/{id}; a clip
// that is not a render (a library entry) has no range and its preview says only the time.
//
// Opening a clip plays it at once, at the volume and mute every player shares (lib/sound.ts), or
// muted when settings › sound says a clip opens muted (then unmuting holds for this clip alone); a browser that will not start it with
// sound gets it muted, with mute lit to undo. Under prefers-reduced-motion it waits for play, as a
// tile's hover preview does (clip_hover.tsx). With its sound on it is the one thing heard
// (lib/now_playing.ts), and it stops when the viewer closes.
//
// The clip plays in its <video>, on the element's own clock: not lib/player.ts's loop, which
// steps frames it draws itself. The parts under the stage are clip_controls.tsx's.

import type { JSX, RefObject } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useNowPlaying } from "../lib/now_playing.js";
import { useAnswer } from "../lib/hooks.js";
import { usePref } from "../lib/prefs.js";
import { gainOf, setSound, useSound } from "../lib/sound.js";
import { clamp } from "../lib/format.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { usePlayerKeys } from "./player_keys.js";
import { isStill } from "./clip_hover.js";
import { ClipControls, ClipCorner, ClipRangeRow, ClipSeekBar, SPEEDS, ZOOMS } from "./clip_controls.js";
import type { ClipFrames, ClipPrefs, RangeEnd } from "./clip_controls.js";
import { t } from "../lib/i18n.js";

export { along } from "./clip_controls.js";

// A clip's own keys, in the players scope: step a frame, set the range.
defineKeys("players", {
  prevFrame: { keys: [","], label: t("previous frame") },
  nextFrame: { keys: ["."], label: t("next frame") },
  rangeStart: { keys: ["["], label: t("range start") },
  rangeEnd: { keys: ["]"], label: t("range end") },
});

type VideoRef = RefObject<HTMLVideoElement | null>;
type ClipRange = Omit<ClipFrames, "frame">;
// The render a clip is (or a library entry): what names it, and what describes it.
export type ClipItem = { label?: string; seed?: number | null; prompt?: string };
export type ClipBuildRange = { start: number; end: number; label: string };

const renderIdOf = (src: string): string | null => {
  const match = /^\/generate\/image\/([^/?#]+)/.exec(src || "");
  return match ? match[1] : null;
};

const isBoolean = (value: unknown) => typeof value === "boolean";

type StagePrefs = ClipPrefs & { hush: () => void };

// The mute this clip plays with: the one every player shares, or, when a clip opens muted
// (settings › sound), this clip's own, which starts on and goes with the clip. `hush` mutes this
// clip alone (the browser would not start it with sound), until mute is pressed.
function useClipMute() {
  const shared = useSound();
  const [ownMuted, setOwnMuted] = useState(shared.clipOpensMuted);
  const [isHushed, setHushed] = useState(false);
  const isOwn = shared.clipOpensMuted;
  const muted = (isOwn ? ownMuted : shared.muted) || isHushed;
  const setMuted = (isMuted: boolean) => {
    setHushed(false);
    if (isOwn) setOwnMuted(isMuted);
    else setSound({ muted: isMuted });
  };
  const setVolume = (volume: number) => setSound({ volume });
  return { muted, setMuted, volume: shared.volume, setVolume, hush: () => setHushed(true) };
}

// What the person set for every clip.
function useClipPrefs(): StagePrefs {
  const [loop, setLoop] = usePref("clip.loop", true, { valid: isBoolean });
  const [speed, setSpeed] = usePref("clip.speed", 1, { valid: (value: unknown) => SPEEDS.some(([speed]) => speed === value) });
  const [zoom, setZoom] = usePref("clip.zoom", "fit", { valid: (value: unknown) => ZOOMS.some(([zoom]) => zoom === value) });
  return { loop, setLoop, speed, setSpeed, zoom, setZoom, ...useClipMute() };
}

// The clip starts as it opens, unless the person asked for less motion. Refused with sound, it
// plays muted instead; any other refusal (a file it cannot play) leaves it on its first frame.
function useAutoplay(video: VideoRef, hush: () => void) {
  useEffect(() => {
    const element = video.current;
    if (!element || isStill()) return;
    element.play().catch((error: Error) => {
      if (error.name !== "NotAllowedError" || element.muted) return;
      element.muted = true;
      hush();
      element.play().catch(() => {});
    });
  }, []);
}

// The clip's frames, and the range set on them: [start, end] frames, or null for the whole clip.
function useClipRange(src: string) {
  const id = renderIdOf(src);
  const [answer] = useAnswer(() => (id ? api.generate.clip(id) : null), [id], { empty: null });
  const info = answer as Answer<"getRenderClip"> | null;
  const [range, setRange] = useState<[number, number] | null>(null);
  const frames = info && info.frames > 0 && info.fps > 0 ? info.frames : 0;
  const fps = frames && info ? info.fps : 0;
  const last = Math.max(0, frames - 1);
  const [rangeStart, rangeEnd] = range || [0, last];
  const setEnd = (end: RangeEnd, at: number) => setRange((now) => {
    const [low, high] = now || [0, last];
    return end === "a" ? [Math.min(at, high), high] : [low, Math.max(at, low)];
  });
  const clipRange: ClipRange = { id, frames, fps, last, rangeStart, rangeEnd, isWhole: rangeStart === 0 && rangeEnd === last };
  return { clipRange, info, setRange, setEnd };
}

// The frame shown `time` seconds in.
const frameAtTime = ({ frames, fps, last }: ClipRange, time: number): number =>
  (frames ? clamp(Math.floor(time * fps + 1e-3), 0, last) : 0);

// Past the range's end the clip goes back to its start (or stops there, loop off).
function keepInRange(video: HTMLVideoElement, clip: ClipRange, loop: boolean) {
  const { frames, fps, rangeStart, rangeEnd, isWhole } = clip;
  if (!frames || isWhole || video.currentTime * fps < rangeEnd + 1) return;
  if (loop) video.currentTime = (rangeStart + 0.5) / fps;
  else {
    video.pause();
    video.currentTime = (rangeEnd + 0.5) / fps;
  }
}

// The time shown follows the clip every painted frame while it plays; whether it plays, and how long it is.
function useVideoClock(video: VideoRef, clip: ClipRange, loop: boolean) {
  const [time, setTime] = useState(0);
  const [isPlaying, setPlaying] = useState(false);
  const [length, setLength] = useState(NaN);
  useEffect(() => {
    const element = video.current;
    if (!element) return undefined;
    let frameRequest = 0;
    const tick = () => {
      keepInRange(element, clip, loop);
      setTime(element.currentTime);
      if (!element.paused) frameRequest = requestAnimationFrame(tick);
    };
    const listeners: Record<string, () => void> = {
      play: () => { setPlaying(true); frameRequest = requestAnimationFrame(tick); },
      pause: () => { setPlaying(false); cancelAnimationFrame(frameRequest); setTime(element.currentTime); },
      loadedmetadata: () => setLength(element.duration),
      seeked: () => setTime(element.currentTime),
    };
    Object.entries(listeners).forEach(([name, listener]) => element.addEventListener(name, listener));
    if (!element.paused) listeners.play();
    return () => {
      cancelAnimationFrame(frameRequest);
      Object.entries(listeners).forEach(([name, listener]) => element.removeEventListener(name, listener));
    };
  }, [clip.frames, clip.fps, clip.rangeStart, clip.rangeEnd, clip.isWhole, loop]);
  return { time, setTime, isPlaying, length };
}

function useVideoSettings(video: VideoRef, prefs: ClipPrefs, isWhole: boolean) {
  const { loop, speed, muted, volume } = prefs;
  useEffect(() => {
    const element = video.current;
    if (!element) return;
    element.loop = loop && isWhole;
    element.playbackRate = speed;
    element.volume = gainOf(volume);
    element.muted = muted;
  }, [loop, isWhole, speed, muted, volume]);
}

// Play and pause, and a jump to a frame or a place along the clip.
function useClipSeek(video: VideoRef, clip: ClipFrames, seconds: number, setTime: (time: number) => void) {
  const { frames, fps, last, frame, rangeStart, rangeEnd, isWhole } = clip;
  const toggle = () => {
    const element = video.current;
    if (!element) return;
    if (!element.paused) return element.pause();
    if (frames && !isWhole && (frame < rangeStart || frame >= rangeEnd)) element.currentTime = (rangeStart + 0.5) / fps;
    element.play().catch(() => {}); // a clip the browser cannot play stays where it is
  };
  const goFrame = (at: number) => {
    const element = video.current;
    if (!element || !frames) return;
    element.pause();
    element.currentTime = (clamp(at, 0, last) + 0.5) / fps;
    setTime(element.currentTime);
  };
  const goFraction = (fraction: number) => {
    const element = video.current;
    if (!element) return;
    if (frames) goFrame(Math.round(fraction * last));
    else if (seconds > 0) { element.currentTime = fraction * seconds; setTime(element.currentTime); }
  };
  return { toggle, goFrame, goFraction };
}

// The frame shown as a PNG's base64, or null before the clip has a picture.
function framePng(video: HTMLVideoElement): string | null {
  if (!video.videoWidth) return null;
  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d")?.drawImage(video, 0, 0);
  return canvas.toDataURL("image/png").split(",", 2)[1];
}

const frameFileName = (item: ClipItem, frame: number): string =>
  `${(item.label || (item.seed != null ? `seed ${item.seed}` : "clip")).replace(/[^\w-]+/g, "-")}-frame-${frame + 1}.png`;

type SavedHandler = (image: Answer<"sourceToGallery">["image"], frame: number) => void;

// *save this frame*: the frame shown kept as a source, then put in the gallery.
function useSaveFrame(video: VideoRef, item: ClipItem, frame: number, onSaved?: SavedHandler | null, onError?: ((error: Error) => void) | null) {
  const [isSaving, setSaving] = useState(false);
  const save = () => {
    const data = video.current && framePng(video.current);
    if (!data) return;
    const name = frameFileName(item, frame);
    setSaving(true);
    api.generate.keepSource({ upload: { name, data } })
      .then((kept) => api.generate.sourceToGallery(kept.id, name))
      .then((made) => onSaved && onSaved(made.image, frame))
      .catch((error) => onError && onError(error))
      .finally(() => setSaving(false));
  };
  return { isSaving, save };
}

function useClipKeys(clip: ClipFrames, prefs: ClipPrefs, seek: ReturnType<typeof useClipSeek>, setEnd: (end: RangeEnd, at: number) => void) {
  const { frames, frame } = clip;
  usePlayerKeys(handle("players", {
    play: (event: KeyboardEvent) => { event.preventDefault(); seek.toggle(); },
    loop: () => prefs.setLoop(!prefs.loop),
    prevFrame: () => (frames ? seek.goFrame(frame - 1) : false),
    nextFrame: () => (frames ? seek.goFrame(frame + 1) : false),
    rangeStart: () => (frames ? setEnd("a", frame) : false),
    rangeEnd: () => (frames ? setEnd("b", frame) : false),
  }));
}

// How wide the clip is drawn, followed as the viewer or the zoom changes it; NaN before it is.
function useShownWidth(video: VideoRef): number {
  const [width, setWidth] = useState(NaN);
  useEffect(() => {
    const element = video.current;
    if (!element || typeof ResizeObserver !== "function") return undefined;
    const watcher = new ResizeObserver(() => setWidth(element.getBoundingClientRect().width));
    watcher.observe(element);
    return () => watcher.disconnect();
  }, []);
  return width;
}

// The player is as wide as the clip is shown, at least 640 (and never wider than the stage).
const PLAYER_MIN = 640;
const playerWidth = (shown: number): string => `width: ${Math.max(PLAYER_MIN, Number.isFinite(shown) ? Math.ceil(shown) : 0)}px`;

type ClipStageProps = {
  item: ClipItem;
  src: string;
  onBuild?: ((item: ClipItem, range: ClipBuildRange) => void) | null;
  // Every frame of the range taken as a set (the import sheet, its lane), no picking.
  onImport?: ((item: ClipItem, range: ClipBuildRange) => void) | null;
  onSaved?: SavedHandler | null;
  onError?: ((error: Error) => void) | null;
};

export function ClipStage({ item, src, onBuild, onImport, onSaved, onError }: ClipStageProps): JSX.Element {
  const video = useRef<HTMLVideoElement | null>(null);
  const view = useRef<HTMLDivElement | null>(null);
  const prefs = useClipPrefs();
  const shownWidth = useShownWidth(video);
  const { clipRange, info, setRange, setEnd } = useClipRange(src);
  const { time, setTime, isPlaying, length } = useVideoClock(video, clipRange, prefs.loop);
  const clip: ClipFrames = { ...clipRange, frame: frameAtTime(clipRange, time) };
  useVideoSettings(video, prefs, clip.isWhole);
  useNowPlaying(video);
  useAutoplay(video, prefs.hush);
  useEffect(() => { setRange(null); setTime(0); }, [src]);
  const seconds = Number.isFinite(length) && length > 0 ? length : info ? info.seconds : NaN;
  const seek = useClipSeek(video, clip, seconds, setTime);
  useClipKeys(clip, prefs, seek, setEnd);
  const { isSaving, save } = useSaveFrame(video, item, clip.frame, onSaved, onError);
  const { frames, fps, rangeStart, rangeEnd, isWhole } = clip;
  const scale = prefs.zoom === "fit" ? null : Number(prefs.zoom);
  const size = scale && info ? `width: ${info.width * scale}px; height: ${info.height * scale}px;` : "";
  // The decode keeps a frame at the end's time too (frame-extractor): half a frame past the range's
  // last frame takes it and leaves the next one out.
  const range: ClipBuildRange = { start: rangeStart / fps, end: (rangeEnd + 0.5) / fps, label: isWhole ? "" : `${rangeStart + 1} – ${rangeEnd + 1}` };
  const build = onBuild && (() => onBuild(item, range));
  const takeAll = onImport && (() => onImport(item, range));
  const fullScreen = () => view.current && view.current.requestFullscreen && view.current.requestFullscreen();

  return (
    <div class="clip-stage" onClick={(event) => event.stopPropagation()}>
      <div class={"clip-view" + (scale ? " zoomed" : "")} ref={view}>
        <video ref={video} src={src} preload="auto" playsinline class="clip-video" style={size}
          aria-label={item.prompt || t("a video clip")} onClick={seek.toggle}></video>
      </div>
      <ClipCorner prefs={prefs} onFullScreen={fullScreen} />
      <section class="clip-player" aria-label={t("clip player")} style={playerWidth(shownWidth)}>
        <ClipSeekBar key={src} clip={clip} time={time} seconds={seconds} onGoFraction={seek.goFraction} onSetEnd={setEnd} />
        <ClipControls clip={clip} isPlaying={isPlaying} time={time} seconds={seconds} onToggle={seek.toggle}
          onGoFrame={seek.goFrame} prefs={prefs} />
        {frames > 0 && <ClipRangeRow clip={clip} isSaving={isSaving} onWhole={() => setRange(null)}
          onSave={onSaved ? save : null} onBuild={build || null} onImport={takeAll || null} />}
      </section>
    </div>
  );
}
