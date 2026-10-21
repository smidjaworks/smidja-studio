"use strict";

// The animate stage: build-animation's timing knobs, and the frames played
// at them. The page plays files it already holds; nothing is encoded until
// Save. The sequence strip under the player is the played order -- one tile
// per position, duplicates visible -- and where a frame's repeat count is
// set, the same knob --repeat spells on the command line.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../html.js";
import * as api from "../api.js";
import { useBanner } from "../banner.js";
import { remember, useHistory, useKnobs, useUndoKeys } from "../hooks.js";
import { StageHead } from "../chrome.js";
import { NumberField, Select, Switch, TextField } from "../components.js";

export const DEFAULTS = {
  format: "gif",
  fps: 12,
  duration: "",
  durations: "",
  holds: "",
  loop: 0,
  reverse: false,
  boomerang: false,
  scale: "",
  resize: "",
  resample: "nearest",
  background: "none",
  colors: 256,
  dither: true,
  lossless: true,
  quality: 80,
};

export function payload(knobs, repeats = {}) {
  return {
    format: knobs.format,
    fps: knobs.fps === "" ? null : Number(knobs.fps),
    duration: knobs.duration === "" ? null : Number(knobs.duration),
    durations: knobs.durations || null,
    holds: knobs.holds
      ? knobs.holds.split(",").map((part) => part.trim()).filter(Boolean)
      : [],
    repeats: Object.entries(repeats)
      .filter(([, times]) => times > 1)
      .map(([index, times]) => `${index}=${times}`),
    loop: Number(knobs.loop),
    reverse: knobs.reverse,
    boomerang: knobs.boomerang,
    scale: knobs.scale === "" ? null : Number(knobs.scale),
    resize: knobs.resize || null,
    resample: knobs.resample,
    background: knobs.background,
    colors: Number(knobs.colors),
    dither: knobs.dither,
    lossless: knobs.lossless,
    quality: Number(knobs.quality),
  };
}

export function playerStyle(plan, resample) {
  return (
    `width: ${plan.size[0]}px; max-width: 100%; image-rendering: ` +
    (resample === "nearest" ? "pixelated" : "auto")
  );
}

