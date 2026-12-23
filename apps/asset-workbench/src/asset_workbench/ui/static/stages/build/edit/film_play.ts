// The set played in place on edit's canvas (canvas RpGRbqPZ, E1): the filmstrip's Transport runs
// lib/player.ts's loop over every frame, or over the checked when two or more are, at the fps
// chosen, and each tick makes the next frame the one shown. Edit has no onion skin, so none shows.
// Anything that works on a frame stops it on the frame shown: a click or stroke on the canvas
// (viewport.tsx), another tool, a frame picked on the strip or stepped to by a key.

import { useEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { DEFAULT_FPS, usePlayer } from "../../../lib/player.js";
import { remember, remembered } from "../stage_hooks.js";
import { ensureLoaded } from "./store.js";
import type { EditorState } from "./editor_state.js";

export const FILM_FPS = [6, 12, 24] as const;
export type FilmFps = (typeof FILM_FPS)[number];
export type FilmOver = "all" | "checked";

export type FilmPlay = {
  playing: boolean;
  // Where in what plays the frame shown is (0-based), and how many play.
  at: number;
  count: number;
  fps: FilmFps;
  setFps: (fps: FilmFps) => void;
  over: FilmOver;
  setOver: (over: FilmOver) => void;
  canChecked: boolean;
  toggle: () => void;
  step: (by: number) => void;
  stop: () => void;
};

// The frames that play: the checked, in order, when two or more are and they are asked for; else all.
function playOrder(s: EditorState, over: FilmOver): number[] {
  const all = s.frames.map((f) => f.index);
  if (over !== "checked" || s.checked.size < 2) return all;
  return all.filter((index) => s.checked.has(index));
}

// The fps and what plays, the person's in every project.
function useFilmChoices(): { fps: FilmFps; setFps: (fps: FilmFps) => void; over: FilmOver; setOver: (over: FilmOver) => void } {
  const [choice, setChoice] = useState(() => remembered("edit.play", { fps: DEFAULT_FPS as number, over: "all" as string }, { global: true }));
  const pick = (patch: Partial<typeof choice>) => setChoice((was) => {
    const next = { ...was, ...patch };
    remember("edit.play", next, { global: true });
    return next;
  });
  const fps = (FILM_FPS as readonly number[]).includes(choice.fps) ? (choice.fps as FilmFps) : DEFAULT_FPS;
  const over: FilmOver = choice.over === "checked" ? "checked" : "all";
  return { fps, setFps: (to) => pick({ fps: to }), over, setOver: (to) => pick({ over: to }) };
}

export function useFilmPlay(s: EditorState): FilmPlay {
  const choices = useFilmChoices();
  const order = playOrder(s, choices.over);
  const player = usePlayer(order.length, () => 1000 / choices.fps, { playing: false });
  const shown = useRef(-1); // the frame the player last showed, to tell its own steps from the page's
  const stop = () => player.setPlaying(false);
  const play = () => {
    const from = Math.max(0, order.indexOf(s.active));
    order.forEach((index) => { ensureLoaded(s.folder, index).catch(() => undefined); });
    shown.current = order[from] ?? -1;
    player.setAt(from);
    player.setPlaying(true);
  };
  useEffect(() => {
    if (!player.playing && shown.current < 0) return;
    const index = order[player.at];
    if (index === undefined || index === s.active) return;
    shown.current = index;
    s.setActive(index);
  }, [player.at, player.playing]);
  // A frame picked, a key's step or another tool: the play stops on the frame shown.
  useEffect(() => { if (player.playing && s.active !== shown.current && shown.current >= 0) stop(); }, [s.active]);
  useEffect(() => { if (player.playing) stop(); }, [s.settings.tool]);
  useEffect(() => { if (!player.playing) shown.current = -1; }, [player.playing]);
  const step = (by: number) => {
    player.setAt(Math.max(0, order.indexOf(s.active)));
    shown.current = s.active;
    player.step(by);
  };
  return {
    ...choices, playing: player.playing, at: Math.max(0, order.indexOf(s.active)), count: order.length,
    canChecked: s.checked.size >= 2, toggle: () => (player.playing ? stop() : play()), step, stop,
  };
}
