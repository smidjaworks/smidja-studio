// Playing animation files (gif, apng, webp) frame by frame, on a clock shared by every sprite on
// the page, so a page full of them stays in step and can be paused and stepped together. The
// frames are read in anim_decode.ts and timed in anim_clock.ts; this draws them and the controls.
// Where the browser cannot decode, a sprite is the file in a plain <img>, playing on its own.
//
//   const playback = usePlayback("catalog.reel");      // playing, speed, zoom, behind; the clock
//   <PlayBar playback={playback} zooms={[1, 2, 4]} />
//   <Sprite url={url} clock={playback.clock} zoom={2} mirror />
//
// One player of its own (the lightbox's, animate's, compose's) keeps its view in useViewChoices and
// draws the same row under its picture, ViewBar: Transport, speed, zoom, onion skin, pixel grid and
// what is behind (canvas MLVWGWDS26dGAm4NevsYAT, V1).

import type { JSX } from "preact";
import { useEffect, useRef } from "../vendor/hooks.module.js";
import { t, tw } from "../lib/i18n.js";
import { Segmented, Switch } from "../ui/toggles.js";
import { IconPause, IconPlay, IconStepBack, IconStepForward } from "../ui/icons.js";
import { useAnim } from "./anim_decode.js";
import type { Anim, AnimState } from "./anim_decode.js";
import { BEHIND, frameAt, SPEEDS, VIEW_ZOOMS } from "./anim_clock.js";
import type { Clock, Playback, ViewChoices, Zoom } from "./anim_clock.js";

export { HEIGHT_OFF, loadAnim, sheetAnimUrl, standsOf, standsOff, useAnim, useAnims } from "./anim_decode.js";
export type { Anim, AnimState, SheetDraw } from "./anim_decode.js";
export {
  BEHIND, behindClass, fitScale, frameAt, sequence, useBehind, usePlayback, useViewChoices, VIEW_ZOOMS, viewScale,
} from "./anim_clock.js";
export type { Behind, Clock, Playback, ViewChoices, Zoom } from "./anim_clock.js";

// The pixel grid shows from this zoom up, when pixels are big enough to see; over an editor's
// picture, whose zooms stop at 4×, from 3×.
const GRID_FROM = 6;
const GRID_OVER_FROM = 3;

type DrawOptions = { zoom?: number; mirror?: boolean; onion?: number | null; grid?: boolean };

function drawPixelGrid(context: CanvasRenderingContext2D, anim: Anim, zoom: number, width: number, height: number) {
  // Mid-grey, not a theme colour: it has to show on whichever backdrop the viewer picked.
  context.strokeStyle = "rgba(128, 128, 128, 0.25)";
  context.lineWidth = 1;
  context.beginPath();
  for (let x = 0; x <= anim.width; x++) {
    const at = Math.round(x * zoom) + 0.5;
    context.moveTo(at, 0);
    context.lineTo(at, height);
  }
  for (let y = 0; y <= anim.height; y++) {
    const at = Math.round(y * zoom) + 0.5;
    context.moveTo(0, at);
    context.lineTo(width, at);
  }
  context.stroke();
}

// One frame on a canvas at `zoom`, pixels kept square; `onion` draws that frame (the one before)
// faintly beneath, `grid` a line around every pixel once they are big enough to see.
export function drawFrame(canvas: HTMLCanvasElement, anim: Anim, index: number,
  { zoom = 1, mirror = false, onion = null, grid = false }: DrawOptions = {}): void {
  const width = Math.max(1, Math.round(anim.width * zoom));
  const height = Math.max(1, Math.round(anim.height * zoom));
  if (canvas.width !== width) canvas.width = width;
  if (canvas.height !== height) canvas.height = height;
  const context = canvas.getContext("2d");
  if (!context) return;
  context.imageSmoothingEnabled = false;
  context.clearRect(0, 0, width, height);
  context.save();
  if (mirror) { context.translate(width, 0); context.scale(-1, 1); }
  if (onion !== null && onion !== index) {
    context.globalAlpha = 0.25;
    context.drawImage(anim.frames[onion].bitmap, 0, 0, width, height);
    context.globalAlpha = 1;
  }
  context.drawImage(anim.frames[index].bitmap, 0, 0, width, height);
  context.restore();
  if (grid && zoom >= GRID_FROM) drawPixelGrid(context, anim, zoom, width, height);
}

// The canvas a sprite draws on, redrawn when its frame changes: frame `index` when given, else
// the one `clock` is at.
function useSpriteCanvas(anim: AnimState, clock: Clock | null, index: number | null, zoom: number, mirror: boolean) {
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const shownIndex = useRef(-1);
  useEffect(() => {
    if (!anim || !canvas.current) return undefined;
    const target = canvas.current;
    shownIndex.current = -1;
    const draw = () => {
      const at = index !== null ? index : clock ? frameAt(anim, clock.time, clock.steps) : 0;
      if (at === shownIndex.current) return;
      shownIndex.current = at;
      drawFrame(target, anim, at, { zoom, mirror });
    };
    draw();
    return clock && index === null ? clock.subscribe(draw) : undefined;
  }, [anim, clock, index, zoom, mirror]);
  return canvas;
}

type SpriteProps = {
  url?: string | null;
  anim?: AnimState;
  clock?: Clock | null;
  index?: number | null;
  zoom?: number;
  mirror?: boolean;
  alt?: string;
  className?: string;
  style?: string;
};