// One tile per played position. The stepper acts on the tile's source frame,
// so bumping any copy of a repeated frame changes it everywhere at once.
function SequenceStrip({ plan, position, repeats, onSeek, onCount, seam, v }) {
  const strip = useRef(null);

  useEffect(() => {
    const now = strip.current && strip.current.querySelector(".tile.now");
    if (now) now.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [position]);

  const countOf = (src) => repeats[src] || 1;

  return html`<div class="strip" ref=${strip}>
    ${plan.order.map(
      (src, i) => html`<div key=${i}
        class=${"tile" + (i === position ? " now" : "")}
        title=${"frame " + src + " - play " + countOf(src) + "x"}
        onClick=${() => onSeek(i)}>
        <img loading="lazy" draggable="false" alt=${"frame " + src}
             src=${api.animate.thumbUrl(src, 96, v)} />
        ${countOf(src) > 1
          ? html`<span class="times">×${countOf(src)}</span>`
          : null}
        <div class="bar">
          <button class="step-btn" title="play this frame less often"
                  disabled=${countOf(src) <= 1}
                  onClick=${(event) => {
                    event.stopPropagation();
                    onCount(src, countOf(src) - 1);
                  }}>−</button>
          <span class="src">#${src}</span>
          <button class="step-btn" title="play this frame more often"
                  onClick=${(event) => {
                    event.stopPropagation();
                    onCount(src, countOf(src) + 1);
                  }}>+</button>
        </div>
      </div>`
    )}
    ${seam && html`<div class="seam-mark" title="the loop jumps here, back to the first frame">
      <span>seam</span><span>#${seam.from} → #${seam.to}</span></div>`}
  </div>`;
}

// When the loop jumps where it starts again: the two frames, how far apart they are
// against a typical step, and what would close it.
function SeamCard({ seam, onShow, onBoomerang, onFine, v }) {
  return html`<div class="seam-card" role="group" aria-label="loop seam">
    <div class="seam-pair">
      <img src=${api.animate.thumbUrl(seam.from, 96, v)} alt=${"frame " + seam.from} />
      <span aria-hidden="true">→</span>
      <img src=${api.animate.thumbUrl(seam.to, 96, v)} alt=${"frame " + seam.to} />
    </div>
    <div class="seam-text">
      <b>The loop jumps where it starts again</b>
      <span>#${seam.from} to #${seam.to} differs by ${seam.difference.toFixed(2)}; a typical step
        is ${seam.typical.toFixed(2)}. #${seam.from} may be a frame too many (unpick it on pick),
        or the cycle may need to play there and back.</span>
    </div>
    <button class="btn tonal" onClick=${onShow}>show the seam</button>
    <button class="btn tonal" onClick=${onBoomerang}>play there and back</button>
    <button class="btn text" onClick=${onFine}>it is fine</button>
  </div>`;
}

export function AnimateStage({ stage, onSaved }) {
  const [repeats, setRepeats] = useState({});
  const [plan, setPlan] = useState(null);
  const [playing, setPlaying] = useState(false);
  const [position, setPosition] = useState(0);
  // Seams waved through with "it is fine", by where they are and how big.
  const [fine, setFine] = useState(() => new Set());
  const showBanner = useBanner();

  // The repeats are a knob of their own; a change to them re-plans with
  // the knobs as they stand.
  const { knobs, set: setKnob, setKnobs, notify } = useKnobs(
    DEFAULTS,
    async (next, reps = repeats) => {
      try {
        setPlan(await api.animate.plan(payload(next, reps)));
        setPlaying(false);
        setPosition(0);
      } catch (error) {
        setPlan(null);
        showBanner(error, true);
      }
    },
    { initial: true, key: "animate.knobs" }
  );

  // Undo steps through what the file would be made from: the knobs, the
  // repeats and the seams waved through, never where the player stands. A
  // knob turned again within half a second is the same step, so a number
  // typed or a value dragged comes back in one.
  const history = useHistory(stage.revision);
  const live = useRef(null);
  live.current = { knobs, repeats, fine };
  const before = () => ({ ...live.current });
  const set = (name, value) => {
    if (live.current.knobs[name] === value) return;
    history.record(before(), name);
    setKnob(name, value);
  };
  const restore = (state) => {
    setKnobs(state.knobs);
    remember("animate.knobs", state.knobs);
    setRepeats(state.repeats);
    setFine(state.fine);
    notify(state.knobs, state.repeats);
  };
  useUndoKeys(
    () => {
      const state = history.undo(before());
      if (state) restore(state);
    },
    () => {
      const state = history.redo(before());
      if (state) restore(state);
    }
  );

  const setCount = (src, times) => {
    const next = { ...repeats };
    if (times > 1) next[src] = times;
    else delete next[src];
    history.record(before());
    setRepeats(next);
    notify(knobs, next);
  };

  const waveThrough = (key) => {
    history.record(before());
    setFine((now) => new Set([...now, key]));
  };

  // The player: step through the played order at the durations the file
  // would store. Browsers clamp timers, so very short frames get a floor.
  const order = plan ? plan.order : [];
  const durations = plan ? plan.effective : [];
  useEffect(() => {
    if (!playing || order.length < 2) return undefined;
    const wait = Math.max(20, durations[position] || 100);
    const timer = setTimeout(
      () => setPosition((p) => (p + 1) % order.length),
      wait
    );
    return () => clearTimeout(timer);
  }, [playing, position, order, durations]);

  const step = (delta) => {
    setPlaying(false);
    setPosition((p) => (p + delta + order.length) % order.length);
  };

  const seek = (i) => {
    setPlaying(false);
    setPosition(i);
  };

  const seam = plan && plan.seam && plan.seam.jumps ? plan.seam : null;
  const seamKey = seam ? `${seam.from}-${seam.to}-${seam.difference}` : null;
  const showSeam = seam && !fine.has(seamKey);
  // Stand on the last frame, paused: the next step is the jump.
  const toSeam = () => seek(order.length - 1);

  const save = async () => {
    try {
      const data = await api.animate.save(payload(knobs, repeats));
      const sidecar = data.output.replace(/\.[^.]+$/, ".json");
      showBanner(`written to ${data.output} and ${sidecar}`);
      if (onSaved) onSaved();
    } catch (error) {
      showBanner(error, true);
    }
  };

  return html`<div class="stage">
    <${StageHead}
      title="build animation"
      count=${plan
        ? `${plan.played} of ${plan.count} frames · ${plan.total_ms}ms · ${plan.size[0]}×${plan.size[1]}`
        : `${stage.count} frames`}
      folder=${stage.input}
      actions=${html`<button class="btn tonal" disabled=${!plan || order.length < 2}
                onClick=${() => setPlaying((p) => !p)}>
          ${playing ? "pause" : "play"}
        </button>
        <button class="btn filled" disabled=${!plan} onClick=${save}>
          save animation
        </button>`}
    />
    <div class="knobs">
      <${Select} label="format" title="gif, apng or webp" value=${knobs.format}
        options=${["gif", "apng", "webp"]}
        onChange=${(e) => set("format", e.currentTarget.value)} />
      <${NumberField} label="fps" title="frames per second; clear this to set a duration instead"
        min="0.1" step="0.5" value=${knobs.fps}
        onInput=${(e) => set("fps", e.currentTarget.value)} />
      <${NumberField} label="duration" title="milliseconds per frame, every frame"
        min="1" value=${knobs.duration} placeholder="ms"
        onInput=${(e) => set("duration", e.currentTarget.value)} />
      <${TextField} label="durations"
        title="milliseconds per frame, spelled out: 100x3,500,100x2"
        value=${knobs.durations} placeholder="100x3,500"
        onInput=${(e) => set("durations", e.currentTarget.value)} />
      <${TextField} label="holds" title="hold some frames longer: last=400, 4-7=200"
        value=${knobs.holds} placeholder="last=400"
        onInput=${(e) => set("holds", e.currentTarget.value)} />
      <${NumberField} label="loop" title="times to repeat, 0 for forever"
        min="0" value=${knobs.loop}
        onInput=${(e) => set("loop", e.currentTarget.value)} />
      <${Switch} label="reverse" title="play the frames backwards"
        checked=${knobs.reverse}
        onChange=${(e) => set("reverse", e.currentTarget.checked)} />
      <${Switch} label="boomerang" title="append the return leg for a ping-pong loop"
        checked=${knobs.boomerang}
        onChange=${(e) => set("boomerang", e.currentTarget.checked)} />
      <${NumberField} label="scale" title="resize by a factor, e.g. 0.5" step="0.1"
        value=${knobs.scale} placeholder="1"
        onInput=${(e) => set("scale", e.currentTarget.value)} />
      <${TextField} label="resize" title="resize to an exact size, as WxH"
        value=${knobs.resize} placeholder="WxH"
        onInput=${(e) => set("resize", e.currentTarget.value)} />
      <${Select} label="resample" title="nearest keeps pixel art crisp"
        value=${knobs.resample}
        options=${["nearest", "bilinear", "bicubic", "lanczos"]}
        onChange=${(e) => set("resample", e.currentTarget.value)} />
      <${TextField} label="background"
        title="fill colour: none, #rrggbb[aa], a colour name, or r,g,b[,a]"
        value=${knobs.background}
        onInput=${(e) => set("background", e.currentTarget.value)} />
      ${knobs.format === "gif"
        ? html`<${NumberField} label="colors" title="gif palette size" min="2"
              max="256" value=${knobs.colors}
              onInput=${(e) => set("colors", e.currentTarget.value)} />
            <${Switch} label="dither" title="dither the gif palette"
              checked=${knobs.dither}
              onChange=${(e) => set("dither", e.currentTarget.checked)} />`
        : null}
      ${knobs.format === "webp"
        ? html`<${Switch} label="lossless" title="webp: compress losslessly"
              checked=${knobs.lossless}
              onChange=${(e) => set("lossless", e.currentTarget.checked)} />
            <${NumberField} label="quality" title="webp quality when not lossless"
              min="0" max="100" value=${knobs.quality}
              onInput=${(e) => set("quality", e.currentTarget.value)} />`
        : null}
    </div>
    <div class="cards">
      <div class="card wide">
        <div class="card-label">
          preview${plan ? ` · ${knobs.format} · ${knobs.loop === 0 || knobs.loop === "0" ? "loops forever" : `loops ${knobs.loop}×`}` : ""}
        </div>
        ${plan
          ? html`<div class="player">
              <div class="checker frame">
                ${order.length
                  ? html`<img src=${api.animate.frameUrl(order[Math.min(position, order.length - 1)], stage.revision)}
                        style=${playerStyle(plan, knobs.resample)} alt="frame" />`
                  : null}
              </div>
              <div class="controls">
                <button class="btn text" title="previous frame" disabled=${!order.length}
                        onClick=${() => step(-1)}>◀</button>
                <span class="count">
                  ${order.length ? position + 1 : 0} / ${order.length}
                </span>
                <button class="btn text" title="next frame" disabled=${!order.length}
                        onClick=${() => step(1)}>▶</button>
              </div>
            </div>
            ${order.length
              ? html`<${SequenceStrip} v=${stage.revision} plan=${plan} position=${position}
                  repeats=${repeats} onSeek=${seek} onCount=${setCount}
                  seam=${showSeam ? seam : null} />`
              : null}
            ${showSeam
              ? html`<${SeamCard} v=${stage.revision} seam=${seam} onShow=${toSeam}
                  onBoomerang=${() => set("boomerang", true)}
                  onFine=${() => waveThrough(seamKey)} />`
              : null}
            ${plan.notes.length
              ? html`<div class="notes">
                  ${plan.notes.map((note) => html`<p class="note">${note}</p>`)}
                </div>`
              : null}`
          : html`<div class="checker">
              <span class="placeholder">set the knobs to see the animation</span>
            </div>`}
      </div>
    </div>
  </div>`;
}
