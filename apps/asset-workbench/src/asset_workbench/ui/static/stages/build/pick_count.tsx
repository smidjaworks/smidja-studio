// Picking a set number of frames (canvas 2026-12-22, C): the movement and how many frames it
// gets, the clip as a film band with the stretch the frames come from, and what is said when that
// stretch cannot give what was asked. The knobs are pick_knobs.ts's; the choosing is frame-picker's.

import type { JSX } from "preact";
import * as api from "./api.js";
import { FilmBand } from "./film_band.js";
import { MOST_PICKS, MOVEMENTS } from "./pick_model.js";
import type { MovementId, Stretch } from "./pick_model.js";
import type { PickPage } from "./pick.js";
import { IconWarn } from "../../ui/icons.js";
import { NumberField } from "../../ui/fields.js";
import { Select } from "../../ui/select.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { HelpTip } from "../../ui/help_tip.js";
import { t, tn, tw } from "../../lib/i18n.js";

// How the suggestions are made: a set number of frames, or every frame that differs.
export function PickBy({ pick }: { pick: PickPage }): JSX.Element {
  const { knobs, counting } = pick;
  const isCount = knobs.knobs.by === "count";
  return (
    <>
      <Segmented label={t("pick by")} value={knobs.knobs.by} onChange={(by: "count" | "difference") => counting.turn({ by })}
        options={[["count", t("a number")], ["difference", t("what differs")]]} />
      {isCount && <HelpTip title={t("a number of frames")} guide={{ page: "app-pick", anchor: "picking-a-set-number" }} />}
    </>
  );
}

// The movement, which brings its usual number of frames, the number, and whether it repeats.
export function CountKnobs({ pick }: { pick: PickPage }): JSX.Element {
  const { knobs: { knobs }, counting } = pick;
  return (
    <>
      <Select label={t("movement")} title={t("what the clip shows; each starts on its usual number of frames")} value={counting.movement}
        options={MOVEMENTS.map(({ id, name }) => [id, tw(name)])}
        onChange={(e) => counting.setMovement(e.currentTarget.value as MovementId)} /* the options are the movements */ />
      <NumberField label={t("frames")} title={t("how many frames to pick")} min={1} max={MOST_PICKS} value={knobs.count}
        onInput={(e) => counting.turn({ count: Number(e.currentTarget.value) })} />
      <Switch label={t("loops")} title={t("the movement repeats: pick from one round of it")} checked={knobs.loop}
        // the Switch's change comes from its checkbox
        onChange={(e) => counting.turn({ loop: (e.currentTarget as HTMLInputElement).checked })} />
    </>
  );
}

function stretchLine({ first, last, source }: Stretch, count: number): string {
  const params = { from: first + 1, to: last + 1, n: last - first + 1, count };
  if (source === "cycle") return t("one round {from} – {to} · {n} of {count} frames", params);
  if (source === "given") return t("range {from} – {to} · {n} of {count} frames", params);
  return tn(count, "whole clip · {n} frame", "whole clip · {n} frames");
}

// The clip along the knobs' foot, and which of its frames are picked from.
export function StretchBand({ pick, revision }: { pick: PickPage; revision: string }): JSX.Element | null {
  const { frames, selected, stretch, knobs: { knobs }, counting } = pick;
  if (!stretch) return null;
  const isWhole = stretch.first === 0 && stretch.last === frames.length - 1;
  return (
    <div class="pick-stretch">
      <FilmBand label={t("the frames picked from")} count={frames.length} first={stretch.first} last={stretch.last}
        marks={[...selected].sort((a, b) => a - b)} srcOf={(i) => api.pick.thumbUrl(i, 96, revision)}
        onRange={(first, last) => counting.setWithin([first, last])} />
      <div class="row gap-8">
        <span class="hint">{stretchLine(stretch, frames.length)}</span>
        {knobs.loop && stretch.source === "given" && <button type="button" class="btn text small"
          onClick={() => counting.setWithin(null)}>{t("find one round")}</button>}
        {!isWhole && <button type="button" class="btn text small"
          onClick={() => counting.setWithin([0, frames.length - 1])}>{t("whole clip")}</button>}
      </div>
    </div>
  );
}

// Why there are fewer frames than asked for.
function FewerNote({ found, asked, stretch }: { found: number; asked: number; stretch: Stretch }): JSX.Element {
  if (stretch.last - stretch.first + 1 <= found) {
    return <><b>{tn(found, "There is only {n} frame here.", "There are only {n} frames here.")}</b>{" "}
      {tn(asked, "You asked for {n} frame.", "You asked for {n} frames.")}</>;
  }
  return <><b>{tn(found, "Only {n} different pose here.", "Only {n} different poses here.")}</b>{" "}
    {tn(asked, "You asked for {n} frame, and the others look the same as these.", "You asked for {n} frames, and the others look the same as these.")}
    {stretch.source !== "whole" && " " + t("Widen the range for more.")}</>;
}

// What the stretch could not give: as many poses as asked for, or a round that repeats.
export function CountNote({ pick }: { pick: PickPage }): JSX.Element | null {
  const { frames, answered, knobs: { knobs } } = pick;
  const found = frames.filter((frame) => frame.suggested).length;
  // A set smaller than the number, every frame of it suggested: there is nothing to do about it.
  if (!answered || found === frames.length) return null;
  const isFewer = found < answered.asked;
  const isRoundless = knobs.loop && answered.stretch.source === "whole";
  if (!isFewer && !isRoundless) return null;
  return (
    <div class="size-note" role="note">
      <IconWarn size="xl" />
      <div class="grow">{isFewer
        ? <FewerNote found={found} asked={answered.asked} stretch={answered.stretch} />
        : <><b>{t("No round that repeats was found.")}</b>{" "}
          {t("The picks come from the whole clip, so the last frame may not lead into the first. Drag the band's ends around one round.")}</>}
      </div>
    </div>
  );
}
