// The animation player: one animation file big, over the page, frame by frame. Built like the
// frame set viewer (frameviewer.tsx): the stage, a bar under it, a strip of every frame with how long
// each shows, and a panel beside with what the caller says of it and the ways on. Onion skin draws
// the frame before faintly beneath; the pixel grid shows once pixels are big; "try a speed" plays
// every frame for the same time without changing the file.

import type { JSX, RefObject } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { usePref } from "../lib/prefs.js";
import { usePlayer } from "../lib/player.js";
import { Segmented, Switch } from "../ui/toggles.js";
import { BEHIND, behindClass, drawFrame, sequence, Sprite, standsOf, Transport, useAnim, useBehind } from "./anim_play.js";
import type { Anim, Behind, Zoom } from "./anim_play.js";
import { FrameStrip, useViewerKeys, ViewerShell } from "./viewer_shell.js";
import { Loading } from "../ui/empty.js";
import { Facts } from "../ui/facts.js";
import { t } from "../lib/i18n.js";

// The animation player's own keys, in the viewer scope.
defineKeys("viewer", {
  onion: { keys: ["o"], label: t("onion skin") },
  grid: { keys: ["g"], label: t("grid") },
});

const ZOOMS: Zoom[] = ["fit", 4, 8, 16];
// "file" plays each frame for as long as the file says; a number is fps for every frame alike.
type TrySpeed = "file" | number;
const TRY: [TrySpeed, string][] = [["file", "file"], [6, "6"], [8, "8"], [10, "10"], [12, "12"], [15, "15"]];
const STRIP = 64;

// A fact of the panel: [label, value].
type Fact = [string, Children];

// Where the frames are in their play order, and the frame that is.
function useAnimPlay(anim: Anim | null | undefined, url: string, trySpeed: TrySpeed, isPingpong: boolean) {
  const count = anim ? anim.frames.length : 0;
  const plays = sequence(count, isPingpong);
  const msOf = (frame: number) => (!anim ? 0 : trySpeed === "file" ? anim.frames[frame].ms : 1000 / trySpeed);
  // `at` is a place in the play order, not a frame.
  const player = usePlayer(plays.length, (at) => msOf(plays[at % plays.length]));
  const { at, setAt, setPlaying } = player;
  const index = count ? plays[at % plays.length] : 0;
  const before = plays[(at - 1 + plays.length) % plays.length];
  // Another file starts at its first frame.
  useEffect(() => { setAt(0); }, [url]);
  const go = (frame: number) => { setPlaying(false); setAt(Math.max(0, plays.indexOf(frame))); };
  return { ...player, count, index, before, msOf, go };
}

