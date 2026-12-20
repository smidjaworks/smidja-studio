// The parts of a clip's player under the stage (clip_player.tsx): the seek bar with its range and
// the frame pointed at shown above it, the row of controls, the range row with its ways on, and
// zoom and full screen on the clip's top-right corner.
// The clip's state and transport are clip_player.tsx's; these only draw it and say what was pressed.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { clamp, playText } from "../lib/format.js";
import { Segmented } from "../ui/toggles.js";
import { VolumeControl } from "../ui/volume.js";
import { knob } from "../lib/knobs.js";
import { t, tn, tw, w } from "../lib/i18n.js";
import { IconFirst, IconFullscreen, IconLast, IconPause, IconPlay, IconRepeat, IconStepBack,
  IconStepForward } from "../ui/icons.js";

// Half the hover preview's width (`.clip-seek-preview` in style.css): how near an end it may go.
const PREVIEW_HALF = 84;
export const SPEEDS: [number, string][] = [[0.25, "¼×"], [0.5, "½×"], [1, "1×"], [2, "2×"]];
export const ZOOMS: [string, string][] = [["fit", w("fit")], ["1", "1:1"], ["2", "2×"]];

// Where a pointer is across `element` (the element it is over by default), from 0 to 1.
export const along = (event: PointerEvent | MouseEvent, element?: Element | null): number => {
  const box = (element || (event.currentTarget as Element)).getBoundingClientRect();
  return clamp((event.clientX - box.left) / box.width, 0, 1);
};

// A range's end: "a" its start, "b" its end.
export type RangeEnd = "a" | "b";

// The frames a clip has, and the range of them set (the whole clip when none is).
export type ClipFrames = {
  id: string | null;
  frames: number;
  fps: number;
  last: number;
  frame: number;
  rangeStart: number;
  rangeEnd: number;
  isWhole: boolean;
};

// What the person set for every clip: loop, speed, mute, volume (0 to 100) and zoom.
export type ClipPrefs = {
  loop: boolean;
  setLoop: (loop: boolean) => void;
  speed: number;
  setSpeed: (speed: number) => void;
  muted: boolean;
  setMuted: (muted: boolean) => void;
  volume: number;
  setVolume: (volume: number) => void;
  zoom: string;
  setZoom: (zoom: string) => void;
};

// Where the pointer is over the seek bar, for the preview floating above it.
type SeekPoint = { fraction: number; x: number; width: number };

const seekPoint = (event: PointerEvent): SeekPoint => {
  const box = (event.currentTarget as Element).getBoundingClientRect();
  return { fraction: along(event), x: event.clientX - box.left, width: box.width };
};

// The newest of `src` that has loaded: one request at a time, the last one asked for next, and
// the picture before kept while it loads (a sweep along the bar asks for many frames).
function useLatestImage(src: string | null): string | null {
  const [shown, setShown] = useState<string | null>(null);
  const wanted = useRef(src);
  const isLoading = useRef(false);
  wanted.current = src;
  useEffect(() => {
    if (!src || isLoading.current) return;
    const load = (url: string) => {
      isLoading.current = true;
      const image = new Image();
      const settle = (isLoaded: boolean) => {
        isLoading.current = false;
        if (isLoaded) setShown(url);
        if (wanted.current && wanted.current !== url) load(wanted.current);
      };
      image.onload = () => settle(true);
      image.onerror = () => settle(false);
      image.src = url;
    };
    load(src);
  }, [src]);
  return shown;
}

// What the preview shows at a place along the bar: that frame and when it is, or the time alone
// for a clip with no frame facts; null when there is nothing to say.
function previewAt(clip: ClipFrames, seconds: number, fraction: number): { src: string | null; label: string } | null {
  const { id, frames, fps, last } = clip;
  if (!frames) return seconds > 0 ? { src: null, label: playText(fraction * seconds, { cents: true }) } : null;
  const at = Math.round(fraction * last);
  return {
    src: id ? api.generate.frameUrl(id, at, 160) : null,
    label: t("frame {n} · {time}", { n: at + 1, time: playText(at / fps, { cents: true }) }),
  };
}

type PreviewProps = { point: SeekPoint; src: string | null; label: string };

// The frame pointed at, floating above the pointer and kept inside the bar's ends.
function SeekPreview({ point, src, label }: PreviewProps): JSX.Element {
  const picture = useLatestImage(src);
  const left = point.width > PREVIEW_HALF * 2 ? clamp(point.x, PREVIEW_HALF, point.width - PREVIEW_HALF) : point.width / 2;
  return (
    <span class="clip-seek-preview" style={`left: ${left}px`} aria-hidden="true">
      {src && picture && <img src={picture} alt="" draggable={false} />}
      <span>{label}</span>
    </span>
  );
}

