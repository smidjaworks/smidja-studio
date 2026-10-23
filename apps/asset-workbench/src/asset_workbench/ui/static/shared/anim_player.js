"use strict";

// The animation player: one animation file big, over the page, frame by frame. Built like the
// frame set viewer (frameviewer.js): the stage, a bar under it, a strip of every frame with how long
// each shows, and a panel beside with what the caller says of it and the ways on. Onion skin draws
// the frame before faintly beneath; the pixel grid shows once pixels are big; "try a speed" plays
// every frame for the same time without changing the file.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useKeys } from "../lib/keys.js";
import { usePref } from "../lib/prefs.js";
import { Segmented, Switch } from "../ui/components.js";
import { IconPause, IconPlay, IconStepBack, IconStepForward, IconX } from "../ui/icons.js";
import { BEHIND, Sprite, behindClass, drawFrame, standsOf, useAnim } from "./anim_play.js";

const ZOOMS = ["fit", 4, 8, 16];
const TRY = [["file", "file"], [6, "6"], [8, "8"], [10, "10"], [12, "12"], [15, "15"]];
const STRIP = 64;

function order(count, pingpong) {
  const there = Array.from({ length: count }, (_, i) => i);
  return pingpong && count > 2 ? [...there, ...there.slice(1, -1).reverse()] : there;
}

