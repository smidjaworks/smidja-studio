// The tray along pick's foot: the picks as they will be saved (frame order,
// which is the order the animation plays them), played as a loop, and the save
// that ends the stage. A pick clicked here is found in the grid; its × unpicks it. view… (or a
// pick double-clicked) looks at the picks large on their own, in pick_viewer.tsx.

import type { JSX } from "preact";
import { useEffect } from "../../vendor/hooks.module.js";
import { IconPause, IconPlay, IconX, IconZoomIn } from "../../ui/icons.js";
import * as api from "./api.js";
import { usePlayer } from "../../lib/player.js";
import { t, tn } from "../../lib/i18n.js";
import { Thumb } from "../../shared/thumb.js";
import { PickViewer } from "./pick_viewer.js";
import type { PickFrame } from "./pick_model.js";
import { IconButton } from "../../ui/icon_button.js";

const FPS = 8;
// The tray stays one line: past this many picks the rest are counted, not drawn.
const SHOWN = 24;

type PicksTrayProps = {
  picks: number[];
  frames: PickFrame[];
  revision?: string | null;
  // The set the picks are made from, named in the viewer's title.
  setName: string;
  // The size check's heights by frame, empty until it has measured.
  heights?: number[];
  // The pick the viewer is open at (an index into the picks), null while it is shut; the grid
  // holds it, so it hears no key while the viewer is open.
  viewAt: number | null;
  onView: (at: number | null) => void;
  onFind: (index: number) => void;
  onUnpick: (index: number) => void;
  onSave: () => void;
  saveLabel?: Children;
  isSaving?: boolean; // the save runs: its button turns its ring and takes no second press
  saveTitle?: string;
  next?: Children;
  drifts?: Record<number, string>;
  // Picked by number: how many frames of the clip each suggested pick stands for.
  standsFor?: Record<number, number>;
};

// `picks` are frame indices, sorted; `frames` the measured frames, for names; `drifts` a
// pick's size drift as text ({index: "−31%"}) for the ones that are off size. The viewer is drawn
// beside the tray, not in it: the sticky tray is a stacking context the scrim must not sit in.
export function PicksTray(props: PicksTrayProps): JSX.Element {
  const { picks, frames, revision, viewAt, onView } = props;
  return (
    <>
      <PicksBar {...props} />
      {viewAt !== null && picks.length > 0 && <PickViewer picks={picks} frames={frames} start={viewAt} fps={FPS}
        setName={props.setName} revision={revision} heights={props.heights} onFind={props.onFind} onUnpick={props.onUnpick} onClose={() => onView(null)} />}
    </>
  );
}

// The tray itself: the head, the picks as chips, the loop and the save.
function PicksBar(props: PicksTrayProps): JSX.Element {
  const { picks, frames, revision, onView, onFind, onUnpick, onSave, saveLabel, saveTitle, next, drifts = {}, standsFor = {}, isSaving = false } = props;
  const nameOf = (i: number) => (frames[i] ? frames[i].name : t("frame {n}", { n: i + 1 }));
  const view = (i: number) => onView(Math.max(0, picks.indexOf(i)));
  return (
    <div class="picks-tray" role="region" aria-label={t("your picks")}>
      <div class="picks-main">
        <PicksHead count={picks.length} onView={() => onView(0)} />
        <div class="picks-strip">
          {picks.slice(0, SHOWN).map((i) => <PickChip key={i} index={i} name={nameOf(i)} revision={revision}
            drift={drifts[i]} stands={standsFor[i]} onFind={onFind} onView={view} onUnpick={onUnpick} />)}
          {picks.length > SHOWN && <span class="count">{t("+{n} more", { n: picks.length - SHOWN })}</span>}
        </div>
      </div>
      <PicksLoop picks={picks} revision={revision} />
      <div class="picks-save">
        <button type="button" class="btn filled" disabled={!picks.length || isSaving} aria-busy={isSaving} onClick={onSave} title={saveTitle}>{saveLabel}</button>
        {next && <span class="count">{next}</span>}
      </div>
    </div>
  );
}

type PicksHeadProps = { count: number; onView: () => void };

// The tray's head: what it holds, how many, and view… to look at the picks large.
function PicksHead({ count, onView }: PicksHeadProps): JSX.Element {
  return (
    <div class="picks-head">
      <span class="picks-label">{t("your picks, in order")}</span>
      <span class="count">{count
        ? tn(count, "{n} frame · click one to find it in the grid", "{n} frames · click one to find it in the grid")
        : t("nothing picked yet: click frames in the grid")}</span>
      <span class="grow"></span>
      <button type="button" class="btn text small" disabled={!count} title={t("look at the picks large, in order")}
        onClick={onView}><IconZoomIn size="sm" /> {t("view…")}</button>
    </div>
  );
}

type PickChipProps = {
  index: number;
  name: string;
  revision?: string | null;
  drift?: string;
  stands?: number;
  onFind: (index: number) => void;
  onView: (index: number) => void;
  onUnpick: (index: number) => void;
};

// One pick in the strip: found in the grid on a click, looked at large on a double-click,
// unpicked by its ×.
function PickChip({ index, name, revision, drift, stands, onFind, onView, onUnpick }: PickChipProps): JSX.Element {
  return (
    <div class="pick-chip">
      <button type="button" class="pick-thumb" title={t("{name}: click finds it in the grid, double-click views it", { name })}
        aria-label={t("find frame {n}", { n: index + 1 })} onClick={() => onFind(index)} onDblClick={() => onView(index)}>
        <Thumb draggable={false} lazy={false} alt={name} src={api.pick.thumbUrl(index, 192, revision)} />
        <span class="pick-num">{index + 1}</span>
        {stands !== undefined && stands > 1 && <span class="pick-num pick-stands" title={tn(stands, "stands for {n} frame of the clip", "stands for {n} frames of the clip")}>×{stands}</span>}
        {drift && <span class="size-chip warn pick-drift" title={t("off the picks' median height")}>{drift}</span>}
      </button>
      <IconButton icon={IconX} size="xs" look="pick-drop" label={t("unpick frame {n}", { n: index + 1 })} onClick={() => onUnpick(index)} />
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