// A press seeks and a drag scrubs; a press on an end of the range drags that end.
function useSeekDrag(last: number, onGoFraction: (fraction: number) => void, onSetEnd: (end: RangeEnd, frame: number) => void) {
  const [dragging, setDragging] = useState<RangeEnd | "seek" | null>(null);
  const down = (event: PointerEvent) => {
    const end = (event.target as HTMLElement).closest?.("[data-end]") as HTMLElement | null;
    (event.currentTarget as Element).setPointerCapture(event.pointerId);
    if (end) setDragging(end.dataset.end as RangeEnd);
    else { setDragging("seek"); onGoFraction(along(event)); }
  };
  const move = (event: PointerEvent) => {
    if (!dragging || !(event.buttons & 1)) return;
    if (dragging === "seek") onGoFraction(along(event));
    else onSetEnd(dragging, Math.round(along(event) * last));
  };
  return { down, move, up: () => setDragging(null) };
}

// The range on the bar: the frames outside it shaded, and its two ends to drag.
function RangeMarks({ clip }: { clip: ClipFrames }): JSX.Element {
  const { last, rangeStart, rangeEnd, isWhole } = clip;
  const percent = (at: number) => (last ? (at / last) * 100 : 0);
  return (
    <>
      {!isWhole && <span class="clip-out" style={`left: 0; width: ${percent(rangeStart)}%`}></span>}
      {!isWhole && <span class="clip-out" style={`left: ${percent(rangeEnd)}%; right: 0`}></span>}
      <span class="clip-end" data-end="a" style={`left: ${percent(rangeStart)}%`} title={t("range start")}></span>
      <span class="clip-end b" data-end="b" style={`left: ${percent(rangeEnd)}%`} title={t("range end")}></span>
    </>
  );
}

// Where a key moves the seek bar, as a fraction of it: a frame (or the players' seek knob's seconds
// for a clip with no frame facts) back or on, its first or last; null for any other key.
function keyFraction(clip: ClipFrames, time: number, seconds: number, key: string): number | null {
  const { frames, last, frame } = clip;
  if (key === "Home") return 0;
  if (key === "End") return 1;
  const by = key === "ArrowLeft" ? -1 : key === "ArrowRight" ? 1 : 0;
  if (!by) return null;
  if (frames) return last ? clamp(frame + by, 0, last) / last : 0;
  return seconds > 0 ? clamp((time + by * knob<number>("players", "seek", 5)) / seconds, 0, 1) : null;
}

type SeekBarProps = {
  clip: ClipFrames;
  time: number;
  seconds: number;
  onGoFraction: (fraction: number) => void;
  onSetEnd: (end: RangeEnd, frame: number) => void;
};

// The clip's seek bar: the part played lit, the range on it when the clip has frame facts, and
// pointing at it shows that frame above the pointer (TODO canvas 2026-11-16, SA).
export function ClipSeekBar({ clip, time, seconds, onGoFraction, onSetEnd }: SeekBarProps): JSX.Element {
  const { frames, last, frame } = clip;
  const [point, setPoint] = useState<SeekPoint | null>(null);
  const drag = useSeekDrag(last, onGoFraction, onSetEnd);
  const done = frames ? (last ? frame / last : 0) : seconds > 0 ? clamp(time / seconds, 0, 1) : 0;
  const preview = point && previewAt(clip, seconds, point.fraction);
  const slider = frames
    ? { "aria-label": t("frame"), "aria-valuemin": 1, "aria-valuemax": frames, "aria-valuenow": frame + 1,
      "aria-valuetext": t("frame {n} of {count}", { n: frame + 1, count: frames }) }
    : { "aria-label": t("position in the clip"), "aria-valuemin": 0, "aria-valuemax": Math.round(seconds) || 0, "aria-valuenow": Math.round(time),
      "aria-valuetext": t("{at} of {length}", { at: playText(time), length: playText(seconds) }) };
  // The bar's own keys: the viewer's arrows step the item, not here.
  const handleKey = (event: KeyboardEvent) => {
    const fraction = keyFraction(clip, time, seconds, event.key);
    if (fraction == null) return;
    event.preventDefault();
    event.stopPropagation();
    onGoFraction(fraction);
  };
  return (
    <div class="clip-seek" role="slider" tabindex={0} {...slider} onKeyDown={handleKey}
      onPointerDown={drag.down} onPointerMove={(event) => { setPoint(seekPoint(event)); drag.move(event); }}
      onPointerUp={(event) => { drag.up(); if (event.pointerType !== "mouse") setPoint(null); }}
      onPointerLeave={() => setPoint(null)}>
      <span class="clip-seek-track"><span style={`width: ${done * 100}%`}></span></span>
      {frames > 0 && <RangeMarks clip={clip} />}
      <span class="clip-playhead" style={`left: ${done * 100}%`}></span>
      {point && preview && <SeekPreview point={point} src={preview.src} label={preview.label} />}
    </div>
  );
}

type PlayButtonsProps = { clip: ClipFrames; isPlaying: boolean; time: number; seconds: number; onToggle: () => void; onGoFrame: (frame: number) => void };

