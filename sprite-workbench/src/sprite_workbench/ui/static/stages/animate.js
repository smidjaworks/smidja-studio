"use strict";

// The animate stage: build-animation's timing knobs, and the frames played
// at them. The page plays files it already holds; nothing is encoded until
// Save.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { folderName, html } from "../html.js";
import { postJson } from "../api.js";
import {
  NumberField,
  Select,
  Switch,
  TextField,
  useBanner,
  useDebounced,
} from "../components.js";

const DEFAULTS = {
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

function payload(knobs) {
  return {
    format: knobs.format,
    fps: knobs.fps === "" ? null : Number(knobs.fps),
    duration: knobs.duration === "" ? null : Number(knobs.duration),
    durations: knobs.durations || null,
    holds: knobs.holds
      ? knobs.holds.split(",").map((part) => part.trim()).filter(Boolean)
      : [],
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

function playerStyle(plan, resample) {
  return (
    `width: ${plan.size[0]}px; max-width: 100%; image-rendering: ` +
    (resample === "nearest" ? "pixelated" : "auto")
  );
}

export function AnimateStage({ stage, onSaved }) {
  const [knobs, setKnobs] = useState(DEFAULTS);
  const [plan, setPlan] = useState(null);
  const [playing, setPlaying] = useState(false);
  const [position, setPosition] = useState(0);
  const [banner, showBanner] = useBanner();

  const replan = useDebounced(async (body) => {
    try {
      const next = await postJson("/animate/plan", body);
      setPlan(next);
      setPlaying(false);
      setPosition(0);
    } catch (error) {
      setPlan(null);
      showBanner(String(error), true);
    }
  }, 250);

  useEffect(() => {
    replan(payload(DEFAULTS));
  }, []);

  const set = (name, value) => {
    const next = { ...knobs, [name]: value };
    setKnobs(next);
    replan(payload(next));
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

  const save = async () => {
    try {
      const data = await postJson("/animate/save", payload(knobs));
      const sidecar = data.output.replace(/\.[^.]+$/, ".json");
      showBanner(`written to ${data.output} and ${sidecar}`);
      if (onSaved) onSaved();
    } catch (error) {
      showBanner(String(error), true);
    }
  };

  return html`<div class="stage">
    <div class="row">
      <span class="title">${folderName(stage.input)}</span>
      <span class="count">
        ${plan ? `${plan.played} of ${plan.count} frames` : `${stage.count} frames`}
      </span>
      <span class="grow"></span>
      <button class="btn tonal" disabled=${!plan || order.length < 2}
              onClick=${() => setPlaying((p) => !p)}>
        ${playing ? "pause" : "play"}
      </button>
      <button class="btn filled" disabled=${!plan} onClick=${save}>
        save animation
      </button>
    </div>
    <div class="row knobs">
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
    ${plan
      ? html`<div class="player">
          <div class="checker frame">
            ${order.length
              ? html`<img src=${"/animate/frame/" + order[Math.min(position, order.length - 1)]}
                    style=${playerStyle(plan, knobs.resample)} alt="frame" />`
              : null}
          </div>
          <div class="controls">
            <button class="btn text" title="previous frame" disabled=${!order.length}
                    onClick=${() => step(-1)}>&#9664;</button>
            <span class="count">
              ${order.length ? position + 1 : 0} / ${order.length}
              &middot; ${plan.total_ms}ms &middot; ${plan.size[0]}x${plan.size[1]}
            </span>
            <button class="btn text" title="next frame" disabled=${!order.length}
                    onClick=${() => step(1)}>&#9654;</button>
          </div>
        </div>
        ${plan.notes.length
          ? html`<div class="notes">
              ${plan.notes.map((note) => html`<p class="note">${note}</p>`)}
            </div>`
          : null}`
      : html`<div class="stats">set the knobs to see the animation</div>`}
    ${banner}
  </div>`;
}
