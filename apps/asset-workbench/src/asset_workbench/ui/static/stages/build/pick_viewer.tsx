// The picks looked at large on their own (TODO canvas 2026-11-24, 1B): the frame set viewer's
// shell (shared/viewer_shell.tsx) over the picks instead of a set's frames, in play order. Nothing
// is picked here, but the pick shown can be unpicked (TODO 2026-12-22, 2): it leaves the picks and
// the viewer goes on to the next. Its one way on finds the frame shown in the grid.

import type { JSX } from "preact";
import { useLayoutEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { useSelfPress } from "../../lib/hooks.js";
import { usePlayer } from "../../lib/player.js";
import { clamp, sizeText } from "../../lib/format.js";
import { Facts } from "../../ui/facts.js";
import { Thumb } from "../../shared/thumb.js";
import { FramesBar, FrameStrip, StageNav, usePreloaded, useViewerKeys, ViewerShell, rateOf } from "../../shared/viewer_shell.js";
import * as api from "./api.js";
import { fmt } from "./pick_model.js";
import type { PickFrame } from "./pick_model.js";
import { t } from "../../lib/i18n.js";

const STRIP = 96;

type Size = { width: number; height: number };

// The player over the picks: opened stopped at `start` (an index into the picks).
function usePicksPlayer(count: number, start: number, firstFps: number) {
  const [fps, setFps] = useState(String(firstFps));
  const rate = rateOf(fps, firstFps);
  const player = usePlayer(count, () => 1000 / rate, { playing: false });
  useLayoutEffect(() => { player.setAt(clamp(start, 0, count - 1)); }, []);
  const at = Math.min(player.at, count - 1);
  const go = (to: number) => player.goTo(clamp(to, 0, count - 1));
  return { at, go, fps, setFps, playing: player.playing, toggle: player.toggle };
}

type PicksPlayer = ReturnType<typeof usePicksPlayer>;

// The focus into the stage as it opens, so the grid under it hears no key; back to what had it as
// it closes, unless it has meanwhile gone on outside the viewer (find it in the grid).
function useFocusIn() {
  const stage = useRef<HTMLDivElement | null>(null);
  useLayoutEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    const scrim = stage.current?.closest(".lbx-scrim") ?? null;
    stage.current?.focus({ preventScroll: true });
    return () => {
      const now = document.activeElement;
      const isInside = !now || now === document.body || Boolean(scrim?.contains(now));
      if (isInside && before && before.isConnected) before.focus({ preventScroll: true });
    };
  }, []);
  return stage;
}

type PickViewerStageProps = {
  picks: number[];
  play: PicksPlayer;
  revision?: string | null;
  onSize: (index: number, size: Size) => void;
  onClose: () => void;
};

// The pick shown large with the arrows over it, the play bar, and the picks as a strip.
function PickViewerStage({ picks, play, revision, onSize, onClose }: PickViewerStageProps): JSX.Element {
  const stage = useFocusIn();
  const { at, go } = play;
  const index = picks[at];
  const stagePress = useSelfPress(onClose);
  return (
    <div class="fsv-main" ref={stage} tabIndex={-1}>
      <div class="lbx-stage" {...stagePress}>
        <img class="lbx-img fsv-img" src={api.pick.frameUrl(index, revision)} alt={t("pick {n}, frame {frame}", { n: at + 1, frame: index + 1 })}
          onLoad={(event) => onSize(index, { width: event.currentTarget.naturalWidth, height: event.currentTarget.naturalHeight })} />
        <StageNav index={at} last={picks.length - 1} onGo={go} noun="frame" />
      </div>
      <FramesBar playing={play.playing} onToggle={play.toggle} onStep={(by) => go(at + by)}
        counter={t("pick {n} / {count}", { n: at + 1, count: picks.length })} fps={play.fps} onFps={play.setFps} />
      <FrameStrip count={picks.length} index={at} onPick={go} label={t("your picks")}
        cellLabel={(k) => t("pick {n}, frame {frame}", { n: k + 1, frame: picks[k] + 1 })}
        cell={(k) => <Thumb src={api.pick.thumbUrl(picks[k], STRIP, revision)} />} />
    </div>
  );
}

type PickFactsProps = { picks: number[]; at: number; frames: PickFrame[]; heights: number[]; size?: Size };

// What is known of the pick shown: where it is in the picks and in the source, its run, how sharp,
// how tall the character is (once the size check has measured), the frame's size and its file.
function PickFacts({ picks, at, frames, heights, size }: PickFactsProps): JSX.Element {
  const index = picks[at];
  const frame = frames[index];
  const height = heights[index];
  return (
    <Facts className="fsv-facts" items={[
      [t("pick"), `${at + 1} / ${picks.length}`, { mono: true }],
      [t("frame"), t("{n} of {count}", { n: index + 1, count: frames.length }), { mono: true }],
      frame && [t("run"), t("{group} ×{size}", { group: frame.group, size: frame.group_size }), { mono: true }],
      frame && [t("sharpness"), fmt(frame.sharpness), { mono: true }],
      heights.length > 0 && [t("height"), height ? `${height} px` : null, { mono: true }],
      size && [t("size"), sizeText(size.width, size.height), { mono: true }],
      frame && [t("file"), frame.name, { mono: true, wide: true }],
    ]} />
  );
}

type PickViewerProps = {
  picks: number[];
  frames: PickFrame[];
  start: number;
  fps: number;
  setName: string;
  revision?: string | null;
  heights?: number[];
  onFind: (index: number) => void;
  onUnpick: (index: number) => void;
  onClose: () => void;
};

// `picks` are frame indices, sorted (the play order), never empty; `start` the pick it opens at;
// `heights` the size check's heights by frame, empty until measured. onFind(index) and
// onUnpick(index) are the tray's.
export function PickViewer({ picks, frames, start, fps, setName, revision, heights = [], onFind, onUnpick, onClose }: PickViewerProps): JSX.Element {
  const play = usePicksPlayer(picks.length, start, fps);
  const [sizes, setSizes] = useState<Record<number, Size>>({});
  const index = picks[play.at];
  usePreloaded(picks.map((i) => api.pick.frameUrl(i, revision)));
  useViewerKeys({ onClose, step: (by) => play.go(play.at + by), home: () => play.go(0), end: () => play.go(picks.length - 1), toggle: play.toggle });
  const title = t("your picks · {set}", { set: setName });
  const foot = (
    <>
      <button type="button" class="btn text" onClick={() => { onFind(index); onClose(); }}>{t("find it in the grid")}</button>
      <button type="button" class="btn text" onClick={() => onUnpick(index)}>{t("unpick it")}</button>
      <span class="grow"></span>
      <button type="button" class="btn filled" onClick={onClose}>{t("close")}</button>
    </>
  );
  const main = <PickViewerStage picks={picks} play={play} revision={revision} onClose={onClose}
    onSize={(i, size) => setSizes((now) => ({ ...now, [i]: size }))} />;
  return (
    <ViewerShell className="fsv" label={title} main={main} panelLabel={t("pick details")} title={title} foot={foot} onClose={onClose}>
      <PickFacts picks={picks} at={play.at} frames={frames} heights={heights} size={sizes[index]} />
    </ViewerShell>
  );
}
