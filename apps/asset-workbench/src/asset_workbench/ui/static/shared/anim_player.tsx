// The animation player: one animation file big, over the page, frame by frame. Built like the
// frame set viewer (frameviewer.tsx): the stage, a bar under it, a strip of every frame with how long
// each shows, and a panel beside with what the caller says of it and the ways on. Onion skin draws
// the frame before faintly beneath; the pixel grid shows once pixels are big. Its one speed control
// scales the file's own timings (½×, 1×, 2×) or plays every frame for the same time (6-15 fps),
// without changing the file.

import type { JSX, RefObject } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useElementSize } from "../lib/hooks.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { usePlayer } from "../lib/player.js";
import { Switch } from "../ui/toggles.js";
import { SpeedChoice } from "./play_controls.js";
import { behindClass, drawFrame, sequence, Sprite, standsOf, useAnim, useViewChoices, ViewBar } from "./anim_play.js";
import { fitScale, SPEEDS } from "./anim_clock.js";
import type { Anim, Behind, ViewChoices, Zoom } from "./anim_play.js";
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
// "file" plays each frame for as long as the file says (scaled by the view's speed); a number is fps
// for every frame alike.
type TrySpeed = "file" | number;
// The one speed control: the file's timings scaled, then fps for every frame; ids as strings, "x"
// before a scale.
const SPEED_OPTIONS: [string, string][] = [...SPEEDS.map(([speed, label]): [string, string] => ["x" + speed, label]),
  ...[6, 8, 10, 12, 15].map((fps): [string, string] => [String(fps), `${fps} fps`])];
const STRIP = 64;

// A fact of the panel: [label, value].
type Fact = [string, Children];

// Where the frames are in their play order, and the frame that is.
function useAnimPlay(anim: Anim | null | undefined, url: string, trySpeed: TrySpeed, isPingpong: boolean, speed: number) {
  const count = anim ? anim.frames.length : 0;
  const plays = sequence(count, isPingpong);
  const msOf = (frame: number) => (!anim ? 0 : trySpeed === "file" ? anim.frames[frame].ms : 1000 / trySpeed);
  // `at` is a place in the play order, not a frame.
  const player = usePlayer(plays.length, (at) => msOf(plays[at % plays.length]), { speed });
  const { at, setAt, setPlaying } = player;
  const index = count ? plays[at % plays.length] : 0;
  const before = plays[(at - 1 + plays.length) % plays.length];
  // Another file starts at its first frame.
  useEffect(() => { setAt(0); }, [url]);
  const go = (frame: number) => { setPlaying(false); setAt(Math.max(0, plays.indexOf(frame))); };
  return { ...player, count, index, before, msOf, go };
}

// The room the stage leaves for the picture, measured again whenever the stage changes size.
function useStageRoom(stage: RefObject<HTMLDivElement | null>) {
  const { width, height } = useElementSize(stage);
  return width ? { width: width - 32, height: height - 32 } : { width: 640, height: 480 };
}

type AnimView = Required<ViewChoices>;

function factsOf(anim: Anim | null | undefined, facts: Fact[]): Fact[] {
  if (!anim) return facts;
  const stands = standsOf(anim);
  return [
    ...facts,
    [t("frames"), t("{n}, at {fps} fps · {seconds} s a loop", { n: anim.frames.length, fps: anim.fps, seconds: (anim.total / 1000).toFixed(2) })],
    [t("frame size"), `${anim.width}×${anim.height} px`],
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

type Speed = { view: AnimView; trySpeed: TrySpeed; setTrySpeed: (speed: TrySpeed) => void };

// The speed shown: the view's scale while the file's timings play, else the fps tried.
const speedId = ({ view, trySpeed }: Speed): string => (trySpeed === "file" ? "x" + view.speed : String(trySpeed));
function chooseSpeed({ view, setTrySpeed }: Speed, id: string): void {
  const isScale = id.startsWith("x");
  setTrySpeed(isScale ? "file" : Number(id));
  view.setSpeed(isScale ? Number(id.slice(1)) : 1);
}

type AnimBarProps = { speed: Speed; playing: boolean; isPingpong: boolean; onToggle: () => void; onStep: (by: number) => void; onPingpong: () => void };

// The shared view row, its speed the player's own one control, with there and back at its end.
function AnimBar({ speed, playing, isPingpong, onToggle, onStep, onPingpong }: AnimBarProps): JSX.Element {
  // The row's own speed is left out: this one control stands for it.
  return <ViewBar className="fsv-bar" view={{ ...speed.view, setSpeed: undefined }} zooms={ZOOMS} playing={playing} onToggle={onToggle} onStep={onStep}
    extra={<>
      <span class="hint">{t("speed")}</span>
      <SpeedChoice value={speedId(speed)} onChange={(id) => chooseSpeed(speed, id)} speeds={SPEED_OPTIONS} />
      <Switch label={t("there and back")} checked={isPingpong} onChange={onPingpong} />
    </>} />;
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

type AnimPanelProps = { anim: Anim | null | undefined; status: Children; head: Children; facts: Fact[] };

function AnimPanel({ anim, status, head, facts }: AnimPanelProps): JSX.Element {
  return <>{status}{head}<Facts className="anim-facts" items={factsOf(anim, facts)} /></>;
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
  const view: AnimView = useViewChoices("anim.player", { zooms: ZOOMS, grid: true });
  const play = useAnimPlay(anim, url, trySpeed, isPingpong, view.speed);
  const stage = useRef<HTMLDivElement | null>(null);
  const canvas = useRef<HTMLCanvasElement | null>(null);
  const room = useStageRoom(stage);
  const scale = view.zoom === "fit" ? (anim ? fitScale([anim.width, anim.height], room.width, room.height) : 1) : view.zoom;
  useEffect(() => {
    if (anim && canvas.current) drawFrame(canvas.current, anim, play.index, { zoom: scale, onion: view.onion ? play.before : null, grid: view.grid });
  }, [anim, play.index, scale, view.onion, view.grid]);
  useAnimPlayerKeys(play, view, onClose);

  const main = (
    <div class="fsv-main">
      <AnimStage anim={anim} url={url} title={title} index={play.index} ms={anim ? play.msOf(play.index) : 0} scale={scale}
        behind={view.behind} stage={stage} canvas={canvas} />
      <AnimBar speed={{ view, trySpeed, setTrySpeed }} playing={play.playing} isPingpong={isPingpong} onToggle={play.toggle} onStep={play.step}
        onPingpong={() => { setPingpong(!isPingpong); play.setAt(0); }} />
      {anim && <AnimStrip anim={anim} index={play.index} behind={view.behind} msOf={play.msOf} onPick={play.go} />}
    </div>
  );
  return (
    <ViewerShell className="fsv anim-player" label={t("{title}: player", { title })} main={main} panelLabel={t("about this animation")}
      title={title} titleTip={title} foot={actions} footClass="anim-actions" onClose={onClose}>
      <AnimPanel anim={anim} status={status} head={head} facts={facts} />
    </ViewerShell>
  );
}
