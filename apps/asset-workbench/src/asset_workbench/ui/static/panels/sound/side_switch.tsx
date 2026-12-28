// *voices 11 | effects 13*, first in the sound place's head (one sound place canvas 2026-12-28): which
// side of it is shown, each with how much it has. Not there while there is one side.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { t, tw } from "../../lib/i18n.js";
import { setHashParams } from "../../lib/route.js";
import { soundSides } from "../../lib/sound_sides.js";
import type { SideId } from "../../lib/sound_sides.js";
import { Segmented, counted } from "../../ui/toggles.js";

const COUNTS: Record<SideId, () => Promise<number>> = {
  voices: async () => (await api.voices.place()).lines.length,
  effects: async () => { const { sounds, actions } = await api.soundEffects.list(); return sounds.length + actions.length; },
};
const otherOf = (side: SideId): SideId => (side === "voices" ? "effects" : "voices");

// What an address may name on a side goes with the change to the other.
export const showSide = (side: SideId): void => setHashParams({ side, line: null, voice: null, who: null, sound: null, back: null });

type SideSwitchProps = { side: SideId; count: number | null };

function Sides({ side, count }: SideSwitchProps): JSX.Element {
  const [others] = useAnswer(() => COUNTS[otherOf(side)](), [side]);
  const countOf = (id: SideId): number | null => (id === side ? count : others);
  const wordsOf = (id: SideId, name: string): Children => { const has = countOf(id); return has === null ? tw(name) : counted(tw(name), has); };
  return <Segmented<SideId> label={t("voices or effects")} value={side} onChange={showSide} options={soundSides().map(({ id, name }) => [id, wordsOf(id, name)])} />;
}

export const SideSwitch = (props: SideSwitchProps): JSX.Element | null => (soundSides().length > 1 ? <Sides {...props} /> : null);
