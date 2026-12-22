// The knobs a step runs with when a host runs the steps for the person (the clip lane, canvas
// C7, and make moves' sheet): what each step's page last remembered, as its routes take them.
// Picking takes what the pick page would open the set on (pick_knobs.ts), removing the background the key's, packing the sheet's.
// The steps both hosts run are here too, through the build stage's client (api.ts), so a save
// carries the host's headers and its "replace?" question.

import { remembered } from "./stage_hooks.js";
import { EMPTY_KNOBS } from "./pick_model.js";
import { openingKnobs } from "./pick_knobs.js";
import { DEFAULTS as PACK_DEFAULTS, payload } from "./pack/pack.js";
import { bgKnobs, recallSettings } from "./edit/store.js";
import { DEFAULT_FLAG } from "./sizes.js";
import * as buildApi from "./api.js";
import * as api from "../../lib/api.js";
import { tn } from "../../lib/i18n.js";

export function laneKnobs() {
  return {
    pick: (setName: string) => openingKnobs(EMPTY_KNOBS, setName).knobs,
    background: bgKnobs(recallSettings().bg),
    pack: payload(remembered("pack.knobs", PACK_DEFAULTS)),
  };
}

export type LaneKnobs = ReturnType<typeof laneKnobs>;

// The frames the pick page would suggest for the set, `setName`: `picks` saved as the pick when at least two
// do, left unsaved otherwise (`tooFew` then says so); `count` is how many frames there were.
export async function pickSuggested(knobs: LaneKnobs, setName: string): Promise<{ picks: number[]; count: number; tooFew: string | null }> {
  const grouped = await buildApi.pick.group(knobs.pick(setName));
  const picks = grouped.frames.filter((frame) => frame.suggested).map((frame) => frame.index);
  if (picks.length < 2) {
    return { picks, count: grouped.count, tooFew: tn(picks.length, "only {n} frame stands out: pick them by hand", "only {n} frames stand out: pick them by hand") };
  }
  await buildApi.pick.save(picks);
  return { picks, count: grouped.count, tooFew: null };
}

// The background removed with the remembered key knobs, as the derive route takes them: the new set.
export function removeBackground(knobs: LaneKnobs) {
  return api.build.derive({ op: "remove-background", knobs: knobs.background as BodyOf<"deriveFrameSet">["knobs"] });
}

// How far the heights of a set's frames stray from their median, in percent.
export function heightSpread(frames: { height: number }[]): number {
  const heights = frames.map((frame) => frame.height).filter((height) => height > 0).sort((a, b) => a - b);
  if (heights.length < 2) return 0;
  const median = heights[Math.floor(heights.length / 2)];
  return Math.round((Math.max(...heights.map((height) => Math.abs(height - median))) / median) * 100);
}

// How far the open set's heights stray, in percent, when past the flag (look before packing);
// 0 when they are close enough to pack without a look.
export async function heightsOff(): Promise<number> {
  const sizes = await buildApi.pick.sizes(DEFAULT_FLAG);
  const spread = heightSpread(sizes.frames);
  return spread > sizes.flag ? spread : 0;
}
