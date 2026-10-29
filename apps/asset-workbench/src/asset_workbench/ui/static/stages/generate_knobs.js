"use strict";

// The clip's own knobs in generate's how card, for a video pipeline: its size (an aspect
// ratio and megapixels, when the graph sets its size with a resolution selector), its length
// (seconds, or frames), its steps, and its frame rate, shown but not set. Each comes from
// where the pipeline's graph holds it (GET /generate/knobs) and goes back as an override on
// that node, so the render patches it in like any other. A music pipeline has only the
// track's knobs (generate_track.js), under `track`.

import { html } from "../lib/html.js";
import { Select } from "../ui/select.js";
import { NumberField } from "../ui/fields.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { trackOverrides, trackValues } from "./generate_track.js";

// Sizes shaped for video, for a graph that types its size into its latent node.
export const VIDEO_SIZES = ["832x480", "480x832", "1280x720", "720x1280", "512x512"];

// The pipeline's knobs, or null for a picture pipeline or one whose graph has none. A music
// pipeline's are its track's alone: its steps and cfg stay in the optional parameters.
export function useKnobs(pipeline, kind) {
  const [knobs] = useAnswer(() => {
    if (!pipeline) return null;
    if (kind === "video") return api.generate.knobs(pipeline);
    if (kind === "audio") {
      return api.generate.knobs(pipeline)
        .then((k) => (k.track && (k.track.length || k.track.tiled) ? { track: k.track } : null));
    }
    return null;
  }, [pipeline, kind], { empty: null });
  return knobs;
}

// The values the card starts on: what the last render here used (its overrides), else the graph's.
export function initialValues(knobs, overrides) {
  const saved = (k, widget) => (k && overrides && overrides[k.node] && overrides[k.node][widget]);
  const pick = (k, widget, fallback) => String(saved(k, widget) ?? fallback);
  const size = knobs.size && knobs.size.mode === "aspect" ? knobs.size : null;
  return {
    aspect: size ? pick(size, "aspect_ratio", size.aspect.value) : "",
    megapixels: size ? pick(size, "megapixels", size.megapixels.value) : "",
    duration: knobs.duration ? pick(knobs.duration, "value", knobs.duration.value) : "",
    frames: knobs.frames ? pick(knobs.frames, knobs.frames.widget, knobs.frames.value) : "",
    steps: knobs.steps ? pick(knobs.steps, "steps", knobs.steps.value) : "",
    track: knobs.track ? trackValues(knobs.track, overrides) : {},
  };
}

const num = (text) => (String(text).trim() === "" ? null : Number(text));

// As the graph's math node works it out (services/media_knobs.frames_for).
export function framesFor(seconds, snap) {
  const frames = Math.max(snap.min, Math.round(seconds * snap.per_second));
  return snap.step > 1 ? frames + ((((snap.min - frames) % snap.step) + snap.step) % snap.step) : frames;
}

// What one clip will be: its frame count and its length in seconds, as far as the graph says.
export function clipLength(knobs, values) {
  if (!knobs) return null;
  const fps = knobs.fps ? Number(knobs.fps.value) : null;
  if (knobs.duration) {
    const s = num(values.duration);
    if (s === null || !(s > 0)) return null;
    const snap = knobs.duration.snap;
    if (snap) {
      const frames = framesFor(s, snap);
      return { frames, seconds: frames / snap.per_second };
    }
    return { frames: fps ? Math.round(s * fps) : null, seconds: s };
  }
  if (knobs.frames) {
    const frames = num(values.frames);
    if (frames === null) return null;
    return { frames, seconds: fps ? frames / fps : null };
  }
  return null;
}

// "W:H" at the start of an aspect ratio's name, and a size near `megapixels` at that ratio.
export function sizeFor(aspect, megapixels, multiple) {
  const m = /^(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)/.exec(aspect || "");
  const mp = Number(megapixels);
  if (!m || !(mp > 0)) return null;
  const ratio = Number(m[1]) / Number(m[2]);
  const step = multiple || 1;
  const round = (n) => Math.max(step, Math.round(n / step) * step);
  return [round(Math.sqrt(mp * 1e6 * ratio)), round(Math.sqrt((mp * 1e6) / ratio))];
}

