// The tray along pick's foot: the picks as they will be saved (frame order,
// which is the order the animation plays them), played as a loop, and the save
// that ends the stage. A pick clicked here is found in the grid; its × unpicks it.

import type { JSX } from "preact";
import { useEffect } from "../../vendor/hooks.module.js";
import { IconPause, IconPlay, IconX } from "../../ui/icons.js";
import * as api from "./api.js";
import { usePlayer } from "../../lib/player.js";
import { t, tn } from "../../lib/i18n.js";
import { Thumb } from "../../shared/thumb.js";

const FPS = 8;
// The tray stays one line: past this many picks the rest are counted, not drawn.
const SHOWN = 24;

type PicksTrayProps = {
  picks: number[];
  frames: { name: string }[];
  revision?: string | null;
  onFind: (index: number) => void;
  onUnpick: (index: number) => void;
  // None: the host saves (the pick frames… dialog's foot), and the tray only shows the picks.
  onSave?: (() => void) | null;
  saveLabel?: Children;
  saveTitle?: string;
  next?: Children;
  drifts?: Record<number, string>;
};

// `picks` are frame indices, sorted; `frames` the measured frames, for names; `drifts` a
// pick's size drift as text ({index: "−31%"}) for the ones that are off size.
export function PicksTray({ picks, frames, revision, onFind, onUnpick, onSave, saveLabel, saveTitle, next, drifts = {} }: PicksTrayProps): JSX.Element {
  const nameOf = (i: number) => (frames[i] ? frames[i].name : `frame ${i + 1}`);
  return (
    <div class="picks-tray" role="region" aria-label={t("your picks")}>
      <div class="picks-main">
        <div class="picks-head">
          <span class="picks-label">{t("your picks, in order")}</span>
          <span class="count">{picks.length
            ? tn(picks.length, "{n} frame · click one to find it in the grid", "{n} frames · click one to find it in the grid")
            : t("nothing picked yet: click frames in the grid")}</span>
        </div>
        <div class="picks-strip">
          {picks.slice(0, SHOWN).map((i) => <PickChip key={i} index={i} name={nameOf(i)} revision={revision}
            drift={drifts[i]} onFind={onFind} onUnpick={onUnpick} />)}
          {picks.length > SHOWN && <span class="count">{t("+{n} more", { n: picks.length - SHOWN })}</span>}
        </div>
      </div>
      <PicksLoop picks={picks} revision={revision} />
      {onSave && <div class="picks-save">
        <button class="btn filled" disabled={!picks.length} onClick={onSave} title={saveTitle}>{saveLabel}</button>
        {next && <span class="count">{next}</span>}
      </div>}
    </div>
  );
}

type PickChipProps = {
  index: number;
  name: string;
  revision?: string | null;
  drift?: string;
  onFind: (index: number) => void;
  onUnpick: (index: number) => void;
};

// One pick in the strip: found in the grid on a click, unpicked by its ×.
function PickChip({ index, name, revision, drift, onFind, onUnpick }: PickChipProps): JSX.Element {
  return (
    <div class="pick-chip">
      <button type="button" class="pick-thumb" title={t("{name}: find it in the grid", { name })}
        aria-label={t("find frame {n}", { n: index + 1 })} onClick={() => onFind(index)}>
        <Thumb draggable={false} lazy={false} alt={name} src={api.pick.thumbUrl(index, 192, revision)} />
        <span class="pick-num">{index + 1}</span>
        {drift && <span class="size-chip warn pick-drift" title={t("off the picks' median height")}>{drift}</span>}
      </button>
      <button type="button" class="pick-drop" title={t("unpick it")} aria-label={t("unpick frame {n}", { n: index + 1 })}
        onClick={() => onUnpick(index)}><IconX size="xs" /></button>
    </div>
  );
}

type PicksLoopProps = { picks: number[]; revision?: string | null };

// Steps through the picks at FPS; the frame shown is an index into `picks`, back to the first
// whenever the picks change or it is paused or played.
function usePicksLoop(picks: number[]) {
  const player = usePlayer(picks.length, () => 1000 / FPS);
  const { playing, setPlaying } = player;
  useEffect(() => { player.setAt(0); }, [picks.length, playing]);
  const at = Math.min(player.at, Math.max(0, picks.length - 1));
  return { at, isPlaying: playing, setPlaying };
}

// The picks played as a loop; a click plays or pauses it.
function PicksLoop({ picks, revision }: PicksLoopProps): JSX.Element {
  const { at, isPlaying, setPlaying } = usePicksLoop(picks);
  return (
    <button type="button" class="picks-play" disabled={!picks.length}
      aria-label={isPlaying ? t("pause the picks") : t("play the picks")} aria-pressed={isPlaying}
      title={isPlaying ? t("pause") : t("play")} onClick={() => setPlaying(!isPlaying)}>
      {picks.length
        ? <Thumb draggable={false} lazy={false} alt={t("the picks played as a loop")} src={api.pick.thumbUrl(picks[at], 240, revision)} />
        : <span class="picks-empty empty-slot"><IconPlay size="lg" /></span>}
      <span class="picks-play-label">{isPlaying ? <IconPause size="sm" /> : <IconPlay size="sm" />} {FPS} fps</span>
    </button>
  );
}
