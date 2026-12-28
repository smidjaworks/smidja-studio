// The sound place (one sound place canvas 2026-12-28): everything heard in the open game. Its voices
// side is who speaks and every line they say, its effects side what nobody says; the address names the
// side, and one that names none opens the side shown last.

import type { JSX } from "preact";
import { useEffect } from "../../vendor/hooks.module.js";
import { w } from "../../lib/i18n.js";
import { defineKeys } from "../../lib/keymap.js";
import { usePref } from "../../lib/prefs.js";
import { useHashParam } from "../../lib/route.js";
import { sideOf } from "../../lib/sound_sides.js";
import type { SideId } from "../../lib/sound_sides.js";
import { EffectsSide } from "./effects/page.js";
import { VoicesSide } from "./voices/page.js";

defineKeys("sound", { clear: { keys: ["escape"], label: w("deselect"), fixed: true } });

// `version` changes when something else of the game did, and `onChanged` says this did.
export type SideProps = { version: number; onChanged: () => void; onOpenCharacter: ((characterId: string) => void) | null };
type SoundPlaceProps = SideProps & { onOpenSounds: ((characterId: string) => void) | null };

export function SoundPlace({ onOpenSounds, ...props }: SoundPlaceProps): JSX.Element {
  const asked = { side: useHashParam("side"), line: useHashParam("line"), voice: useHashParam("voice"), who: useHashParam("who") };
  const [last, setLast] = usePref<SideId>("sound.side", "voices", { valid: (value) => value === "voices" || value === "effects" });
  const side = sideOf(asked, last);
  useEffect(() => { if (side !== last) setLast(side); }, [side]);
  return side === "effects" ? <EffectsSide {...props} onOpenSounds={onOpenSounds} /> : <VoicesSide {...props} />;
}
