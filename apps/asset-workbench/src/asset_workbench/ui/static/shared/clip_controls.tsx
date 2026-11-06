// The parts of a clip's player under the stage (clip_player.tsx): the strip of its frames that is
// its seek bar and range, a plain seek bar for a clip with no frame facts, the row of controls,
// and the range row with its ways on. The clip's state and transport are clip_player.tsx's; these
// only draw it and say what was pressed.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { clamp, playText } from "../lib/format.js";
import { Segmented } from "../ui/toggles.js";
import { t, tn } from "../lib/i18n.js";
import { IconFirst, IconFullscreen, IconLast, IconMute, IconPause, IconPlay, IconRepeat, IconStepBack,
  IconStepForward, IconVolume } from "../ui/icons.js";
import { Thumb } from "./thumb.js";

const STRIP = 10;
export const SPEEDS: [number, string][] = [[0.25, "¼×"], [0.5, "½×"], [1, "1×"], [2, "2×"]];
export const ZOOMS: [string, string][] = [["fit", "fit"], ["1", "1:1"], ["2", "2×"]];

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

// What the person set for every clip: loop, speed, mute and zoom.
export type ClipPrefs = {
  loop: boolean;
  setLoop: (loop: boolean) => void;
  speed: number;
  setSpeed: (speed: number) => void;
  muted: boolean;
  setMuted: (muted: boolean) => void;
  zoom: string;
  setZoom: (zoom: string) => void;
};

// The frame shown cells along the strip, spread over the clip.
function stripCells(frames: number, last: number): number[] {
  const shown = Math.min(STRIP, frames);
  return Array.from({ length: shown }, (_, at) => Math.round((at * last) / Math.max(1, shown - 1)));
}

type FrameStripProps = {
  clip: ClipFrames;
  onGoFrame: (frame: number) => void;
  onGoFraction: (fraction: number) => void;
  onSetEnd: (end: RangeEnd, frame: number) => void;
};

// The clip's frames as its seek bar: a press seeks, a press on an end of the range drags it.
export function ClipFrameStrip({ clip, onGoFrame, onGoFraction, onSetEnd }: FrameStripProps): JSX.Element {
  const { id, frames, last, frame, rangeStart, rangeEnd, isWhole } = clip;
  const [dragging, setDragging] = useState<RangeEnd | "seek" | null>(null);
  const percent = (at: number) => (last ? (at / last) * 100 : 0);
  const handleDown = (event: PointerEvent) => {
    const end = (event.target as HTMLElement).closest?.("[data-end]") as HTMLElement | null;
    (event.currentTarget as Element).setPointerCapture(event.pointerId);
    if (end) setDragging(end.dataset.end as RangeEnd);
    else { setDragging("seek"); onGoFraction(along(event)); }
  };
  const handleMove = (event: PointerEvent) => {
    if (!dragging || !(event.buttons & 1)) return;
    const at = Math.round(along(event, event.currentTarget as Element) * last);
    if (dragging === "seek") onGoFrame(at);
    else onSetEnd(dragging, at);
  };
  return (
    <div class="clip-frames" role="slider" tabindex={0} aria-label={t("frame")}
      aria-valuemin={1} aria-valuemax={frames} aria-valuenow={frame + 1}
      onPointerDown={handleDown} onPointerMove={handleMove} onPointerUp={() => setDragging(null)}>
      {stripCells(frames, last).map((at) => <Thumb key={at} src={api.generate.frameUrl(id || "", at, 160)} draggable={false} lazy={false} />)}
      {!isWhole && (
        <>
          <span class="clip-out" style={`left: 0; width: ${percent(rangeStart)}%`}></span>
          <span class="clip-out" style={`left: ${percent(rangeEnd)}%; right: 0`}></span>
        </>
      )}
      <span class="clip-end" data-end="a" style={`left: ${percent(rangeStart)}%`} title={t("range start ([)")}></span>
      <span class="clip-end b" data-end="b" style={`left: ${percent(rangeEnd)}%`} title={t("range end (])")}></span>
      <span class="clip-playhead" style={`left: ${percent(frame)}%`}></span>
    </div>
  );
}

type SeekBarProps = { time: number; seconds: number; onGoFraction: (fraction: number) => void };

