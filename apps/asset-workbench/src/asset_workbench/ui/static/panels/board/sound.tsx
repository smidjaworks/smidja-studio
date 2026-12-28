// A sound on a board (board prototyping canvas 2026-11-13, M1 step 2): a library track, pointed at
// and never copied, drawn as a small card: its name over the shared `TrackLine` (play, its
// waveform with the part heard lit, its length). It never starts by itself and the head's
// *animate* switch does not drive it; one track plays at a time wherever it was started
// (track_audio.ts). A press on its play button is the button's alone: it neither selects the card
// nor drags it.
//
//   <SoundBody item={item} … />        // its body (kinds.tsx)
//   <SoundBar item={item} ctx={ctx} />  // its bar: what it is and its length, its name

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { trackText } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { TrackLine } from "../../shared/track_player.js";
import { usePeaks } from "../../shared/track_audio.js";
import type { SoundItem } from "./model.js";
import type { BodyProps, KindContext } from "./kinds.js";

// How many bars a card's waveform is read at: TrackLine's own, so the two ask once.
const BARS = 24;

const srcOf = (item: SoundItem): string => api.library.imageUrl(item.source.ref);

// A press on a button of the line stays the button's: the board neither selects nor drags.
export const keepButton = (e: PointerEvent) => { if ((e.target as Element).closest("button")) e.stopPropagation(); };

export function SoundBody({ item }: BodyProps<SoundItem>): JSX.Element {
  const name = item.name || t("sound");
  return (
    <div class="bd-sound-card">
      <span class="bd-sound-name">{name}</span>
      <span class="bd-sound-line" onPointerDown={keepButton}>
        <TrackLine id={"board-" + item.id} src={srcOf(item)} label={name} />
      </span>
    </div>
  );
}

// "sound · 1.5 s", the length once the track has been read.
export function SoundBar({ item, ctx }: { item: SoundItem; ctx: KindContext }): JSX.Element {
  const found = usePeaks(srcOf(item), BARS);
  return (
    <>
      <span class="hint">{t("sound")}{found?.seconds ? ` · ${trackText(found.seconds)}` : ""}</span>{ctx.nameField}
    </>
  );
}
