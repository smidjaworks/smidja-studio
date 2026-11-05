// The rows animate's editor is drawn from, top to bottom: the head (name, what plays, save), the
// timing knobs, the player with its Transport, the switch of what a click on the strip does, and
// the line that spells the order dragged. Each takes values and callbacks; the editor
// (animate_editor.tsx) holds the state.

import type { JSX } from "preact";
import { IconFilm } from "../../../ui/icons.js";
import { EmptySlot } from "../../../ui/empty.js";
import { NumberField, TextField } from "../../../ui/fields.js";
import { Segmented, Switch } from "../../../ui/toggles.js";
import { Transport } from "../../../shared/anim_play.js";
import { moved } from "../../../lib/collections.js";
import * as api from "../api.js";
import { playerStyle } from "./animate_model.js";
import type { AnimKnobs, Picking, Plan } from "./animate_model.js";
import type { StripReorder } from "./animate_strip.js";
import { t, tx } from "../../../lib/i18n.js";

type Value = { currentTarget: { value: string } };

type AnimHeadProps = {
  name: string;
  onName: (name: string) => void;
  summary: string;
  dirty: boolean;
  // Another animation on the sheet has the name.
  taken: boolean;
  canSave: boolean;
  onSave: () => void;
};

export function AnimHead({ name, onName, summary, dirty, taken, canSave, onSave }: AnimHeadProps): JSX.Element {
  return (
    <div class="anim-head">
      <TextField label={t("name")} title={t("the animation's name, as the game will call it (idle, run, attack)")}
        value={name} placeholder={t("idle")}
        onInput={(e: Value) => onName(e.currentTarget.value)} />
      <span class="anim-sum">{summary}
        {dirty ? <span class="unsaved"> {t("· not saved")}</span> : null}</span>
      <span class="anim-acts">
        <button class="btn filled" disabled={!canSave} onClick={onSave}
          title={taken ? t("another animation on this sheet has that name") : t("keep it in the sheet's atlas, where the engine exports read it")}>
          {t("save to sheet")}</button>
      </span>
    </div>
  );
}

type TimingKnobsProps = {
  knobs: AnimKnobs;
  set: <N extends keyof AnimKnobs>(name: N, value: AnimKnobs[N]) => void;
  runs: string;
  onRuns: (text: string) => void;
  onRunsBlur: () => void;
  // A run loops until the game says: the loop count is the loop part's, so it is off.
  looping: boolean;
};

export function TimingKnobs({ knobs, set, runs, onRuns, onRunsBlur, looping }: TimingKnobsProps): JSX.Element {
  return (
    <div class="knobs">
      <NumberField label={t("fps")} title={t("frames per second; clear this to set a duration instead")}
        min="0.1" step="0.5" value={knobs.fps}
        onInput={(e) => set("fps", e.currentTarget.value)} />
      <NumberField label={t("duration")} title={t("milliseconds per frame, every frame")}
        min="1" value={knobs.duration} placeholder={t("ms")}
        onInput={(e) => set("duration", e.currentTarget.value)} />
      <TextField label={t("durations")} title={t("milliseconds per frame, spelled out: 100x3,500,100x2")}
        value={knobs.durations} placeholder="100x3,500"
        onInput={(e: Value) => set("durations", e.currentTarget.value)} />
      <TextField label={t("holds")} title={t("hold some frames longer: last=400, 5-8=200 (positions in the animation, from 1)")}
        value={knobs.holds} placeholder={t("last=400")}
        onInput={(e: Value) => set("holds", e.currentTarget.value)} />
      <TextField label={t("runs")} title={t("frames played more than once, one pass after another, numbered as on the strip: 3-6x3; x0 loops until the game says")}
        value={runs} placeholder="3-6x3"
        onInput={(e: Value) => onRuns(e.currentTarget.value)}
        onBlur={onRunsBlur} />
      <NumberField label={t("loop")} title={looping ? t("the loop part loops until the game says; the start and the end play once") : t("times it plays, 0 for forever")}
        min="0" value={knobs.loop} disabled={looping}
        onInput={(e) => set("loop", e.currentTarget.value)} />
      <Switch label={t("reverse")} title={t("play the frames backwards")}
        checked={knobs.reverse}
        onChange={(e) => set("reverse", (e.currentTarget as HTMLInputElement).checked)} />
      <Switch label={t("boomerang")} title={t("append the return leg for a ping-pong loop")}
        checked={knobs.boomerang}
        onChange={(e) => set("boomerang", (e.currentTarget as HTMLInputElement).checked)} />
    </div>
  );
}

type AnimPlayerProps = {
  plan: Plan | null;
  count: number;
  position: number;
  // The sheet frame showing now.
  now: number;
  resample: string;
  playing: boolean;
  onToggle: () => void;
  onStep: (by: number) => void;
  hint: string;
  v: string;
};

// The frame playing now, at the plan's size, and its Transport; an empty slot until there is a plan.
export function AnimPlayer({ plan, count, position, now, resample, playing, onToggle, onStep, hint, v }: AnimPlayerProps): JSX.Element {
  if (!plan) return <EmptySlot className="stage-slot" icon={IconFilm}>{t("set the knobs to see the animation")}</EmptySlot>;
  return (
    <div class="player">
      <div class="checker frame">
        {count
          ? <img src={api.animate.frameUrl(now, v)} style={playerStyle(plan, resample)} alt={t("frame")} />
          : null}
      </div>
      <div class="controls">
        <Transport playing={playing} onToggle={onToggle} onStep={onStep} disabled={count < 2} keys="space">
          {count ? position + 1 : 0} / {count}</Transport>
        {hint && <span class="hint mono">{hint}</span>}
      </div>
    </div>
  );
}

type StripModeProps = { mode: string; onMode: (mode: string) => void; picking: Picking | null };

// What a click on the strip does (sheet canvas, R2), and what it means now.
export function StripMode({ mode, onMode, picking }: StripModeProps): JSX.Element {
  return (
    <div class="strip-mode">
      <Segmented label={t("what a click on the strip does")} value={mode} onChange={onMode}
        options={[["frames", t("frames")], ["runs", t("runs")]]} />
      <span class="hint">{mode === "frames"
        ? t("click a frame to put it in or take it out · − / + plays it less or more often · drag one to play it elsewhere")
        : picking
        ? t("frame {n} starts the run: click where it ends · click it again or press esc to let go", { n: picking.anchor + 1 })
        : t("click a frame, then another: the run between · click a run to set it")}</span>
    </div>
  );
}

// The order the frames play in, spelled out while one is dragged or once it is not the sheet's.
export function StripOrderHint({ base, reorder }: { base: number[]; reorder: StripReorder }): JSX.Element | null {
  const held = reorder.held;
  if (held === null && !base.some((f, i) => i > 0 && f < base[i - 1])) return null;
  const shown = held !== null && reorder.over !== null ? moved(base, held, reorder.over) : base;
  return (
    <p class="hint strip-order">
      {tx("drag a frame to play it elsewhere: {order} · the sheet does not change", { order: <>{shown.map((f, i) => <>{i ? " " : ""}{
        held !== null && f === base[held] ? <b>{f + 1}</b> : f + 1}</>)}</> })}</p>
  );
}
