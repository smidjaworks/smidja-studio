// One volume control for every player (TODO canvas 2026-12-19, t12a-t12c): mute, the volume as a
// range, and its value read back. The clip player, the track player and settings › playback draw it;
// it holds nothing itself, the owner keeps the volume and the mute (lib/sound.ts).

import type { JSX } from "preact";
import { IconButton } from "./icon_button.js";
import { IconMute, IconVolume } from "./icons.js";
import { Slider } from "./slider.js";
import { t } from "../lib/i18n.js";

type VolumeControlProps = {
  // 0 to 100.
  volume: number;
  muted: boolean;
  onVolume: (volume: number) => void;
  onMuted: (muted: boolean) => void;
  // `player` under a clip or a track, `wide` in a settings row.
  size?: "player" | "wide";
};

// Moving the range while muted turns the sound back on: what is set is what is heard.
export function VolumeControl({ volume, muted, onVolume, onMuted, size = "player" }: VolumeControlProps): JSX.Element {
  const isSilent = muted || volume === 0;
  const handleInput = (event: Event): void => {
    onVolume(Number((event.currentTarget as HTMLInputElement).value));
    if (muted) onMuted(false);
  };
  return (
    <span class={"volume-ctl" + (size === "wide" ? " wide" : "")}>
      <IconButton icon={isSilent ? IconMute : IconVolume} pressed={muted} label={t("mute")}
        hint={muted ? t("unmute") : t("mute")} onClick={() => onMuted(!muted)} />
      <Slider layout="track" min={0} max={100} step={1} value={muted ? 0 : volume} label={t("volume")} onInput={handleInput} />
      <span class="volume-value mono">{muted ? 0 : volume}</span>
    </span>
  );
}
