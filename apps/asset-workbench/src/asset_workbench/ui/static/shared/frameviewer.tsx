// The frame set viewer: one set's frames at full size, in order, over the page, as the
// enlarge view is for a render. A filmstrip of every frame under the picture, a play button
// and its speed, and beside them what the drawer says of the set and the ways on. Frames come
// from the set's thumbnail route by index, so any known project's set can be shown, open or not.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { usePlayer } from "../lib/player.js";
import { Transport } from "./anim_play.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { bytesText, clamp } from "../lib/format.js";
import { NumberField } from "../ui/fields.js";
import { IconArrowRight, IconChecklist } from "../ui/icons.js";
import { EmptyState } from "../ui/empty.js";
import { History } from "./history.js";
import * as api from "../lib/api.js";
import { closeOnSelf, FrameStrip, StageNav, useViewerKeys, ViewerShell } from "./viewer_shell.js";
import { Facts } from "../ui/facts.js";

// The frame viewer's own keys, in the viewer scope: [ and ] step between sets.
defineKeys("viewer", {
  prevSet: { keys: ["["], label: "previous set" },
  nextSet: { keys: ["]"], label: "next set" },
});

const BIG = 640;
const STRIP = 96;

// A frame sets place entry: a sized set, with the project it is in.
export type FrameSet = Schema<"SizedFrameSet"> & { project: string; project_path: string };

// history.js is not typed yet: what this viewer passes it.
type HistoryProps = { kind: string; id: string; project?: string | null; empty?: string };
const SetHistory = History as (props: HistoryProps) => JSX.Element;

type FrameUrl = (at: number, width: number) => string;

// Every frame is fetched once up front, so playing does not wait on each one.
function usePreloadedFrames(set: FrameSet, count: number, frameUrl: FrameUrl) {
  useEffect(() => {
    const held: HTMLImageElement[] = [];
    for (let at = 0; at < count; at++) {
      const image = new Image();
      image.src = frameUrl(at, BIG);
      held.push(image);
    }
    return () => held.forEach((image) => { image.src = ""; });
  }, [set.project_path, set.name, count]);
}

type FrameSetStageProps = {
  set: FrameSet;
  count: number;
  index: number;
  playing: boolean;
  fps: string;
  frameUrl: FrameUrl;
  hasSetSteps: boolean;
  onGo: (at: number) => void;
  onToggle: () => void;
  onFps: (fps: string) => void;
  onClose: () => void;
};

function FrameSetStage({ set, count, index, playing, fps, frameUrl, hasSetSteps, onGo, onToggle, onFps, onClose }: FrameSetStageProps): JSX.Element {
  return (
    <div class="fsv-main">
      <div class="lbx-stage" onClick={closeOnSelf(onClose)}>
        <img class="lbx-img fsv-img" src={frameUrl(index, BIG)} alt={`${set.name}, frame ${index + 1}`} />
        <StageNav index={index} last={count - 1} onGo={onGo} noun="frame" />
      </div>
      <div class="fsv-bar">
        <Transport playing={playing} onToggle={onToggle} onStep={(by) => onGo(index + by)} keys>
          <span class="mono fsv-at">frame {index + 1} / {count}</span></Transport>
        <span class="grow"></span>
        <div class="fsv-fps"><NumberField label="fps" value={fps} min={1} max={60} step={1}
          onInput={(event) => onFps(event.currentTarget.value)} /></div>
      </div>
      <FrameStrip count={count} index={index} onPick={onGo}
        cell={(at) => <img loading="lazy" src={frameUrl(at, STRIP)} alt="" />} />
      <div class="fsv-hint">left / right step · space plays · {hasSetSteps ? "[ ] previous / next set · " : ""}esc closes</div>
    </div>
  );
}

function FrameSetDetails({ set }: { set: FrameSet }): JSX.Element {
  return (
    <>
      <Facts className="fsv-facts" label={undefined} items={[
        ["frames", set.count, { mono: true }],
        set.bytes != null && ["on disk", bytesText(set.bytes), { mono: true }],
        ["project", set.project + (set.external ? " · a folder opened as it is" : ""), { wide: true }],
      ]} />
      {!set.external && <SetHistory kind="frameset" id={set.name} project={set.project_path}
        empty="Not made from another set, and nothing has been made from it yet." />}
      <section class="lbx-block"><div class="lbx-label">used by</div>
        {set.used_by.length === 0
          ? <EmptyState inline icon={IconChecklist} title="nothing links to this set">A catalog slot that links it shows here.</EmptyState>
          : <ul class="fs-used">{set.used_by.map((user) => <li key={user}>{user}</li>)}</ul>}</section>
    </>
  );
}

type FrameSetViewerProps = {
  set: FrameSet;
  onClose: () => void;
  onOpen: (set: FrameSet) => void;
  onRemove?: ((set: FrameSet) => void) | null;
  onStep?: ((delta: number) => void) | null;
};

// set: a frame sets place entry, keyed by the caller so another set starts afresh. onOpen(set)
// opens it in pick; onRemove(set) asks to remove it (left out for a folder opened as it is);
// onStep(delta) moves to the previous or next set shown, when there is one.
export function FrameSetViewer({ set, onClose, onOpen, onRemove, onStep }: FrameSetViewerProps): JSX.Element {
  const [fps, setFps] = useState("12");
  const count = Math.max(1, set.count || 0);
  const rate = clamp(Number(fps) || 12, 1, 60);
  const { at: index, setAt: setIndex, playing, setPlaying, toggle } = usePlayer(count, () => 1000 / rate, { playing: false });
  const frameUrl: FrameUrl = (at, width) => api.catalog.framesetThumbUrl(set.project_path, set.name, width, at);
  usePreloadedFrames(set, count, frameUrl);

  const go = (at: number) => { setPlaying(false); setIndex(clamp(at, 0, count - 1)); };
  useViewerKeys({
    onClose,
    step: (by) => go(index + by),
    home: () => go(0),
    end: () => go(count - 1),
    toggle,
    keys: handle("viewer", {
      prevSet: () => (onStep ? onStep(-1) : false),
      nextSet: () => (onStep ? onStep(1) : false),
    }),
  });

  const main = <FrameSetStage set={set} count={count} index={index} playing={playing} fps={fps} frameUrl={frameUrl}
    hasSetSteps={!!onStep} onGo={go} onToggle={toggle} onFps={setFps} onClose={onClose} />;
  const foot = (
    <>
      {onRemove && <button class="btn text remove" onClick={() => onRemove(set)}>remove…</button>}
      <span class="grow"></span>
      <button class="btn filled" onClick={() => onOpen(set)}>open in pick <IconArrowRight size="sm" /></button>
    </>
  );
  return (
    <ViewerShell className="fsv" label={`${set.name}: frames`} main={main} panelLabel="frame set details"
      title={set.name} titleTip={set.path} foot={foot} onClose={onClose}>
      <FrameSetDetails set={set} />
    </ViewerShell>
  );
}