// A clip with no frame facts (a library entry): a plain bar of where it is.
export function ClipSeekBar({ time, seconds, onGoFraction }: SeekBarProps): JSX.Element {
  return (
    <div class="clip-bar" role="slider" tabindex={0} aria-label={t("position in the clip")}
      aria-valuemin={0} aria-valuemax={Math.round(seconds) || 0} aria-valuenow={Math.round(time)}
      onPointerDown={(event) => { event.currentTarget.setPointerCapture(event.pointerId); onGoFraction(along(event)); }}
      onPointerMove={(event) => event.buttons & 1 && onGoFraction(along(event))}>
      <span style={`width: ${seconds > 0 ? (time / seconds) * 100 : 0}%`}></span>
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
          <button type="button" class="icon-btn" aria-label={t("previous frame")} title={t("previous frame (,)")}
            onClick={() => onGoFrame(frame - 1)}><IconStepBack size="md" /></button>
        </>
      )}
      <button type="button" class="track-btn big" aria-label={isPlaying ? t("pause") : t("play")} title={isPlaying ? t("pause (space)") : t("play (space)")}
        onClick={onToggle}>{isPlaying ? <IconPause size="lg" /> : <IconPlay size="lg" />}</button>
      {frames > 0 && (
        <>
          <button type="button" class="icon-btn" aria-label={t("next frame")} title={t("next frame (.)")}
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

type OptionsProps = { prefs: ClipPrefs; isWhole: boolean; onFullScreen: () => void };

// Speed, loop, mute, zoom and full screen.
function ClipOptions({ prefs, isWhole, onFullScreen }: OptionsProps): JSX.Element {
  const { loop, setLoop, speed, setSpeed, muted, setMuted, zoom, setZoom } = prefs;
  return (
    <>
      <Segmented label={t("speed")} value={speed} onChange={setSpeed} options={SPEEDS} />
      <button type="button" class={"icon-btn" + (loop ? " on" : "")} aria-pressed={loop} aria-label={t("loop")}
        title={isWhole ? t("loop (l)") : t("loop the range (l)")} onClick={() => setLoop(!loop)}><IconRepeat size="md" /></button>
      <button type="button" class={"icon-btn" + (muted ? " on" : "")} aria-pressed={muted} aria-label={t("mute")}
        title={muted ? t("unmute") : t("mute")} onClick={() => setMuted(!muted)}>
        {muted ? <IconMute size="md" /> : <IconVolume size="md" />}</button>
      <Segmented label={t("zoom")} value={zoom} onChange={setZoom} options={ZOOMS} />
      <button type="button" class="icon-btn" aria-label={t("full screen")} title={t("full screen")} onClick={onFullScreen}>
        <IconFullscreen size="md" /></button>
    </>
  );
}

type ControlsProps = PlayButtonsProps & Omit<OptionsProps, "isWhole">;

export function ClipControls({ prefs, onFullScreen, ...play }: ControlsProps): JSX.Element {
  return (
    <div class="clip-controls">
      <ClipPlayButtons {...play} />
      <span class="grow"></span>
      <ClipOptions prefs={prefs} isWhole={play.clip.isWhole} onFullScreen={onFullScreen} />
    </div>
  );
}

type RangeRowProps = {
  clip: ClipFrames;
  isSaving: boolean;
  onWhole: () => void;
  onSave?: (() => void) | null;
  onBuild?: (() => void) | null;
};

// The range set, a way back to the whole clip, and the ways on: keep the frame shown, build sprites.
export function ClipRangeRow({ clip, isSaving, onWhole, onSave, onBuild }: RangeRowProps): JSX.Element {
  const { rangeStart, rangeEnd, isWhole } = clip;
  return (
    <div class="clip-range">
      <span class="hint">{isWhole
        ? t("range: the whole clip · drag the strip's ends, or [ ] at the frame shown")
        : <>{t("range")} <b class="mono">{rangeStart + 1} – {rangeEnd + 1}</b> · {tn(rangeEnd - rangeStart + 1, "{n} frame", "{n} frames")}</>}</span>
      {!isWhole && <button type="button" class="btn text small" onClick={onWhole}>{t("whole clip")}</button>}
      <span class="grow"></span>
      {onSave && <button type="button" class="btn tonal small" disabled={isSaving} onClick={onSave}>
        {isSaving ? t("saving…") : t("save this frame to assets")}</button>}
      {onBuild && <button type="button" class="btn filled small" onClick={onBuild}>
        {t("build sprites from {what}…", { what: isWhole ? t("the clip") : `${rangeStart + 1} – ${rangeEnd + 1}` })}</button>}
    </div>
  );
}