// A sprite playing on `clock` (or showing frame `index`, when given). `anim` may be passed by a view
// that already holds it; else the file at `url` is read. Undecodable files play as a plain <img>.
export function Sprite({ url, anim: given, clock = null, index = null, zoom = 1, mirror = false, alt = "", className = "", style }: SpriteProps): JSX.Element | null {
  const read = useAnim(given === undefined ? url : null);
  const anim = given === undefined ? read : given;
  const canvas = useSpriteCanvas(anim, clock, index, zoom, mirror);
  if (anim === undefined) return <span class={"anim-sprite loading " + className} style={style}></span>;
  if (anim === null) {
    return url && !url.startsWith("sheet:")
      ? <img class={"anim-sprite px " + className + (mirror ? " flip" : "")} src={url} alt={alt} style={style} /> : null;
  }
  return <canvas ref={canvas} class={"anim-sprite " + className} role="img" aria-label={alt} style={style}></canvas>;
}

// The zoom "fit" means for files at most `tallest` px high: the largest whole zoom that keeps them
// under `room` px, so every sprite of a view still has one zoom and their sizes compare.
export const fitZoom = (zoom: Zoom, tallest: number, room: number): number =>
  (zoom === "fit" ? Math.max(1, Math.floor(room / Math.max(1, tallest))) : zoom);

type TransportProps = {
  playing: boolean;
  onToggle: () => void;
  onStep: (by: number) => void;
  keys?: boolean | string;
  playKey?: string;
  disabled?: boolean;
  children?: Children;
};

// A frame back, play / pause and a frame on: the one play control under every picture (sheet
// canvas, P2). `keys` names the keys in the titles (the player has them): true for the arrows and
// space, "space" for space alone. `playKey` is the key that plays where space is taken (edit's
// canvas, where space pans: "k"; `keys` names it alone). `disabled` greys all three (nothing to play); `children`, the
// "6 / 11" counter, sits after them.
export function Transport({ playing, onToggle, onStep, keys = false, playKey = "space", disabled = false, children = null }: TransportProps): JSX.Element {
  const withKey = (what: string, key: string) => (keys === true || keys === key ? t("{what} ({key})", { what, key }) : what);
  const back = t("a frame back");
  const forward = t("a frame on");
  const play = playing ? t("pause") : t("play");
  return (
    <span class="anim-transport">
      <button type="button" class="icon-btn" aria-label={back} title={withKey(back, "←")} disabled={disabled} onClick={() => onStep(-1)}><IconStepBack size="md" /></button>
      <button type="button" class="icon-btn anim-play" aria-label={play} title={withKey(play, playKey)} disabled={disabled}
        onClick={onToggle}>{playing ? <IconPause size="md" /> : <IconPlay size="md" />}</button>
      <button type="button" class="icon-btn" aria-label={forward} title={withKey(forward, "→")} disabled={disabled} onClick={() => onStep(1)}><IconStepForward size="md" /></button>
      {children != null && children !== false && <span class="count anim-at">{children}</span>}
    </span>
  );
}

type ViewBarProps = {
  view: ViewChoices;
  playing: boolean;
  onToggle: () => void;
  onStep: (by: number) => void;
  zooms?: Zoom[];
  keys?: boolean | string;
  disabled?: boolean;
  counter?: Children;
  extra?: Children;
  label?: string;
  className?: string;
};

// The view row under a player (V1): Transport and its counter, then speed, zoom, onion skin, pixel
// grid and what is behind, each only when `view` has it; `extra` goes at the end of the row.
// `counter` (`6 / 11`) follows Transport, as its children do.
export function ViewBar({ view, playing, onToggle, onStep, zooms = VIEW_ZOOMS, keys = false, disabled = false,
  counter = null, extra = null, label, className = "" }: ViewBarProps): JSX.Element {
  const { speed, setSpeed, zoom, setZoom, onion, setOnion, grid, setGrid, behind, setBehind } = view;
  return (
    <div class={"anim-bar" + (className ? " " + className : "")} role="toolbar" aria-label={label ?? t("playback")}>
      <Transport playing={playing} onToggle={onToggle} onStep={onStep} keys={keys} disabled={disabled}>{counter}</Transport>
      {setSpeed && <><span class="hint">{t("speed")}</span>
        <Segmented label={t("speed")} value={speed} onChange={setSpeed} options={SPEEDS} /></>}
      <span class="hint">{t("zoom")}</span>
      <Segmented label={t("zoom")} value={zoom} onChange={setZoom} options={zooms.map((option) => [option, option === "fit" ? t("fit") : `${option}×`])} />
      {setOnion && <Switch label={t("onion skin")} checked={!!onion} onChange={() => setOnion(!onion)} />}
      {setGrid && <Switch label={t("pixel grid")} checked={!!grid} onChange={() => setGrid(!grid)} />}
      <span class="hint">{t("behind")}</span>
      <Segmented label={t("behind")} value={behind} onChange={setBehind} options={BEHIND.map(([id, name]) => [id, tw(name)])} />
      {extra}
    </div>
  );
}

// The pixel grid over a picture drawn at `scale` (an <img>, a stack of them), once pixels are big
// enough to see; the canvas players draw theirs in drawFrame. It lies over its box, which is
// positioned, and takes no pointer.
export function PixelGrid({ scale }: { scale: number }): JSX.Element | null {
  if (scale < GRID_OVER_FROM) return null;
  return <span class="anim-grid" aria-hidden="true" style={`background-size: ${scale}px ${scale}px`}></span>;
}

type PlayBarProps = { playback: Playback; zooms?: Zoom[]; extra?: Children };

// Play / pause, a frame back and on, speed, zoom and what is behind, for every sprite of a view.
// `zooms` are the zooms offered; `extra` goes at the end of the bar.
export function PlayBar({ playback, zooms = ["fit", 1, 2, 4], extra = null }: PlayBarProps): JSX.Element {
  const { playing, setPlaying, step } = playback;
  return <ViewBar view={playback} playing={playing} onToggle={() => setPlaying(!playing)} onStep={step} zooms={zooms} extra={extra} />;
}
