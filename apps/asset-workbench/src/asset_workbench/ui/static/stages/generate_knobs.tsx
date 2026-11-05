// The clip's own knobs in generate's how card, for a video pipeline: its size (an aspect
// ratio and megapixels, when the graph sets its size with a resolution selector), its length
// (seconds, or frames), its steps, and its frame rate, shown but not set. Each comes from
// where the pipeline's graph holds it (GET /generate/knobs) and goes back as an override on
// that node, so the render patches it in like any other. A music pipeline has only the
// track's knobs (generate_track.tsx), under `track`.

import type { JSX } from "preact";
import { Select } from "../ui/select.js";
import { NumberField } from "../ui/fields.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { trackOverrides, trackValues } from "./generate_track.js";
import type { Overrides, TrackValues } from "./generate_track.js";
import { t, tn } from "../lib/i18n.js";

type MediaKnobs = Schema<"MediaKnobs">;
// A video pipeline's knobs, or a music pipeline's track alone.
export type Knobs = Partial<MediaKnobs> & Pick<MediaKnobs, "track">;
type AspectSize = Extract<NonNullable<MediaKnobs["size"]>, { mode: "aspect" }>;
type Snap = NonNullable<NonNullable<MediaKnobs["duration"]>["snap"]>;
// What the card holds, each as typed.
export type KnobValues = { aspect: string; megapixels: string; duration: string; frames: string; steps: string; track: TrackValues };
export type ClipLength = { frames: number | null; seconds: number | null };

// Sizes shaped for video, for a graph that types its size into its latent node.
export const VIDEO_SIZES = ["832x480", "480x832", "1280x720", "720x1280", "512x512"];

// The pipeline's knobs, or null for a picture pipeline or one whose graph has none. A music
// pipeline's are its track's alone: its steps and cfg stay in the optional parameters.
export function useKnobs(pipeline: string | null | undefined, kind: string | null): Knobs | null {
  const [knobs] = useAnswer<Knobs | null>(() => {
    if (!pipeline) return null;
    if (kind === "video") return api.generate.knobs(pipeline);
    if (kind === "audio") {
      return api.generate.knobs(pipeline)
        .then((answer) => (answer.track && (answer.track.length || answer.track.tiled) ? { track: answer.track } : null));
    }
    return null;
  }, [pipeline, kind], { empty: null });
  return knobs;
}

const aspectOf = (knobs: Knobs | null | undefined): AspectSize | null =>
  (knobs && knobs.size && knobs.size.mode === "aspect" ? knobs.size : null);

// The values the card starts on: what the last render here used (its overrides), else the graph's.
export function initialValues(knobs: Knobs, overrides: Overrides | null | undefined): KnobValues {
  const saved = (knob: { node: string }, widget: string) => (overrides && overrides[knob.node] && overrides[knob.node][widget]);
  const pick = (knob: { node: string }, widget: string, fallback: unknown) => String(saved(knob, widget) ?? fallback);
  const size = aspectOf(knobs);
  return {
    aspect: size ? pick(size, "aspect_ratio", size.aspect.value) : "",
    megapixels: size ? pick(size, "megapixels", size.megapixels.value) : "",
    duration: knobs.duration ? pick(knobs.duration, "value", knobs.duration.value) : "",
    frames: knobs.frames ? pick(knobs.frames, knobs.frames.widget, knobs.frames.value) : "",
    steps: knobs.steps ? pick(knobs.steps, "steps", knobs.steps.value) : "",
    track: knobs.track ? trackValues(knobs.track, overrides) : {},
  };
}

const num = (text: unknown): number | null => (String(text).trim() === "" ? null : Number(text));
const isPositive = (value: number | null): value is number => value !== null && value > 0;

// As the graph's math node works it out (services/media_knobs.frames_for).
export function framesFor(seconds: number, snap: Snap): number {
  const frames = Math.max(snap.min, Math.round(seconds * snap.per_second));
  return snap.step > 1 ? frames + ((((snap.min - frames) % snap.step) + snap.step) % snap.step) : frames;
}

