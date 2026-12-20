// Playing a track. The waveform is drawn by the page in the theme's colours from the track's
// peaks (track_audio.ts reads them): the part heard in the accent, the rest in a quiet grey.
//
// `TrackTile` is a track's tile in the gallery: its waveform, its length, sung or instrumental,
// a play button on hover and, while it plays, the part heard lit and a bar along its foot.
// `TrackStage` is the viewer's: the player (waveform as the seek bar, play, time, loop, speed,
// volume) and, for a sung track, the song under it (caption, sections, lyrics), the two in one
// 720 reading width, centred (TODO canvas 2026-12-19, t12b).
// One thing is heard at a time, page-wide (lib/now_playing.ts): a track started pauses any other
// track or clip with its sound on. Loop and speed are remembered; the volume and mute are every
// player's (lib/sound.ts).

import type { JSX } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { copyText } from "../lib/download.js";
import { playText } from "../lib/format.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { defineKnobs, knob } from "../lib/knobs.js";
import { IconCopy, IconPause, IconPlay, IconRepeat } from "../ui/icons.js";
import { VolumeControl } from "../ui/volume.js";
import { blocksOf, isSung, sectionsOf, sungLines } from "./song.js";
import { usePlayerKeys } from "./player_keys.js";
import { along } from "./clip_player.js";
import { useAudio, usePeaks, useTrackToggle } from "./track_audio.js";
import type { Audio, AudioState } from "./track_audio.js";
import { t, tn } from "../lib/i18n.js";

export { toggleTrack } from "./track_audio.js";

// A track's own keys, in the players scope: the waveform's arrows seek (its own, fixed).
defineKeys("players", {
  seek: { keys: ["arrowleft", "arrowright"], label: t("seek"), fixed: true },
});
defineKnobs("players", {
  seek: { default: 5, label: t("seek"), hint: t("how far the arrows move a track"), kind: "number", min: 1, max: 60, step: 1, unit: "s" },
});

// The render a track is: its caption and lyrics.
export type TrackItem = { prompt?: string; lyrics?: string };

type BarsProps = { peaks: number[] | null | undefined; bars: number; done?: number; isLit?: boolean };

// The bars, mirrored about the middle; those before `done` (0 to 1) are the part heard.
function Bars({ peaks, bars, done = 0, isLit = false }: BarsProps): JSX.Element {
  const values = peaks && peaks.length ? peaks : Array.from({ length: bars }, () => 0.04);
  const count = values.length;
  return (
    <svg class={"wave-bars" + (isLit ? " lit" : "")} viewBox={`0 0 ${count} 100`} preserveAspectRatio="none" aria-hidden="true">
      {values.map((value, at) => {
        const height = Math.max(2, value * 92);
        return <rect key={at} class={(at + 0.5) / count <= done ? "played" : ""} x={at + 0.18} width="0.64" y={50 - height / 2} height={height} rx="0.3" />;
      })}
    </svg>
  );
}

const stop = (event: Event) => event.stopPropagation();

type TilePlayProps = { label: string; state: AudioState; isHeard: boolean; onToggle: () => void };

type SmallPlayProps = { label: string; isPlaying: boolean; onToggle: () => void };

// The small play / pause of a track that has been heard: a tile's pill and a track line.
function SmallPlay({ label, isPlaying, onToggle }: SmallPlayProps): JSX.Element {
  return <button type="button" class="track-btn small" aria-label={isPlaying ? t("pause {name}", { name: label }) : t("play {name}", { name: label })}
    onClick={onToggle}>{isPlaying ? <IconPause size="xs" /> : <IconPlay size="xs" />}</button>;
}

// While a tile's track has been heard: a small pill with play and the time, and a bar along the
// foot; before, one big play button.
function TilePlay({ label, state, isHeard, onToggle }: TilePlayProps): JSX.Element {
  const done = state.length > 0 ? state.at / state.length : 0;
  if (!isHeard) {
    return (
      <button type="button" class="track-btn big" aria-label={t("play {name}", { name: label })} title={t("play here (p)")}
        onClick={(event) => { stop(event); onToggle(); }} onDblClick={stop}><IconPlay size="xl" /></button>
    );
  }
  return (
    <>
      <span class="track-pill" onClick={stop} onDblClick={stop}>
        <SmallPlay label={label} isPlaying={state.isPlaying} onToggle={onToggle} />
        <span class="track-time">{playText(state.at)}</span>
      </span>
      <span class="track-foot"><span style={`width: ${done * 100}%`}></span></span>
    </>
  );
}

