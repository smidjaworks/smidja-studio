"use strict";

// The animation player: one animation file big, over the page, frame by frame. Built like the
// frame set viewer (frameviewer.js): the stage, a bar under it, a strip of every frame with how long
// each shows, and a panel beside with what the caller says of it and the ways on. Onion skin draws
// the frame before faintly beneath; the pixel grid shows once pixels are big; "try a speed" plays
// every frame for the same time without changing the file.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { defineKeys, handle } from "../lib/keymap.js";

// The animation player's own keys, in the viewer scope.
defineKeys("viewer", {
  onion: { keys: ["o"], label: "onion skin" },
  grid: { keys: ["g"], label: "grid" },
});
import { usePref } from "../lib/prefs.js";
import { Segmented, Switch } from "../ui/components.js";
import { BEHIND, Sprite, Transport, behindClass, drawFrame, sequence, standsOf, useAnim } from "./anim_play.js";
import { FrameStrip, useViewerKeys, ViewerShell } from "./viewer_shell.js";
import { Loading } from "../ui/empty.js";
import { Facts } from "../ui/facts.js";

const ZOOMS = ["fit", 4, 8, 16];
const TRY = [["file", "file"], [6, "6"], [8, "8"], [10, "10"], [12, "12"], [15, "15"]];
const STRIP = 64;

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
  const plays = sequence(count, pingpong);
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
  // Until the file is read there is nothing to step; Escape still closes.
  useViewerKeys(count ? {
    onClose,
    step,
    home: () => go(0),
    end: () => go(count - 1),
    toggle: () => setPlaying((p) => !p),
    keys: handle("viewer", {
      onion: () => setOnion(!onion),
      grid: () => setGrid(!grid),
    }),
  } : { onClose });

  const stands = standsOf(anim);
  const told = anim ? [
    ...facts,
    ["frames", `${count}, at ${anim.fps} fps · ${(anim.total / 1000).toFixed(2)} s a loop`],
    ["frame size", `${anim.width} × ${anim.height} px`],
    ...(stands ? [["stands", `${stands} px of it`]] : []),
  ] : facts;
  const main = html`<div class="fsv-main">
      <div class=${"lbx-stage anim-stage " + behindClass(behind)} ref=${stage}>
        ${anim === undefined ? html`<${Loading} inline>reading the file…<//>`
          : anim === null ? html`<${Sprite} url=${url} alt=${title} className="anim-fallback" />`
          : html`<canvas ref=${canvas} class="anim-sprite" role="img" aria-label=${`${title}, frame ${index + 1} of ${count}`}></canvas>`}
        ${anim && html`<span class="anim-stage-say mono">frame ${index + 1} / ${count} · ${Math.round(ms(index))} ms · ${scale >= 1 ? scale : scale.toFixed(2)}×</span>`}
      </div>
      <div class="fsv-bar anim-bar">
        <${Transport} playing=${playing} onToggle=${() => setPlaying((p) => !p)} onStep=${step} keys />
        <span class="hint">zoom</span>
        <${Segmented} label="zoom" value=${zoom} onChange=${setZoom} options=${ZOOMS.map((z) => [z, z === "fit" ? "fit" : `${z}×`])} />
        <${Switch} label="onion skin" checked=${onion} onChange=${() => setOnion(!onion)} />
        <${Switch} label="pixel grid" checked=${grid} onChange=${() => setGrid(!grid)} />
        <${Switch} label="there and back" checked=${pingpong} onChange=${() => { setPingpong(!pingpong); setPos(0); }} />
        <span class="hint">behind</span>
        <${Segmented} label="behind" value=${behind} onChange=${setBehind} options=${BEHIND} />
      </div>
      ${anim && html`<${FrameStrip} className="anim-strip" count=${count} index=${index} onPick=${go}
        cellClass=${"anim-cell " + behindClass(behind)} cellLabel=${(at) => `frame ${at + 1}, ${Math.round(anim.frames[at].ms)} ms`}
        cell=${(at) => html`<${Sprite} anim=${anim} index=${at} zoom=${Math.min(STRIP / anim.height, 1.5 * STRIP / anim.width)} />
          <span class="mono">${Math.round(ms(at))} ms</span>`} />`}
      <div class="fsv-hint">← → step · space plays · home / end first and last · o onion skin · g grid · esc closes</div>
    </div>`;
  return html`<${ViewerShell} className="fsv anim-player" label=${`${title}: player`} main=${main} panelLabel="about this animation"
    title=${title} titleTip=${title} foot=${actions} footClass="anim-actions" onClose=${onClose}>
        ${status}
        ${head}
        <${Facts} className="anim-facts" items=${told} />
        <section class="lbx-block"><div class="lbx-label">try a speed</div>
          <${Segmented} label="try a speed" value=${fps} onChange=${setFps} options=${TRY} />
          <div class="hint">fps, for every frame alike; only here: the file keeps its own until it is saved again in animate</div>
        </section>
  <//>`;
}
