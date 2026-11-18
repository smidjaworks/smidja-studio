// "If the name is taken" (dialog consistency canvas 2026-11-18, 3A): one ChipGroup, *add to it ·
// replace it · new name*, in the same place wherever a set is made (build sprites, import frames,
// a mirrored copy, frame edit's results), so it is found before the yes is pressed. Replacing a set
// takes what the build steps made of its old frames with it: its versions, its cutouts and the hand
// work edit keeps beside them (the server drops them, Studio._reset_set). The chips say so under
// them once *replace it* is chosen on a taken name, with the counts from the footprint route; the
// choice is the answer, nothing is asked a second time.

import type { JSX } from "preact";
import { ChipGroup } from "../ui/chip.js";
import { Captioned } from "../ui/fields.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { t, tn, tw, w } from "../lib/i18n.js";

export type SetMode = "new" | "add" | "replace";
type Footprint = Answer<"frameSetFootprint">;

const MODES: [SetMode, string][] = [["add", w("add to it")], ["replace", w("replace it")], ["new", w("new name")]];

// What replacing `found` takes with it, in words; "" when nothing was made of its frames.
function goesLine(found: Footprint): string {
  const parts = [
    found.versions > 0 && tn(found.versions, "{n} version", "{n} versions"),
    found.cutouts > 0 && tn(found.cutouts, "{n} cutout", "{n} cutouts"),
    found.hand_work > 0 && tn(found.hand_work, "hand work on {n} frame", "hand work on {n} frames"),
  ].filter(Boolean);
  return parts.length ? t("Replacing {name} drops what was made of its frames: {what}.", { name: found.name, what: parts.join(", ") }) : "";
}

type IfTakenProps = { name: string; isTaken: boolean; mode: SetMode; onMode: (mode: SetMode) => void };

// The chips, and under them what a replace drops (read for a taken name once replace is chosen).
export function IfTaken({ name, isTaken, mode, onMode }: IfTakenProps): JSX.Element {
  const isReplacing = isTaken && mode === "replace";
  const [found] = useAnswer(() => (isReplacing ? api.build.footprint(name) : null), [isReplacing, name], { empty: null });
  const goes = isReplacing && found ? goesLine(found) : "";
  return (
    <Captioned label={t("if the name is taken")}>
      <ChipGroup className="handoff-choices" label={t("if the name is taken")} value={mode} onChange={onMode}
        options={MODES.map(([id, label]) => [id, tw(label)])} />
      {goes && <span class="hint warn if-taken-goes">{goes}</span>}
    </Captioned>
  );
}

// The mode a make sends: the one chosen while the name is taken, else a new set.
export const modeFor = (isTaken: boolean, mode: SetMode): SetMode => (isTaken ? mode : "new");