type TrackTileProps = { id: string; src: string; lyrics?: string; label: string };

// A track's tile in the gallery. Its buttons stop the click there, so playing a track neither
// selects nor opens its tile; while it plays, clicking the waveform seeks.
export function TrackTile({ id, src, lyrics, label }: TrackTileProps): JSX.Element {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audio = useAudio(audioRef);
  const found = usePeaks(src, 48);
  const { state } = audio;
  const isHeard = state.at > 0 || state.isPlaying;
  const done = isHeard && state.length > 0 ? state.at / state.length : 0;
  const length = state.length > 0 ? state.length : found && found.seconds;
  useTrackToggle(id, audio.toggle);
  const hasSong = isSung(lyrics);
  return (
    <div class={"track-tile" + (state.isPlaying ? " on" : "") + (isHeard ? " heard" : "")}>
      <audio ref={audioRef} src={src} preload="none"></audio>
      <div class="track-tile-wave" onClick={isHeard ? (event) => { stop(event); audio.seekTo(along(event)); } : undefined}>
        <Bars peaks={found && found.peaks} bars={48} done={done} isLit={isHeard} />
      </div>
      <span class="track-len">{playText(length)}</span>
      <span class="track-sung" title={hasSong ? tn(sungLines(lyrics), "{n} line sung", "{n} lines sung") : t("nothing sung")}>{hasSong ? t("sung") : t("instrumental")}</span>
      <TilePlay label={label} state={state} isHeard={isHeard} onToggle={audio.toggle} />
    </div>
  );
}

type SeekWaveProps = { audio: Audio; peaks: number[] | null | undefined };

// The waveform as the seek bar: a press or a drag seeks, the arrows nudge, a hover says when.
function SeekWave({ audio, peaks }: SeekWaveProps): JSX.Element {
  const { state } = audio;
  const done = state.length > 0 ? state.at / state.length : 0;
  const [hover, setHover] = useState<number | null>(null);
  const handleKey = (event: KeyboardEvent) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    event.stopPropagation();
    audio.nudge((event.key === "ArrowLeft" ? -1 : 1) * knob<number>("players", "seek"));
  };
  return (
    <div class="track-wave" role="slider" tabindex={0} aria-label={t("position in the track")}
      aria-valuemin={0} aria-valuemax={Math.round(state.length) || 0} aria-valuenow={Math.round(state.at)}
      aria-valuetext={t("{at} of {length}", { at: playText(state.at), length: playText(state.length) })}
      onPointerDown={(event) => { event.currentTarget.setPointerCapture(event.pointerId); audio.seekTo(along(event)); }}
      onPointerMove={(event) => { setHover(along(event)); if (event.buttons & 1) audio.seekTo(along(event)); }}
      onPointerLeave={() => setHover(null)} onKeyDown={handleKey}>
      <Bars peaks={peaks} bars={200} done={done} isLit={true} />
      <span class="track-head" style={`left: ${done * 100}%`}></span>
      {hover != null && state.length > 0 && <span class="track-hover" style={`left: ${hover * 100}%`}>
        <span>{playText(hover * state.length)}</span></span>}
    </div>
  );
}

type TrackControlsProps = { audio: Audio; seconds: number | null | undefined };

// Play, the time, loop, speed and the volume.
function TrackControls({ audio, seconds }: TrackControlsProps): JSX.Element {
  const { state, loop, setLoop, muted, setMuted, volume, setVolume } = audio;
  return (
    <div class="track-controls">
      <button type="button" class="track-btn big" aria-label={state.isPlaying ? t("pause") : t("play")} title={state.isPlaying ? t("pause") : t("play")}
        onClick={audio.toggle}>{state.isPlaying ? <IconPause size="lg" /> : <IconPlay size="lg" />}</button>
      <span class="track-time">{playText(state.at)} / {playText(state.length > 0 ? state.length : seconds)}</span>
      <span class="grow"></span>
      <button type="button" class={"icon-btn" + (loop ? " on" : "")} aria-pressed={loop} aria-label={t("loop")}
        title={t("loop")} onClick={() => setLoop(!loop)}><IconRepeat size="md" /></button>
      <button type="button" class="btn text small track-speed" title={t("playback speed")} onClick={audio.nextSpeed}>{audio.speed}×</button>
      <VolumeControl volume={volume} muted={muted} onVolume={setVolume} onMuted={setMuted} />
    </div>
  );
}

