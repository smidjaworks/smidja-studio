// The track's own knobs in generate's how card, for a music pipeline (MiniMax Music 3): how
// long a song may run, and whether its audio is decoded in tiles. Both come from where the
// graph holds them (GET /generate/knobs, under `track`) and go back as overrides on those nodes.
//
// The length is a cap: the model's encoder decides each song's own length from its lyrics and
// may end it sooner, so "fit the lyrics" is the cap at its highest, and a chip a shorter one.

import type { JSX } from "preact";
import { Segmented, Switch, checkedOf } from "../ui/toggles.js";
import { Knob, NumberField } from "../ui/fields.js";
import { t } from "../lib/i18n.js";

export type Track = Schema<"TrackKnobs">;
type LengthKnob = NonNullable<Track["length"]>;
// What the card holds: the cap as typed, and whether the decode is tiled.
export type TrackValues = { length?: string; tiled?: boolean };
export type Overrides = Record<string, Record<string, unknown>>;

// The chips besides "fit the lyrics", in seconds.
const LENGTHS = [30, 60, 120];
const FIT = "fit";

// A number as typed, null for an emptied field.
export const num = (text: unknown): number | null => (String(text).trim() === "" ? null : Number(text));
export const isPositive = (value: number | null): value is number => value !== null && value > 0;

// What the card starts on: what the last render here used (its overrides), else the graph's.
export function trackValues(track: Track, overrides: Overrides | null | undefined): TrackValues {
  const saved = (knob: { node: string } | null, widget: string) =>
    (knob && overrides && overrides[knob.node] && overrides[knob.node][widget]);
  const values: TrackValues = {};
  if (track.length) values.length = String(saved(track.length, track.length.widget) ?? track.length.value);
  if (track.tiled) {
    const was = saved(track.tiled, track.tiled.widget);
    values.tiled = was == null ? track.tiled.value : was === track.tiled.on;
  }
  return values;
}

// The knobs as overrides on their nodes: `{node: {widget: value}}`.
export function trackOverrides(track: Track | null | undefined, values: TrackValues): Overrides {
  const out: Overrides = {};
  const put = (node: string, widget: string, value: unknown) => { (out[node] ||= {})[widget] = value; };
  if (!track) return out;
  const seconds = num(values.length);
  if (track.length && isPositive(seconds)) put(track.length.node, track.length.widget, Math.min(seconds, track.length.max));
  if (track.tiled && typeof values.tiled === "boolean") {
    put(track.tiled.node, track.tiled.widget, values.tiled ? track.tiled.on : !track.tiled.on);
  }
  return out;
}

// What the render bar says one track will be.
export function trackEach(track: Track | null | undefined, values: TrackValues): string {
  const seconds = track && track.length ? num(values.length) : null;
  if (!track || !track.length || !isPositive(seconds)) return "";
  if (track.length.exact) return t("{n} s each", { n: seconds });
  return seconds >= track.length.max ? t("as long as each song's lyrics") : t("≤ {n} s each", { n: seconds });
}

const minutes = (seconds: number): string => (seconds % 60 === 0 && seconds >= 60 ? `${seconds / 60} min` : `${seconds} s`);

type LengthKnobsProps = { length: LengthKnob; value: string | undefined; disabled?: boolean; onLength: (text: string) => void };

// What a length means: the song's own, or a cap it may end before.
function lengthWords(length: LengthKnob, isFit: boolean): string {
  if (length.exact) return t("the song is exactly this long; longer takes more time and memory");
  return isFit ? t("each song ends when its lyrics run out; an instrumental one may run to the cap")
    : t("the song ends at the cap, or sooner when its lyrics run out; longer takes more time and memory");
}

// The length as chips (fit the lyrics, only of a cap; 30 s, 1 min, 2 min) and as a number.
function LengthKnobs({ length, value, disabled, onLength }: LengthKnobsProps): JSX.Element {
  const seconds = num(value);
  const chosen = !length.exact && seconds !== null && seconds >= length.max ? FIT : seconds !== null && LENGTHS.includes(seconds) ? seconds : null;
  return <>
    <Knob label={t("length")} className="wide">
      <Segmented label={t("length")} value={chosen} disabled={disabled}
        options={[...(length.exact ? [] : [[FIT, t("fit the lyrics")] as Segment]), ...LENGTHS.map((s): Segment => [s, minutes(s)])]}
        onChange={(picked) => onLength(String(picked === FIT ? length.max : picked))} />
    </Knob>
    <NumberField label={length.exact ? t("seconds") : t("cap")} min="1" max={length.max} step="1" unit="s" value={value} disabled={disabled}
      onInput={(event) => onLength(event.currentTarget.value)} />
    <div class="knob-readout wide">
      <span class="hint">{lengthWords(length, chosen === FIT)} · {length.source}</span>
    </div>
  </>;
}

type TrackKnobsProps = { track: Track; values: TrackValues; onChange: (values: TrackValues) => void; disabled?: boolean };

export function TrackKnobs({ track, values, onChange, disabled }: TrackKnobsProps): JSX.Element {
  const set = (change: TrackValues) => onChange({ ...values, ...change });
  return <div class="clip-knobs track-knobs" role="group" aria-label={t("the track")}>
    {track.length && <LengthKnobs length={track.length} value={values.length} disabled={disabled}
      onLength={(length) => set({ length })} />}
    {track.tiled && <div class="knob-readout wide">
      <Switch label={t("tiled decode")} checked={!!values.tiled} ariaLabel={t("tiled decode")}
        title={t("decode the audio in overlapping tiles: much less memory for a long song, a small risk of seams")}
        onChange={(event) => set({ tiled: checkedOf(event) })} />
      <span class="hint">{t("less memory for long songs")} · {track.tiled.source}</span>
    </div>}
  </div>;
}
