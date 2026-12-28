// settings › playback's own rows (TODO canvas 2026-12-19, t12c), drawn by id from controls.tsx: the
// volume every player shares, and the two switches. Kept the moment they change, as global prefs
// (lib/sound.ts), so a player open under the settings follows at once.

import type { JSX } from "preact";
import { Switch } from "../../ui/toggles.js";
import { VolumeControl } from "../../ui/volume.js";
import { setSound, useSound } from "../../lib/sound.js";
import type { Sound } from "../../lib/sound.js";
import { t } from "../../lib/i18n.js";

export const SOUND_ROWS = ["sound_volume", "clip_opens_muted", "hover_sound"];

// Each switch's row id and the sound setting it changes.
const SWITCHES: Record<string, "clipOpensMuted" | "hoverSound"> = { clip_opens_muted: "clipOpensMuted", hover_sound: "hoverSound" };

export function SoundControl({ id }: { id: string }): JSX.Element | null {
  const shared: Sound = useSound();
  if (id === "sound_volume") {
    return <VolumeControl size="wide" volume={shared.volume} muted={shared.muted}
      onVolume={(volume) => setSound({ volume })} onMuted={(muted) => setSound({ muted })} />;
  }
  const key = SWITCHES[id];
  if (!key) return null;
  const label = key === "clipOpensMuted" ? t("a clip opens muted") : t("hover previews play sound");
  return <Switch ariaLabel={label} checked={shared[key]} onChange={() => setSound({ [key]: !shared[key] })} />;
}