// What one clip will be: its frame count and its length in seconds, as far as the graph says.
export function clipLength(knobs: Knobs | null | undefined, values: Pick<KnobValues, "duration" | "frames">): ClipLength | null {
  if (!knobs) return null;
  const fps = knobs.fps ? Number(knobs.fps.value) : null;
  if (knobs.duration) {
    const seconds = num(values.duration);
    if (!isPositive(seconds)) return null;
    const snap = knobs.duration.snap;
    if (snap) {
      const frames = framesFor(seconds, snap);
      return { frames, seconds: frames / snap.per_second };
    }
    return { frames: fps ? Math.round(seconds * fps) : null, seconds };
  }
  if (knobs.frames) {
    const frames = num(values.frames);
    if (frames === null) return null;
    return { frames, seconds: fps ? frames / fps : null };
  }
  return null;
}

// "W:H" at the start of an aspect ratio's name, and a size near `megapixels` at that ratio.
export function sizeFor(aspect: string, megapixels: string | number, multiple: number | null | undefined): [number, number] | null {
  const match = /^(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)/.exec(aspect || "");
  const mp = Number(megapixels);
  if (!match || !(mp > 0)) return null;
  const ratio = Number(match[1]) / Number(match[2]);
  const step = multiple || 1;
  const round = (n: number) => Math.max(step, Math.round(n / step) * step);
  return [round(Math.sqrt(mp * 1e6 * ratio)), round(Math.sqrt((mp * 1e6) / ratio))];
}

// The knobs as overrides on their nodes: `{node: {widget: value}}`.
export function knobOverrides(knobs: Knobs | null | undefined, values: KnobValues): Overrides {
  const out: Overrides = {};
  const put = (node: string, widget: string, value: unknown) => { (out[node] ||= {})[widget] = value; };
  if (!knobs) return out;
  const size = aspectOf(knobs);
  const [megapixels, duration, frames, steps] = [num(values.megapixels), num(values.duration), num(values.frames), num(values.steps)];
  if (size && values.aspect) put(size.node, "aspect_ratio", values.aspect);
  if (size && isPositive(megapixels)) put(size.node, "megapixels", megapixels);
  if (knobs.duration && isPositive(duration)) put(knobs.duration.node, "value", duration);
  if (knobs.frames && isPositive(frames)) put(knobs.frames.node, knobs.frames.widget, Math.round(frames));
  if (knobs.steps && isPositive(steps)) put(knobs.steps.node, "steps", Math.round(steps));
  for (const [node, widgets] of Object.entries(trackOverrides(knobs.track, values.track || {}))) {
    out[node] = { ...(out[node] || {}), ...widgets };
  }
  return out;
}

const EVERY_KNOB: KnobValues = { aspect: "x", megapixels: "1", duration: "1", frames: "1", steps: "1", track: { length: "1", tiled: true } };

// The `node::widget` keys the card shows, so the optional parameters do not show them twice.
export function knobKeys(knobs: Knobs | null | undefined): Set<string> {
  return new Set(Object.entries(knobOverrides(knobs, EVERY_KNOB))
    .flatMap(([node, widgets]) => Object.keys(widgets).map((widget) => `${node}::${widget}`)));
}

const secs = (seconds: number): string => `${Number(seconds.toFixed(2))} s`;

type KnobsPartProps = { knobs: Knobs; values: KnobValues; disabled?: boolean; set: (key: keyof KnobValues) => InputHandler };

