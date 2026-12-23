// The frame of every full-size viewer over the page: a picture with its details (the lightbox),
// a frame set's frames, an animation's frames. A scrim, the stage column the caller fills, and a
// panel beside it: a head with the title, the caller's tools and close, a body, and a foot.
// The pieces the stage column repeats are here too: the previous / next arrows over the stage,
// the strip of frames under it, the play bar between them, the frames fetched up front, and the
// one key layer that steps, plays and closes.

import type { JSX } from "preact";
import { useEffect, useRef } from "../vendor/hooks.module.js";
import { useKeys } from "../lib/keys.js";
import { defineKeys } from "../lib/keymap.js";
import { IconButton } from "../ui/icon_button.js";
import { IconChevronLeft, IconChevronRight, IconX } from "../ui/icons.js";
import { NumberField } from "../ui/fields.js";
import { useFocusInside } from "../ui/dialog.js";
import { Transport } from "./anim_play.js";
import { t } from "../lib/i18n.js";
import { classes, clamp } from "../lib/format.js";

// A click on the element itself, not on what it holds, closes: the scrim, the stage's margin.
export const closeOnSelf = (onClose: () => void) => (event: MouseEvent): void => {
  if (event.target === event.currentTarget) onClose();
};

type ViewerShellProps = {
  label: string;
  className?: string;
  main: Children;
  panelLabel?: string;
  title: Children;
  titleTip?: string;
  tools?: Children;
  tabs?: Children;
  foot?: Children;
  footClass?: string;
  onClose: () => void;
  children?: Children;
};

// label: the viewer's accessible name. main: the stage column (a `.lbx-stage`, or an `.fsv-main`
// holding one with its bar and strip). The panel: `title` (with `titleTip`), `tools` before the
// close button, `tabs` under the head, children as the body, `foot` (with `footClass`) at the foot.
// Focus moves onto the scrim as it opens and back to what had it (the tile pressed) as it closes.
export function ViewerShell({ label, className = "", main, panelLabel, title, titleTip, tools = null, tabs = null, foot = null, footClass = "", onClose, children }: ViewerShellProps): JSX.Element {
  const scrimRef = useFocusInside();
  return (
    <div ref={scrimRef} tabindex={-1} class={classes("lbx-scrim", className)} role="dialog" aria-modal="true" aria-label={label}
      onClick={closeOnSelf(onClose)}>
      {main}
      <aside class="lbx-panel" aria-label={panelLabel || label}>
        <div class="lbx-head">
          <span class="lbx-title" title={titleTip}>{title}</span>
          <span class="grow"></span>
          {tools}
          <IconButton icon={IconX} label={t("close")} onClick={onClose} />
        </div>
        {tabs}
        <div class="lbx-body">{children}</div>
        {foot && <div class={classes("lbx-foot", footClass)}>{foot}</div>}
      </aside>
    </div>
  );
}

type StageNavProps = { index: number; last: number; onGo: (index: number) => void; noun?: "image" | "frame" };

// The previous and next arrows over a stage, for `index` of `last + 1`; `noun` names what they step.
export function StageNav({ index, last, onGo, noun = "image" }: StageNavProps): JSX.Element {
  return (
    <>
      <IconButton icon={IconChevronLeft} size="lg" look="btn tonal small lbx-nav prev" label={noun === "frame" ? t("previous frame") : t("previous image")}
        disabled={index <= 0} onClick={() => onGo(index - 1)} />
      <IconButton icon={IconChevronRight} size="lg" look="btn tonal small lbx-nav next" label={noun === "frame" ? t("next frame") : t("next image")}
        disabled={index >= last} onClick={() => onGo(index + 1)} />
    </>
  );
}

// What every viewer answers (the `viewer` scope of lib/keymap.js, listed in settings but fixed);
// each viewer declares its own keys in the same scope and answers them through `handle`.
defineKeys("viewer", {
  close: { keys: ["escape"], label: t("close"), fixed: true },
  step: { keys: ["arrowleft", "arrowright"], label: t("previous, next"), fixed: true },
  ends: { keys: ["home", "end"], label: t("first, last"), fixed: true, hint: false },
  play: { keys: ["space"], label: t("play, pause"), fixed: true },
});

type ViewerKeys = {
  onClose: () => void;
  step?: ((by: number) => void) | null;
  home?: (() => void) | null;
  end?: (() => void) | null;
  toggle?: (() => void) | null;
  keys?: ((event: KeyboardEvent, key: string) => boolean) | null;
  onUp?: ((event: KeyboardEvent, key: string) => void) | null;
  active?: boolean;
  // In the window and not over it: the app's own keys still answer.
  inPlace?: boolean;
};

