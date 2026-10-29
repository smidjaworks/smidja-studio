"use strict";

// A clip on the viewer's stage (players canvas 2026-10-23, V3 with V2's frame tools). The clip
// sits above one panel, as a track sits above its own: the clip's frames are its seek bar (a
// strip of them, the frame shown marked), then play and frame steps, which frame it is on, speed,
// loop, mute and full screen. A clip is raw material for sprites, so a range is set on the strip
// by dragging its ends ([ and ] set them at the frame shown); loop plays the range, *build
// sprites* opens with the range filled in, and *save this frame* adds the frame shown to the
// gallery as a picture. The frame facts come from GET /generate/clip/{id}; a clip that is not a
// render (a library entry) has no strip and no range, only the seek bar and the rest.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { usePref } from "../lib/prefs.js";
import { Segmented } from "../ui/toggles.js";
import { IconFirst, IconFullscreen, IconLast, IconMute, IconPause, IconPlay, IconRepeat, IconStepBack,
  IconStepForward, IconVolume } from "../ui/icons.js";
import { usePlayerKeys } from "./player_keys.js";
import { defineKeys, handle } from "../lib/keymap.js";

// A clip's own keys, in the players scope: step a frame, set the range.
defineKeys("players", {
  prevFrame: { keys: [","], label: "previous frame" },
  nextFrame: { keys: ["."], label: "next frame" },
  rangeStart: { keys: ["["], label: "range start" },
  rangeEnd: { keys: ["]"], label: "range end" },
});
import { clamp, playText } from "../lib/format.js";

const STRIP = 10;
const SPEEDS = [[0.25, "¼×"], [0.5, "½×"], [1, "1×"], [2, "2×"]];
const ZOOMS = [["fit", "fit"], ["1", "1:1"], ["2", "2×"]];

