// The controls every media player shares (the clip's, clip_controls.tsx, and the track's,
// track_player.tsx): the round play / pause, the seek slider and the speed. The bar each draws
// inside the slider is its own (the clip's line with its range, the track's waveform); what the
// slider is, its keys and its name are one.
//
//   <PlayButton isPlaying={playing} onToggle={toggle} />                 the big round one
//   <PlayButton small name="rain" isPlaying={playing} onToggle={toggle} />  a tile's pill
//   <SeekSlider label=… valueText=… min max now onKey={(key) => fraction} onGoFraction …>…</SeekSlider>
//   <SpeedChoice value={speed} onChange={setSpeed} />

import type { ComponentChildren, JSX, TargetedPointerEvent } from "preact";
import { IconButton } from "../ui/icon_button.js";
import { IconPause, IconPlay } from "../ui/icons.js";
import { Segmented } from "../ui/toggles.js";
import { clamp } from "../lib/format.js";
import { t } from "../lib/i18n.js";

// The speeds a clip or a track plays at; an animation offers all but the first (anim_clock.ts).
export const PLAY_SPEEDS: [number, string][] = [[0.25, "¼×"], [0.5, "½×"], [1, "1×"], [2, "2×"]];
export const isPlaySpeed = (value: unknown): boolean => PLAY_SPEEDS.some(([speed]) => speed === value);

type PlayButtonProps = { isPlaying: boolean; onToggle: () => void; small?: boolean; name?: string; title?: string };

// Play or pause, an IconButton drawn round (`.track-btn`): big under a player, `small` in a tile's pill. `name` is
// said with it ("play rain") where several sit on one page; `title` a tooltip of its own.
export function PlayButton({ isPlaying, onToggle, small = false, name, title }: PlayButtonProps): JSX.Element {
  const label = name
    ? (isPlaying ? t("pause {name}", { name }) : t("play {name}", { name }))
    : (isPlaying ? t("pause") : t("play"));
  return <IconButton icon={isPlaying ? IconPause : IconPlay} size={small ? "xs" : "lg"} look={"track-btn " + (small ? "small" : "big")}
    label={label} hint={title} onClick={(event) => { event.stopPropagation(); onToggle(); }}
    onDblClick={(event) => event.stopPropagation()} />;
}

// Where a key moves a seek slider: Home and End its ends, the arrows `by` back or on (a frame, a
// few seconds), as a fraction of `length`; null for any other key.
export function seekKey(key: string, at: number, length: number, by: number): number | null {
  if (key === "Home") return 0;
  if (key === "End") return 1;
  const way = key === "ArrowLeft" ? -1 : key === "ArrowRight" ? 1 : 0;
  if (!way || !(length > 0)) return null;
  return clamp((at + way * by) / length, 0, 1);
}

type PointerHandler = (event: TargetedPointerEvent<HTMLDivElement>) => void;

type SeekSliderProps = {
  className: string;
  label: string;
  valueText: string;
  min: number;
  max: number;
  now: number;
  onKey: (key: string) => number | null;
  onGoFraction: (fraction: number) => void;
  onPointerDown?: PointerHandler;
  onPointerMove?: PointerHandler;
  onPointerUp?: PointerHandler;
  onPointerLeave?: PointerHandler;
  children?: ComponentChildren;
};

// The seek bar: a slider with its name, value and keys (the viewer's own arrows step the item, so
// the bar keeps the keys it takes); the pointer handlers and what is drawn inside are the caller's.
export function SeekSlider({ className, label, valueText, min, max, now, onKey, onGoFraction, children, ...pointer }: SeekSliderProps): JSX.Element {
  const handleKey = (event: KeyboardEvent) => {
    const fraction = onKey(event.key);
    if (fraction == null) return;
    event.preventDefault();
    event.stopPropagation();
    onGoFraction(fraction);
  };
  return <div class={className} role="slider" tabindex={0} aria-label={label} aria-valuemin={min} aria-valuemax={max}
    aria-valuenow={now} aria-valuetext={valueText} onKeyDown={handleKey} {...pointer}>{children}</div>;
}

type SpeedChoiceProps<V extends string | number> = { value: V; onChange: (speed: V) => void; speeds?: [V, string][] };

// The speed: one segmented row, named "speed", whatever the player.
export function SpeedChoice<V extends string | number>({ value, onChange, speeds }: SpeedChoiceProps<V>): JSX.Element {
  const options = speeds ?? (PLAY_SPEEDS as unknown as [V, string][]);
  return <Segmented label={t("speed")} value={value} onChange={onChange} options={options} />;
}