export const isOnControl = (event: KeyboardEvent): boolean =>
  !!event.target && /^(BUTTON|A)$/.test((event.target as HTMLElement).tagName);

// A viewer's keys, as one modal layer (nothing under it hears a key; Escape closes even from a
// field): left / right `step(-1 | 1)`, home and end, space `toggle()` (not on a focused button,
// which space presses), then `keys(event, key)` for the viewer's own, true when it took one.
// `onUp(event, key)` hears a key let go. `inPlace`: no modal layer.
export function useViewerKeys({ onClose, step = null, home = null, end = null, toggle = null, keys = null, onUp = null, active = true, inPlace = false }: ViewerKeys): void {
  useKeys((event: KeyboardEvent, key: string) => {
    if (key === "escape") { onClose(); return true; }
    if (event.ctrlKey || event.metaKey || event.altKey) return false;
    if (step && key === "arrowleft") step(-1);
    else if (step && key === "arrowright") step(1);
    else if (home && key === "home") home();
    else if (end && key === "end") end();
    else if (toggle && key === " " && !isOnControl(event)) { event.preventDefault(); toggle(); }
    else return !!(keys && keys(event, key));
    return true;
  }, { modal: !inPlace, typing: "escape", active, onUp });
}

type FrameStripProps = {
  count: number;
  index: number;
  onPick: (at: number) => void;
  cell: (at: number) => Children;
  cellLabel?: (at: number) => string;
  cellClass?: string;
  className?: string;
  label?: string;
};

// Every frame as a small cell under the stage, the one shown marked; it scrolls to keep that one
// in view. `cell(at)` draws a cell's inside, `cellLabel(at)` names it, `cellClass` adds to `.fsv-cell`.
// One tab stop: the cell shown takes Tab, and the focus follows it as the viewer steps.
export function FrameStrip({ count, index, onPick, cell, cellLabel = (at) => t("frame {n}", { n: at + 1 }), cellClass = "", className = "", label = t("frames") }: FrameStripProps): JSX.Element {
  const strip = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    const shown = strip.current?.children[index] as HTMLElement | undefined;
    if (!shown) return;
    shown.scrollIntoView({ block: "nearest", inline: "nearest" });
    if (strip.current!.contains(document.activeElement)) shown.focus({ preventScroll: true });
  }, [index]);
  return (
    <div class={classes("fsv-strip", className)} ref={strip} role="listbox" aria-label={label}>
      {Array.from({ length: count }, (_, at) => (
        <button type="button" key={at} role="option" aria-selected={at === index} aria-label={cellLabel(at)} tabindex={at === index ? 0 : -1}
          class={classes("fsv-cell", cellClass, at === index && "on")} onClick={() => onPick(at)}>
          {cell(at)}</button>
      ))}
    </div>
  );
}

// How fast frames play, in frames a second.
const FPS_MIN = 1;
const FPS_MAX = 60;

// The speed as typed in the bar's field; `fallback` while it holds no number.
export const rateOf = (typed: string, fallback: number): number => clamp(Number(typed) || fallback, FPS_MIN, FPS_MAX);

type FramesBarProps = {
  playing: boolean;
  onToggle: () => void;
  onStep: (by: number) => void;
  counter: Children;
  fps: string;
  onFps: (fps: string) => void;
};

// The bar between a frames viewer's stage and its strip: a frame back, play and a frame on with
// the `counter` ("frame 3 / 12"), and the frames a second as typed (`rateOf`).
export function FramesBar({ playing, onToggle, onStep, counter, fps, onFps }: FramesBarProps): JSX.Element {
  return (
    <div class="fsv-bar">
      <Transport playing={playing} onToggle={onToggle} onStep={onStep}>
        <span class="mono fsv-at">{counter}</span></Transport>
      <span class="grow"></span>
      <div class="fsv-fps"><NumberField label={t("fps")} value={fps} min={FPS_MIN} max={FPS_MAX} step={1}
        onInput={(event) => onFps(event.currentTarget.value)} /></div>
    </div>
  );
}

// Every frame a viewer may show, fetched once up front so playing does not wait on each one;
// let go as the viewer closes or the list changes.
export function usePreloaded(srcs: string[]): void {
  useEffect(() => {
    const held = srcs.map((src) => {
      const image = new Image();
      image.src = src;
      return image;
    });
    return () => held.forEach((image) => { image.src = ""; });
  }, [srcs.join("\n")]);
}