// url: the animation file. title, status (a node) and facts ([[label, value]]) are the caller's;
// head is put beside the title (other animations of the same character); actions fill the foot.
export function AnimPlayer({ url, title, status = null, facts = [], head = null, actions = null, onClose }) {
  const anim = useAnim(url);
  const [pos, setPos] = useState(0); // where in the play order, not which frame
  const [playing, setPlaying] = useState(true);
  const [fps, setFps] = useState("file");
  const [onion, setOnion] = usePref("anim.player.onion", false, { scope: "global" });
  const [grid, setGrid] = usePref("anim.player.grid", true, { scope: "global" });
  const [pingpong, setPingpong] = useState(false);
  const [zoom, setZoom] = usePref("anim.player.zoom", "fit", { valid: (v) => ZOOMS.includes(v), scope: "global" });
  const [behind, setBehind] = usePref("anim.behind", "checker", { valid: (v) => BEHIND.some(([id]) => id === v), scope: "global" });
  const [room, setRoom] = useState({ w: 640, h: 480 });
  const stage = useRef(null);
  const canvas = useRef(null);

  const count = anim ? anim.frames.length : 0;
  const plays = order(count, pingpong);
  const index = count ? plays[pos % plays.length] : 0;
  const ms = (i) => (fps === "file" ? anim.frames[i].ms : 1000 / fps);

  // Another file starts at its first frame.
  useEffect(() => { setPos(0); }, [url]);
  useEffect(() => {
    if (!playing || !count) return undefined;
    const timer = setTimeout(() => setPos((p) => (p + 1) % plays.length), ms(index));
    return () => clearTimeout(timer);
  }, [playing, pos, count, fps, pingpong]);
  useEffect(() => {
    const measure = () => stage.current && setRoom({ w: stage.current.clientWidth - 32, h: stage.current.clientHeight - 32 });
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);

  const fit = anim ? Math.min(room.w / anim.width, room.h / anim.height) : 1;
  const scale = zoom === "fit" ? (fit >= 1 ? Math.floor(fit) : fit) : zoom;
  useEffect(() => {
    if (!anim || !canvas.current) return;
    const before = plays[(pos - 1 + plays.length) % plays.length];
    drawFrame(canvas.current, anim, index, { zoom: scale, onion: onion ? before : null, grid });
  }, [anim, index, scale, onion, grid]);

  const go = (frame) => { setPlaying(false); setPos(Math.max(0, plays.indexOf(frame))); };
  const step = (by) => { setPlaying(false); setPos((p) => (p + by + plays.length) % plays.length); };
  useKeys((event, key) => {
    if (key === "escape") { onClose(); return true; }
    if (event.ctrlKey || event.metaKey || event.altKey || !count) return false;
    const target = event.target;
    if (key === "arrowleft") step(-1);
    else if (key === "arrowright") step(1);
    else if (key === "home") go(0);
    else if (key === "end") go(count - 1);
    else if (key === "o") setOnion(!onion);
    else if (key === "g") setGrid(!grid);
    else if (key === " " && !(target && /^(BUTTON|A)$/.test(target.tagName))) { event.preventDefault(); setPlaying((p) => !p); }
    else return false;
    return true;
  }, { modal: true, typing: "escape" });

  const closeOnScrim = (e) => { if (e.target === e.currentTarget) onClose(); };
  const stands = standsOf(anim);
  const told = anim ? [
    ...facts,
    ["frames", `${count}, at ${anim.fps} fps · ${(anim.total / 1000).toFixed(2)} s a loop`],
    ["frame size", `${anim.width} × ${anim.height} px`],
    ...(stands ? [["stands", `${stands} px of it`]] : []),
  ] : facts;
  return html`<div class="lbx-scrim fsv anim-player" role="dialog" aria-modal="true" aria-label=${`${title}: player`} onClick=${closeOnScrim}>
    <div class="fsv-main">
      <div class=${"lbx-stage anim-stage " + behindClass(behind)} ref=${stage}>
        ${anim === undefined ? html`<span class="hint">reading the file…</span>`
          : anim === null ? html`<${Sprite} url=${url} alt=${title} className="anim-fallback" />`
          : html`<canvas ref=${canvas} class="anim-sprite" role="img" aria-label=${`${title}, frame ${index + 1} of ${count}`}></canvas>`}
        ${anim && html`<span class="anim-stage-say mono">frame ${index + 1} / ${count} · ${Math.round(ms(index))} ms · ${scale >= 1 ? scale : scale.toFixed(2)}×</span>`}
      </div>
      <div class="fsv-bar anim-bar">
        <span class="anim-transport">
          <button type="button" class="icon-btn" aria-label="a frame back" title="a frame back (←)" onClick=${() => step(-1)}><${IconStepBack} size=${14} /></button>
          <button type="button" class="icon-btn anim-play" aria-label=${playing ? "pause" : "play"} title=${playing ? "pause (space)" : "play (space)"}
            onClick=${() => setPlaying((p) => !p)}>${playing ? html`<${IconPause} size=${14} />` : html`<${IconPlay} size=${14} />`}</button>
          <button type="button" class="icon-btn" aria-label="a frame on" title="a frame on (→)" onClick=${() => step(1)}><${IconStepForward} size=${14} /></button>
        </span>
        <span class="hint">zoom</span>
        <${Segmented} label="zoom" value=${zoom} onChange=${setZoom} options=${ZOOMS.map((z) => [z, z === "fit" ? "fit" : `${z}×`])} />
        <${Switch} label="onion skin" checked=${onion} onChange=${() => setOnion(!onion)} />
        <${Switch} label="pixel grid" checked=${grid} onChange=${() => setGrid(!grid)} />
        <${Switch} label="there and back" checked=${pingpong} onChange=${() => { setPingpong(!pingpong); setPos(0); }} />
        <span class="hint">behind</span>
        <${Segmented} label="behind" value=${behind} onChange=${setBehind} options=${BEHIND} />
      </div>
      ${anim && html`<div class="fsv-strip anim-strip" role="listbox" aria-label="frames">
        ${anim.frames.map((frame, at) => html`<button type="button" key=${at} role="option" aria-selected=${at === index}
          aria-label=${`frame ${at + 1}, ${Math.round(frame.ms)} ms`} class=${"fsv-cell anim-cell " + behindClass(behind) + (at === index ? " on" : "")} onClick=${() => go(at)}>
          <${Sprite} anim=${anim} index=${at} zoom=${Math.min(STRIP / anim.height, 1.5 * STRIP / anim.width)} />
          <span class="mono">${Math.round(fps === "file" ? frame.ms : 1000 / fps)} ms</span></button>`)}
      </div>`}
      <div class="fsv-hint">← → step · space plays · home / end first and last · o onion skin · g grid · esc closes</div>
    </div>
    <aside class="lbx-panel" aria-label="about this animation">
      <div class="lbx-head">
        <span class="lbx-title" title=${title}>${title}</span>
        <span class="grow"></span>
        <button class="icon-btn" aria-label="close" title="close (esc)" onClick=${onClose}><${IconX} size=${14} /></button>
      </div>
      <div class="lbx-body">
        ${status}
        ${head}
        <dl class="anim-facts">${told.map(([label, value]) => html`<dt key=${"t" + label}>${label}</dt><dd key=${"d" + label}>${value}</dd>`)}</dl>
        <section class="lbx-block"><div class="lbx-label">try a speed</div>
          <${Segmented} label="try a speed" value=${fps} onChange=${setFps} options=${TRY} />
          <div class="hint">fps, for every frame alike; only here: the file keeps its own until it is saved again in animate</div>
        </section>
      </div>
      ${actions && html`<div class="lbx-foot anim-actions">${actions}</div>`}
    </aside>
  </div>`;
}