function SongAbout({ item }: { item: TrackItem }): JSX.Element {
  return (
    <div class="track-song-about">
      <div class="track-song-head"><span class="lbx-label">{t("caption")}</span>
        {item.prompt && <button type="button" class="btn text small" onClick={() => copyText(item.prompt || "")}><IconCopy size="sm" /> {t("copy")}</button>}</div>
      <p class="track-caption">{item.prompt || t("not recorded")}</p>
      {isSung(item.lyrics)
        ? <div class="song-line">
          {sectionsOf(item.lyrics).map((section: string, at: number) => <span class="song-sec" key={at}>{section}</span>)}
          <span class="hint">{tn(sungLines(item.lyrics), "{n} line sung", "{n} lines sung")}</span></div>
        : <p class="track-instrumental">{t("instrumental: nothing is sung")}</p>}
    </div>
  );
}

function SongLyrics({ lyrics }: { lyrics: string }): JSX.Element {
  return (
    <div class="track-lyrics">
      <div class="track-song-head"><span class="lbx-label">{t("lyrics")}</span>
        <button type="button" class="btn text small" onClick={() => copyText(lyrics)}><IconCopy size="sm" /> {t("copy")}</button></div>
      <div class="track-lyrics-text">
        {blocksOf(lyrics).map((block, at) => (
          <div class="track-block" key={at}>
            {block.tag && <span class="track-tag">[{block.tag}]</span>}
            {block.lines.map((line: string, lineAt: number) => <span key={lineAt}>{line}</span>)}
          </div>
        ))}
      </div>
    </div>
  );
}

type TrackStageProps = { item: TrackItem; src: string; song?: boolean };

// The viewer's player and, for a sung track, the song under it.
export function TrackStage({ item, src, song = true }: TrackStageProps): JSX.Element {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audio = useAudio(audioRef);
  const found = usePeaks(src, 200);
  usePlayerKeys(handle("players", {
    play: (event: KeyboardEvent) => { event.preventDefault(); audio.toggle(); },
    loop: () => audio.setLoop(!audio.loop),
  }));
  return (
    <div class="track-stage" onClick={(event) => event.stopPropagation()}>
      <section class="track-player" aria-label={t("track player")}>
        <audio ref={audioRef} src={src} preload="metadata" aria-label={item.prompt || t("an audio track")}></audio>
        <SeekWave audio={audio} peaks={found && found.peaks} />
        <TrackControls audio={audio} seconds={found && found.seconds} />
      </section>
      {song && <section class="track-song" aria-label={t("the song")}>
        <SongAbout item={item} />
        {isSung(item.lyrics) && <SongLyrics lyrics={item.lyrics || ""} />}
      </section>}
    </div>
  );
}

type TrackLineProps = { id: string; src: string; label: string };

// A track at row size (a character's sounds): play, its waveform with the part heard lit, its
// length. The same parts as a tile, in a line.
export function TrackLine({ id, src, label }: TrackLineProps): JSX.Element {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audio = useAudio(audioRef);
  const found = usePeaks(src, 24);
  const { state } = audio;
  const isHeard = state.at > 0 || state.isPlaying;
  const length = state.length > 0 ? state.length : found && found.seconds;
  useTrackToggle(id, audio.toggle);
  return (
    <span class={"track-line" + (state.isPlaying ? " on" : "")}>
      <audio ref={audioRef} src={src} preload="none"></audio>
      <SmallPlay label={label} isPlaying={state.isPlaying} onToggle={audio.toggle} />
      <span class="track-line-wave"><Bars peaks={found && found.peaks} bars={24} done={isHeard && state.length > 0 ? state.at / state.length : 0} isLit={isHeard} /></span>
      <span class="track-line-len">{playText(length)}</span>
    </span>
  );
}

type TrackWaveProps = { src: string; className?: string; title?: string };

// A track where only its picture is wanted (a strip of takes, a picker's tile, a render list's
// square): its waveform in the theme's colours, still; nothing plays.
export function TrackWave({ src, className = "", title }: TrackWaveProps): JSX.Element {
  const found = usePeaks(src, 32);
  return (
    <span class={"thumb-wave" + (className ? " " + className : "")} title={title} aria-hidden="true">
      <Bars peaks={found && found.peaks} bars={32} /></span>
  );
}

// A track anywhere else a render is shown at size (compare, assign): the player alone.
export function TrackPlayer({ src, label }: { src: string; label: string }): JSX.Element {
  return <TrackStage item={{ prompt: label }} src={src} song={false} />;
}