// The knobs as overrides on their nodes: `{node: {widget: value}}`.
export function knobOverrides(knobs, values) {
  const out = {};
  const put = (node, widget, value) => { (out[node] ||= {})[widget] = value; };
  if (!knobs) return out;
  const size = knobs.size && knobs.size.mode === "aspect" ? knobs.size : null;
  if (size && values.aspect) put(size.node, "aspect_ratio", values.aspect);
  if (size && num(values.megapixels) > 0) put(size.node, "megapixels", num(values.megapixels));
  if (knobs.duration && num(values.duration) > 0) put(knobs.duration.node, "value", num(values.duration));
  if (knobs.frames && num(values.frames) > 0) put(knobs.frames.node, knobs.frames.widget, Math.round(num(values.frames)));
  if (knobs.steps && num(values.steps) > 0) put(knobs.steps.node, "steps", Math.round(num(values.steps)));
  for (const [node, widgets] of Object.entries(trackOverrides(knobs.track, values.track || {}))) {
    out[node] = { ...(out[node] || {}), ...widgets };
  }
  return out;
}

// The `node::widget` keys the card shows, so the optional parameters do not show them twice.
export function knobKeys(knobs) {
  return new Set(Object.entries(knobOverrides(knobs, { aspect: "x", megapixels: 1, duration: 1, frames: 1, steps: 1, track: { length: 1, tiled: true } }))
    .flatMap(([node, widgets]) => Object.keys(widgets).map((w) => `${node}::${w}`)));
}

const secs = (s) => `${Number(s.toFixed(2))} s`;

export function ClipKnobs({ knobs, values, onChange, disabled }) {
  const size = knobs.size && knobs.size.mode === "aspect" ? knobs.size : null;
  const set = (key) => (e) => onChange({ ...values, [key]: e.currentTarget.value });
  const length = clipLength(knobs, values);
  const made = size ? sizeFor(values.aspect, values.megapixels, size.multiple) : null;
  const snap = knobs.duration && knobs.duration.snap;
  return html`<div class="clip-knobs" role="group" aria-label="the clip">
    ${size && html`
      <${Select} label="aspect ratio" value=${values.aspect} disabled=${disabled}
        options=${size.aspect.options.includes(values.aspect) ? size.aspect.options : [values.aspect, ...size.aspect.options]}
        onChange=${set("aspect")} />
      <${NumberField} label="megapixels" min="0.05" max="4" step="0.05" value=${values.megapixels} disabled=${disabled}
        onInput=${set("megapixels")} />
      <div class="knob-readout">
        <b>${made ? `≈ ${made[0]} × ${made[1]}` : "—"}</b>
        <span class="hint">${size.source}${size.multiple ? ` · multiple of ${size.multiple}` : ""}</span>
      </div>`}
    ${knobs.duration && html`
      <${NumberField} label="duration" min="0.1" max="60" step="0.5" unit="s" value=${values.duration} disabled=${disabled}
        onInput=${set("duration")} />
      <div class="knob-readout wide">
        <span>${length && length.frames != null
          ? html`<b>→ ${length.frames} frames ≈ ${secs(length.seconds)}</b>${knobs.fps ? html` <span class="hint">at ${knobs.fps.value} fps</span>` : ""}`
          : html`<span class="hint">in seconds</span>`}</span>
        <span class="hint">${snap
          ? `rounded to ${snap.min}, ${snap.min + snap.step}, ${snap.min + 2 * snap.step} … frames (${snap.step} apart) · `
          : ""}${knobs.duration.source}</span>
      </div>`}
    ${knobs.frames && html`
      <${NumberField} label="frames" min="1" max="2000" value=${values.frames} disabled=${disabled} onInput=${set("frames")} />
      <div class="knob-readout wide">
        <b>${length && length.seconds ? `≈ ${secs(length.seconds)}` : ""}</b>
        <span class="hint">${knobs.frames.source} · ${knobs.frames.widget}</span>
      </div>`}
    ${knobs.steps && html`<${NumberField} label="steps" min="1" max="200" value=${values.steps} disabled=${disabled}
      onInput=${set("steps")} />`}
    ${knobs.fps && html`<div class="knob">
      <span class="knob-label">frame rate</span>
      <span class="knob-fixed" title="the frame rate the workflow saves at; set it in ComfyUI">${knobs.fps.value} fps · fixed</span>
    </div>`}
    ${(knobs.steps || knobs.fps) && html`<div class="knob-readout">
      <span class="hint">${[knobs.steps && `steps on ${knobs.steps.source}`, knobs.fps && `fps from ${knobs.fps.source}`].filter(Boolean).join(" · ")}</span>
    </div>`}
  </div>`;
}