function SizeKnobs({ size, values, disabled, set }: Omit<KnobsPartProps, "knobs"> & { size: AspectSize }): JSX.Element {
  const made = sizeFor(values.aspect, values.megapixels, size.multiple);
  return <>
    <Select label={t("aspect ratio")} value={values.aspect} disabled={disabled}
      options={size.aspect.options.includes(values.aspect) ? size.aspect.options : [values.aspect, ...size.aspect.options]}
      onChange={set("aspect")} />
    <NumberField label={t("megapixels")} min="0.05" max="4" step="0.05" value={values.megapixels} disabled={disabled}
      onInput={set("megapixels")} />
    <div class="knob-readout">
      <b>{made ? `≈ ${made[0]} × ${made[1]}` : "—"}</b>
      <span class="hint">{size.source}{size.multiple ? " · " + t("multiple of {n}", { n: size.multiple }) : ""}</span>
    </div>
  </>;
}

function DurationKnobs({ knobs, values, disabled, set }: KnobsPartProps): JSX.Element | null {
  if (!knobs.duration) return null;
  const length = clipLength(knobs, values);
  const snap = knobs.duration.snap;
  return <>
    <NumberField label={t("duration")} min="0.1" max="60" step="0.5" unit="s" value={values.duration} disabled={disabled}
      onInput={set("duration")} />
    <div class="knob-readout wide">
      <span>{length && length.frames != null
        ? <><b>→ {tn(length.frames, "{n} frame", "{n} frames")} ≈ {secs(length.seconds as number)}</b>{knobs.fps ? <>{" "}<span class="hint">{t("at {n} fps", { n: knobs.fps.value })}</span></> : ""}</>
        : <span class="hint">{t("in seconds")}</span>}</span>
      <span class="hint">{snap
        ? t("rounded to {a}, {b}, {c} … frames ({step} apart)", { a: snap.min, b: snap.min + snap.step, c: snap.min + 2 * snap.step, step: snap.step }) + " · "
        : ""}{knobs.duration.source}</span>
    </div>
  </>;
}

function FramesKnobs({ knobs, values, disabled, set }: KnobsPartProps): JSX.Element | null {
  if (!knobs.frames) return null;
  const length = clipLength(knobs, values);
  return <>
    <NumberField label={t("frames")} min="1" max="2000" value={values.frames} disabled={disabled} onInput={set("frames")} />
    <div class="knob-readout wide">
      <b>{length && length.seconds ? `≈ ${secs(length.seconds)}` : ""}</b>
      <span class="hint">{knobs.frames.source} · {knobs.frames.widget}</span>
    </div>
  </>;
}

// The steps, and the frame rate the workflow saves at, shown but not set; then where both come from.
function StepsAndRate({ knobs, values, disabled, set }: KnobsPartProps): JSX.Element {
  return <>
    {knobs.steps && <NumberField label={t("steps")} min="1" max="200" value={values.steps} disabled={disabled}
      onInput={set("steps")} />}
    {knobs.fps && <div class="knob">
      <span class="knob-label">{t("frame rate")}</span>
      <span class="knob-fixed" title={t("the frame rate the workflow saves at; set it in ComfyUI")}>{t("{n} fps · fixed", { n: knobs.fps.value })}</span>
    </div>}
    {(knobs.steps || knobs.fps) && <div class="knob-readout">
      <span class="hint">{[knobs.steps && t("steps on {node}", { node: knobs.steps.source }), knobs.fps && t("fps from {node}", { node: knobs.fps.source })].filter(Boolean).join(" · ")}</span>
    </div>}
  </>;
}

type ClipKnobsProps = { knobs: Knobs; values: KnobValues; onChange: (values: KnobValues) => void; disabled?: boolean };

export function ClipKnobs({ knobs, values, onChange, disabled }: ClipKnobsProps): JSX.Element {
  const size = aspectOf(knobs);
  const set = (key: keyof KnobValues): InputHandler => (event) => onChange({ ...values, [key]: event.currentTarget.value });
  const part = { knobs, values, disabled, set };
  return <div class="clip-knobs" role="group" aria-label={t("the clip")}>
    {size && <SizeKnobs size={size} values={values} disabled={disabled} set={set} />}
    <DurationKnobs {...part} />
    <FramesKnobs {...part} />
    <StepsAndRate {...part} />
  </div>;
}