// The room the stage leaves for the picture, measured again when the window resizes.
function useStageRoom(stage: RefObject<HTMLDivElement | null>) {
  const [room, setRoom] = useState({ width: 640, height: 480 });
  useEffect(() => {
    const measure = () => stage.current && setRoom({ width: stage.current.clientWidth - 32, height: stage.current.clientHeight - 32 });
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);
  return room;
}

type AnimView = { onion: boolean; setOnion: (on: boolean) => void; grid: boolean; setGrid: (on: boolean) => void;
  zoom: Zoom; setZoom: (zoom: Zoom) => void; behind: Behind; setBehind: (behind: Behind) => void };

// How the player shows the file: onion skin, pixel grid, zoom and what is behind, remembered.
function useAnimView(): AnimView {
  const [onion, setOnion] = usePref("anim.player.onion", false, { scope: "global" });
  const [grid, setGrid] = usePref("anim.player.grid", true, { scope: "global" });
  const isZoom = (value: unknown) => ZOOMS.includes(value as Zoom);
  const [zoom, setZoom] = usePref<Zoom>("anim.player.zoom", "fit", { valid: isZoom, scope: "global" });
  const [behind, setBehind] = useBehind();
  return { onion, setOnion, grid, setGrid, zoom, setZoom, behind, setBehind };
}

function factsOf(anim: Anim | null | undefined, facts: Fact[]): Fact[] {
  if (!anim) return facts;
  const stands = standsOf(anim);
  return [
    ...facts,
    [t("frames"), t("{n}, at {fps} fps · {seconds} s a loop", { n: anim.frames.length, fps: anim.fps, seconds: (anim.total / 1000).toFixed(2) })],
    [t("frame size"), `${anim.width} × ${anim.height} px`],
    ...(stands ? [[t("stands"), t("{n} px of it", { n: stands })] as Fact] : []),
  ];
}

type AnimStageProps = {
  anim: Anim | null | undefined;
  url: string;
  title: string;
  index: number;
  ms: number;
  scale: number;
  behind: Behind;
  stage: RefObject<HTMLDivElement | null>;
  canvas: RefObject<HTMLCanvasElement | null>;
};

function AnimStage({ anim, url, title, index, ms, scale, behind, stage, canvas }: AnimStageProps): JSX.Element {
  const count = anim ? anim.frames.length : 0;
  return (
    <div class={"lbx-stage anim-stage " + behindClass(behind)} ref={stage}>
      {anim === undefined ? <Loading inline>{t("reading the file…")}</Loading>
        : anim === null ? <Sprite url={url} alt={title} className="anim-fallback" />
          : <canvas ref={canvas} class="anim-sprite" role="img" aria-label={t("{title}, frame {n} of {count}", { title, n: index + 1, count })}></canvas>}
      {anim && <span class="anim-stage-say mono">{t("frame {n} / {count}", { n: index + 1, count })} · {Math.round(ms)} ms · {scale >= 1 ? scale : scale.toFixed(2)}×</span>}
    </div>
  );
}

type AnimBarProps = { view: AnimView; playing: boolean; isPingpong: boolean; onToggle: () => void; onStep: (by: number) => void; onPingpong: () => void };

function AnimBar({ view, playing, isPingpong, onToggle, onStep, onPingpong }: AnimBarProps): JSX.Element {
  const { onion, setOnion, grid, setGrid, zoom, setZoom, behind, setBehind } = view;
  return (
    <div class="fsv-bar anim-bar">
      <Transport playing={playing} onToggle={onToggle} onStep={onStep} keys />
      <span class="hint">{t("zoom")}</span>
      <Segmented label={t("zoom")} value={zoom} onChange={setZoom} options={ZOOMS.map((option) => [option, option === "fit" ? t("fit") : `${option}×`])} />
      <Switch label={t("onion skin")} checked={onion} onChange={() => setOnion(!onion)} />
      <Switch label={t("pixel grid")} checked={grid} onChange={() => setGrid(!grid)} />
      <Switch label={t("there and back")} checked={isPingpong} onChange={onPingpong} />
      <span class="hint">{t("behind")}</span>
      <Segmented label={t("behind")} value={behind} onChange={setBehind} options={BEHIND} />
    </div>
  );
}

type AnimStripProps = { anim: Anim; index: number; behind: Behind; msOf: (frame: number) => number; onPick: (frame: number) => void };

function AnimStrip({ anim, index, behind, msOf, onPick }: AnimStripProps): JSX.Element {
  const zoom = Math.min(STRIP / anim.height, 1.5 * STRIP / anim.width);
  return (
    <FrameStrip className="anim-strip" count={anim.frames.length} index={index} onPick={onPick}
      cellClass={"anim-cell " + behindClass(behind)} cellLabel={(at) => t("frame {n}, {ms} ms", { n: at + 1, ms: Math.round(anim.frames[at].ms) })}
      cell={(at) => (
        <>
          <Sprite anim={anim} index={at} zoom={zoom} />
          <span class="mono">{Math.round(msOf(at))} ms</span>
        </>
      )} />
  );
}

type AnimPanelProps = { anim: Anim | null | undefined; status: Children; head: Children; facts: Fact[]; trySpeed: TrySpeed; onTrySpeed: (speed: TrySpeed) => void };

function AnimPanel({ anim, status, head, facts, trySpeed, onTrySpeed }: AnimPanelProps): JSX.Element {
  return (
    <>
      {status}
      {head}
      <Facts className="anim-facts" items={factsOf(anim, facts)} />
      <section class="lbx-block"><div class="lbx-label">{t("try a speed")}</div>
        <Segmented label={t("try a speed")} value={trySpeed} onChange={onTrySpeed} options={TRY} />
        <div class="hint">{t("fps, for every frame alike; only here: the file keeps its own until it is saved again in animate")}</div>
      </section>
    </>
  );
}

// Until the file is read there is nothing to step; Escape still closes.
function useAnimPlayerKeys(play: ReturnType<typeof useAnimPlay>, view: AnimView, onClose: () => void) {
  const { count, step, go, toggle } = play;
  useViewerKeys(count ? {
    onClose,
    step,
    home: () => go(0),
    end: () => go(count - 1),
    toggle,
    keys: handle("viewer", {
      onion: () => view.setOnion(!view.onion),
      grid: () => view.setGrid(!view.grid),
    }),
  } : { onClose });
}

type AnimPlayerProps = {
  url: string;
  title: string;
  status?: Children;
  facts?: Fact[];
  head?: Children;
  actions?: Children;
  onClose: () => void;
};

// url: the animation file. title, status (a node) and facts ([[label, value]]) are the caller's;
// head is put beside the title (other animations of the same character); actions fill the foot.
export function AnimPlayer({ url, title, status = null, facts = [], head = null, actions = null, onClose }: AnimPlayerProps): JSX.Element {
  const anim = useAnim(url);
  const [trySpeed, setTrySpeed] = useState<TrySpeed>("file");
  const [isPingpong, setPingpong] = useState(false);
  const view = useAnimView();
  const play = useAnimPlay(anim, url, trySpeed, isPingpong);
  const stage = useRef<HTMLDivElement | null>(null);
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const room = useStageRoom(stage);
  const fit = anim ? Math.min(room.width / anim.width, room.height / anim.height) : 1;
  const scale = view.zoom === "fit" ? (fit >= 1 ? Math.floor(fit) : fit) : view.zoom;
  useEffect(() => {
    if (anim && canvas.current) drawFrame(canvas.current, anim, play.index, { zoom: scale, onion: view.onion ? play.before : null, grid: view.grid });
  }, [anim, play.index, scale, view.onion, view.grid]);
  useAnimPlayerKeys(play, view, onClose);

  const main = (
    <div class="fsv-main">
      <AnimStage anim={anim} url={url} title={title} index={play.index} ms={anim ? play.msOf(play.index) : 0} scale={scale}
        behind={view.behind} stage={stage} canvas={canvas} />
      <AnimBar view={view} playing={play.playing} isPingpong={isPingpong} onToggle={play.toggle} onStep={play.step}
        onPingpong={() => { setPingpong(!isPingpong); play.setAt(0); }} />
      {anim && <AnimStrip anim={anim} index={play.index} behind={view.behind} msOf={play.msOf} onPick={play.go} />}
      <div class="fsv-hint">{t("← → step · space plays · home / end first and last · o onion skin · g grid · esc closes")}</div>
    </div>
  );
  return (
    <ViewerShell className="fsv anim-player" label={t("{title}: player", { title })} main={main} panelLabel={t("about this animation")}
      title={title} titleTip={title} foot={actions} footClass="anim-actions" onClose={onClose}>
      <AnimPanel anim={anim} status={status} head={head} facts={facts} trySpeed={trySpeed} onTrySpeed={setTrySpeed} />
    </ViewerShell>
  );
}
