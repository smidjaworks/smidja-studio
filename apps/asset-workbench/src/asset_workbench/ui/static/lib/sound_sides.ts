// The two sides of the sound place (one sound place canvas 2026-12-28): the *voices*, what somebody
// says, and the *effects*, what is only heard. Each is an entry tagged with its feature (lib/flags.ts),
// so with the sound effects off there is one side and nothing to choose between; which side an address
// names, and the address of a side, are said here for whoever leads there.

import { enabledOnly } from "./flags.js";
import { w } from "./i18n.js";
import { isPlace, placeHref, type PlaceParams } from "./route.js";

export type SideId = "voices" | "effects";
type Side = { id: SideId; name: string; feature: string };

const SIDES: ReadonlyArray<Side> = [
  { id: "voices", name: w("voices"), feature: "voices" },
  { id: "effects", name: w("effects"), feature: "sound-effects" },
];

// The sides there are now, in their order.
export const soundSides = (): Side[] => (isPlace("sound") ? enabledOnly(SIDES) : []);
export const hasSide = (id: SideId): boolean => soundSides().some((side) => side.id === id);

// The place's address on a side, opened on what `params` ask.
export const soundHref = (side: SideId, params: PlaceParams = {}): string => placeHref("sound", { side, ...params });

// What a character does, as an address names it (`?sound=`): by the animation, or by the name the game
// calls the sound by.
export const actionKey = (characterId: string, animTypeId: string | null | undefined, name: string): string => `${characterId}:${animTypeId ?? "~" + name}`;

type Asked = { side: string | null; line: string | null; voice: string | null; who: string | null };

// The side an address opens: the one it names while there is one; with a line, a voice or somebody
// named, the voices, as the addresses from before there were sides have it; else the one shown last.
export function sideOf({ side, line, voice, who }: Asked, last: string): SideId {
  const wanted = side ?? (line || voice || who ? "voices" : last);
  return soundSides().find(({ id }) => id === wanted)?.id ?? "voices";
}