const renderIdOf = (src) => {
  const m = /^\/generate\/image\/([^/?#]+)/.exec(src || "");
  return m ? m[1] : null;
};

// Where a pointer is across `el` (the element it is over by default), from 0 to 1.
export const along = (e, el) => {
  const box = (el || e.currentTarget).getBoundingClientRect();
  return clamp((e.clientX - box.left) / box.width, 0, 1);
};

export function ClipStage({ item, src, onBuild, onSaved, onError }) {
  const video = useRef(null);
  const view = useRef(null);
  const strip = useRef(null);
  const id = renderIdOf(src);
  const [info] = useAnswer(() => (id ? api.generate.clip(id) : null), [id], { empty: null });
  const frames = info && info.frames > 0 && info.fps > 0 ? info.frames : 0;
  const fps = frames ? info.fps : 0;
  const [t, setT] = useState(0);
  const [on, setOn] = useState(false);
  const [length, setLength] = useState(NaN);
  const [range, setRange] = useState(null);
  const [dragging, setDragging] = useState(null);
  const [saving, setSaving] = useState(false);
  const [loop, setLoop] = usePref("clip.loop", true, { valid: (v) => typeof v === "boolean" });
  const [speed, setSpeed] = usePref("clip.speed", 1, { valid: (v) => SPEEDS.some(([s]) => s === v) });
  const [muted, setMuted] = usePref("clip.muted", false, { valid: (v) => typeof v === "boolean" });
  const [zoom, setZoom] = usePref("clip.zoom", "fit", { valid: (v) => ZOOMS.some(([z]) => z === v) });

  const last = Math.max(0, frames - 1);
  const [a, b] = range || [0, last];
  const whole = a === 0 && b === last;
  const frameAt = (s) => clamp(Math.floor(s * fps + 1e-3), 0, last);
  const frame = frames ? frameAt(t) : 0;

  useEffect(() => { setRange(null); setT(0); }, [src]);

  // The time shown follows the clip every painted frame while it plays; the range's end loops
  // back to its start (or stops there, loop off).
  useEffect(() => {
    const el = video.current;
    if (!el) return undefined;
    let raf = 0;
    const tick = () => {
      if (frames && !whole && el.currentTime * fps >= b + 1) {
        if (loop) el.currentTime = (a + 0.5) / fps;
        else { el.pause(); el.currentTime = (b + 0.5) / fps; }
      }
      setT(el.currentTime);
      if (!el.paused) raf = requestAnimationFrame(tick);
    };
    const play = () => { setOn(true); raf = requestAnimationFrame(tick); };
    const pause = () => { setOn(false); cancelAnimationFrame(raf); setT(el.currentTime); };
    const meta = () => setLength(el.duration);
    const seeked = () => setT(el.currentTime);
    el.addEventListener("play", play);
    el.addEventListener("pause", pause);
    el.addEventListener("loadedmetadata", meta);
    el.addEventListener("seeked", seeked);
    if (!el.paused) play();
    return () => {
      cancelAnimationFrame(raf);
      el.removeEventListener("play", play);
      el.removeEventListener("pause", pause);
      el.removeEventListener("loadedmetadata", meta);
      el.removeEventListener("seeked", seeked);
    };
  }, [frames, fps, a, b, whole, loop]);

  useEffect(() => {
    const el = video.current;
    if (!el) return;
    el.loop = loop && whole;
    el.playbackRate = speed;
    el.muted = muted;
  }, [loop, whole, speed, muted]);

  const seconds = Number.isFinite(length) && length > 0 ? length : info ? info.seconds : NaN;
  const toggle = () => {
    const el = video.current;
    if (!el) return;
    if (el.paused) {
      if (frames && !whole && (frame < a || frame >= b)) el.currentTime = (a + 0.5) / fps;
      el.play().catch(() => {});
    } else el.pause();
  };
  const goFrame = (n) => {
    const el = video.current;
    if (!el || !frames) return;
    el.pause();
    el.currentTime = (clamp(n, 0, last) + 0.5) / fps;
    setT(el.currentTime);
  };
  const goFraction = (x) => {
    const el = video.current;
    if (!el) return;
    if (frames) goFrame(Math.round(x * last));
    else if (seconds > 0) { el.currentTime = x * seconds; setT(el.currentTime); }
  };
  const setEnd = (which, n) => setRange((now) => {
    const [lo, hi] = now || [0, last];
    return which === "a" ? [Math.min(n, hi), hi] : [lo, Math.max(n, lo)];
  });

  usePlayerKeys(handle("players", {
    play: (event) => { event.preventDefault(); toggle(); },
    loop: () => setLoop(!loop),
    prevFrame: () => (frames ? goFrame(frame - 1) : false),
    nextFrame: () => (frames ? goFrame(frame + 1) : false),
    rangeStart: () => (frames ? setEnd("a", frame) : false),
    rangeEnd: () => (frames ? setEnd("b", frame) : false),
  }));

  const saveFrame = () => {
    const el = video.current;
    if (!el || !el.videoWidth) return;
    const canvas = document.createElement("canvas");
    canvas.width = el.videoWidth;
    canvas.height = el.videoHeight;
    canvas.getContext("2d").drawImage(el, 0, 0);
    const data = canvas.toDataURL("image/png").split(",", 2)[1];
    const name = `${(item.label || (item.seed != null ? `seed ${item.seed}` : "clip")).replace(/[^\w-]+/g, "-")}-frame-${frame + 1}.png`;
    setSaving(true);
    api.generate.keepSource({ upload: { name, data } })
      .then((kept) => api.generate.sourceToGallery(kept.id, name))
      .then((made) => onSaved && onSaved(made.image, frame))
      .catch((e) => onError && onError(e))
      .finally(() => setSaving(false));
  };

  const scale = zoom === "fit" ? null : Number(zoom);
  const size = scale && info ? `width: ${info.width * scale}px; height: ${info.height * scale}px;` : "";
  const at = (n) => (last ? (n / last) * 100 : 0);
  const cells = frames ? Array.from({ length: Math.min(STRIP, frames) }, (_, i) =>
    Math.round((i * last) / Math.max(1, Math.min(STRIP, frames) - 1))) : [];

  const stripDown = (e) => {
    const handle = e.target.closest && e.target.closest("[data-end]");
    e.currentTarget.setPointerCapture(e.pointerId);
    if (handle) setDragging(handle.dataset.end);
    else { setDragging("seek"); goFraction(along(e)); }
  };
  const stripMove = (e) => {
    if (!dragging || !(e.buttons & 1)) return;
    const n = Math.round(along(e, strip.current) * last);
    if (dragging === "seek") goFrame(n);
    else setEnd(dragging, n);
  };

  return html`<div class="clip-stage" onClick=${(e) => e.stopPropagation()}>
    <div class=${"clip-view" + (scale ? " zoomed" : "")} ref=${view}>
      <video ref=${video} src=${src} preload="auto" playsinline class="clip-video" style=${size}
        aria-label=${item.prompt || "a video clip"} onClick=${toggle}></video>
    </div>
    <section class="clip-player" aria-label="clip player">
      ${frames
        ? html`<div class="clip-frames" ref=${strip} role="slider" tabindex="0" aria-label="frame"
            aria-valuemin="1" aria-valuemax=${frames} aria-valuenow=${frame + 1}
            onPointerDown=${stripDown} onPointerMove=${stripMove} onPointerUp=${() => setDragging(null)}>
            ${cells.map((n) => html`<img key=${n} src=${api.generate.frameUrl(id, n, 160)} alt="" draggable="false" />`)}
            ${!whole && html`<span class="clip-out" style=${`left: 0; width: ${at(a)}%`}></span>
              <span class="clip-out" style=${`left: ${at(b)}%; right: 0`}></span>`}
            <span class="clip-end" data-end="a" style=${`left: ${at(a)}%`} title="range start ([)"></span>
            <span class="clip-end b" data-end="b" style=${`left: ${at(b)}%`} title="range end (])"></span>
            <span class="clip-playhead" style=${`left: ${at(frame)}%`}></span>
          </div>`
        : html`<div class="clip-bar" role="slider" tabindex="0" aria-label="position in the clip"
            aria-valuemin="0" aria-valuemax=${Math.round(seconds) || 0} aria-valuenow=${Math.round(t)}
            onPointerDown=${(e) => { e.currentTarget.setPointerCapture(e.pointerId); goFraction(along(e)); }}
            onPointerMove=${(e) => e.buttons & 1 && goFraction(along(e))}>
            <span style=${`width: ${seconds > 0 ? (t / seconds) * 100 : 0}%`}></span>
          </div>`}
      <div class="clip-controls">
        ${frames > 0 && html`<button type="button" class="icon-btn" aria-label="first frame" title="first frame"
          onClick=${() => goFrame(whole ? 0 : a)}><${IconFirst} size="md" /></button>
          <button type="button" class="icon-btn" aria-label="previous frame" title="previous frame (,)"
            onClick=${() => goFrame(frame - 1)}><${IconStepBack} size="md" /></button>`}
        <button type="button" class="track-btn big" aria-label=${on ? "pause" : "play"} title=${on ? "pause (space)" : "play (space)"}
          onClick=${toggle}>${on ? html`<${IconPause} size="lg" />` : html`<${IconPlay} size="lg" />`}</button>
        ${frames > 0 && html`<button type="button" class="icon-btn" aria-label="next frame" title="next frame (.)"
          onClick=${() => goFrame(frame + 1)}><${IconStepForward} size="md" /></button>
          <button type="button" class="icon-btn" aria-label="last frame" title="last frame"
            onClick=${() => goFrame(whole ? last : b)}><${IconLast} size="md" /></button>`}
        <span class="clip-count">${frames ? html`<b>frame ${frame + 1} / ${frames}</b>` : ""}
          <span class="hint mono">${playText(t, { cents: true })}${frames ? ` · ${fps} fps` : ` / ${playText(seconds, { cents: true })}`}</span></span>
        <span class="grow"></span>
        <${Segmented} label="speed" value=${speed} onChange=${setSpeed} options=${SPEEDS} />
        <button type="button" class=${"icon-btn" + (loop ? " on" : "")} aria-pressed=${loop} aria-label="loop"
          title=${whole ? "loop (l)" : "loop the range (l)"} onClick=${() => setLoop(!loop)}><${IconRepeat} size="md" /></button>
        <button type="button" class=${"icon-btn" + (muted ? " on" : "")} aria-pressed=${muted} aria-label="mute"
          title=${muted ? "unmute" : "mute"} onClick=${() => setMuted(!muted)}>
          ${muted ? html`<${IconMute} size="md" />` : html`<${IconVolume} size="md" />`}</button>
        <${Segmented} label="zoom" value=${zoom} onChange=${setZoom} options=${ZOOMS} />
        <button type="button" class="icon-btn" aria-label="full screen" title="full screen"
          onClick=${() => view.current && view.current.requestFullscreen && view.current.requestFullscreen()}>
          <${IconFullscreen} size="md" /></button>
      </div>
      ${frames > 0 && html`<div class="clip-range">
        <span class="hint">${whole
          ? "range: the whole clip · drag the strip's ends, or [ ] at the frame shown"
          : html`range <b class="mono">${a + 1} – ${b + 1}</b> · ${b - a + 1} frames`}</span>
        ${!whole && html`<button type="button" class="btn text small" onClick=${() => setRange(null)}>whole clip</button>`}
        <span class="grow"></span>
        ${onSaved && html`<button type="button" class="btn tonal small" disabled=${saving} onClick=${saveFrame}>
          ${saving ? "saving…" : "save this frame to the gallery"}</button>`}
        ${onBuild && html`<button type="button" class="btn filled small"
          onClick=${() => onBuild(item, { start: a / fps, end: (b + 1) / fps, label: whole ? "" : `${a + 1} – ${b + 1}` })}>
          build sprites from ${whole ? "the clip" : `${a + 1} – ${b + 1}`}…</button>`}
      </div>`}
    </section>
  </div>`;
}