// First and previous frame, play, next and last frame, then which frame and when it is.
function ClipPlayButtons({ clip, isPlaying, time, seconds, onToggle, onGoFrame }: PlayButtonsProps): JSX.Element {
  const { frames, fps, last, frame, rangeStart, rangeEnd, isWhole } = clip;
  return (
    <>
      {frames > 0 && (
        <>
          <button type="button" class="icon-btn" aria-label={t("first frame")} title={t("first frame")}
            onClick={() => onGoFrame(isWhole ? 0 : rangeStart)}><IconFirst size="md" /></button>
          <button type="button" class="icon-btn" aria-label={t("previous frame")} title={t("previous frame")}
            onClick={() => onGoFrame(frame - 1)}><IconStepBack size="md" /></button>
        </>
      )}
      <button type="button" class="track-btn big" aria-label={isPlaying ? t("pause") : t("play")} title={isPlaying ? t("pause") : t("play")}
        onClick={onToggle}>{isPlaying ? <IconPause size="lg" /> : <IconPlay size="lg" />}</button>
      {frames > 0 && (
        <>
          <button type="button" class="icon-btn" aria-label={t("next frame")} title={t("next frame")}
            onClick={() => onGoFrame(frame + 1)}><IconStepForward size="md" /></button>
          <button type="button" class="icon-btn" aria-label={t("last frame")} title={t("last frame")}
            onClick={() => onGoFrame(isWhole ? last : rangeEnd)}><IconLast size="md" /></button>
        </>
      )}
      <span class="clip-count">{frames ? <b>{t("frame {n} / {count}", { n: frame + 1, count: frames })}</b> : ""}
        <span class="hint mono">{playText(time, { cents: true })}{frames ? ` · ${fps} fps` : ` / ${playText(seconds, { cents: true })}`}</span></span>
    </>
  );
}

type OptionsProps = { prefs: ClipPrefs; isWhole: boolean };

// Speed, loop and the volume.
function ClipOptions({ prefs, isWhole }: OptionsProps): JSX.Element {
  const { loop, setLoop, speed, setSpeed, muted, setMuted, volume, setVolume } = prefs;
  return (
    <>
      <Segmented label={t("speed")} value={speed} onChange={setSpeed} options={SPEEDS} />
      <button type="button" class={"icon-btn" + (loop ? " on" : "")} aria-pressed={loop} aria-label={t("loop")}
        title={isWhole ? t("loop (l)") : t("loop the range (l)")} onClick={() => setLoop(!loop)}><IconRepeat size="md" /></button>
      <VolumeControl volume={volume} muted={muted} onVolume={setVolume} onMuted={setMuted} />
    </>
  );
}

type ControlsProps = PlayButtonsProps & { prefs: ClipPrefs };

export function ClipControls({ prefs, ...play }: ControlsProps): JSX.Element {
  return (
    <div class="clip-controls">
      <ClipPlayButtons {...play} />
      <span class="grow"></span>
      <ClipOptions prefs={prefs} isWhole={play.clip.isWhole} />
    </div>
  );
}

type CornerProps = { prefs: ClipPrefs; onFullScreen: () => void };

// Zoom and full screen, on the clip's top-right corner (t12a): the controls under a narrow clip
// keep to one line.
export function ClipCorner({ prefs, onFullScreen }: CornerProps): JSX.Element {
  return (
    <span class="clip-corner">
      <Segmented label={t("zoom")} value={prefs.zoom} onChange={prefs.setZoom} options={ZOOMS.map(([id, name]) => [id, tw(name)])} />
      <button type="button" class="icon-btn" aria-label={t("full screen")} title={t("full screen")} onClick={onFullScreen}>
        <IconFullscreen size="md" /></button>
    </span>
  );
}

type RangeRowProps = {
  clip: ClipFrames;
  isSaving: boolean;
  onWhole: () => void;
  onSave?: (() => void) | null;
  onBuild?: (() => void) | null;
};

// The range set, a way back to the whole clip, and the ways on: keep the frame shown, decode frames….
export function ClipRangeRow({ clip, isSaving, onWhole, onSave, onBuild }: RangeRowProps): JSX.Element {
  const { rangeStart, rangeEnd, isWhole } = clip;
  return (
    <div class="clip-range">
      <span class="hint">{isWhole
        ? t("range: the whole clip · drag the bar's ends, or [ ] at the frame shown")
        : <>{t("range")} <b class="mono">{rangeStart + 1} – {rangeEnd + 1}</b> · {tn(rangeEnd - rangeStart + 1, "{n} frame", "{n} frames")}</>}</span>
      {!isWhole && <button type="button" class="btn text small" onClick={onWhole}>{t("whole clip")}</button>}
      <span class="grow"></span>
      {onSave && <button type="button" class="btn tonal small" disabled={isSaving} onClick={onSave}>
        {isSaving ? t("saving…") : t("save this frame to assets")}</button>}
      {onBuild && <button type="button" class="btn filled small" onClick={onBuild}>{t("decode frames…")}</button>}
    </div>
  );
}
