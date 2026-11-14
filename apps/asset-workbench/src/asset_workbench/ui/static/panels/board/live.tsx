// What is live on a board: things that point at what lives elsewhere and draw it as it is now
// (board prototyping canvas 2026-11-13, M1). The first is a picture that moves: a library
// animation file, or a sheet playing one of its animations (model.ts, isMoving).
//
// Everything live on a board plays on one clock (`board.play`), so a board full of sprites stays in
// step, and the head's *animate* switch (LiveSwitch) stops and starts them all; off, each shows its
// first frame. The switch is remembered for every game (`board.animate`), and starts off for a
// person who asked their system for less motion. A thing plays only while it is in the window and
// big enough to see moving, so dozens on a board cost what the few in view do.
//
//   const live = useBoardLive(hasLive, onOpenSet);      // the editor's (board_state.ts)
//   <LiveProvider value={live}>…</LiveProvider>         // round the editor (board.tsx)
//   <MovingPicture item={item} zoom={zoom} />           // a picture's body (kind_parts.tsx)
//   <MovingBar item={item} ctx={ctx} />                 // its bar

import type { JSX } from "preact";
import { createContext } from "../../vendor/preact.module.js";
import { useContext, useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { usePref } from "../../lib/prefs.js";
import { t, tn } from "../../lib/i18n.js";
import { Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { Sprite, sheetAnimUrl, usePlayback } from "../../shared/anim_play.js";
import type { Clock } from "../../shared/anim_play.js";
import { pictureUrl } from "./model.js";
import type { PictureItem } from "./model.js";
import type { KindContext } from "./kinds.js";

// What a library entry plays, as the server reads it from the entry and its atlas.
export type Played = Answer<"getCatalogPlayed">;
// The frame set a sheet or an animation was saved from, and the step to open it on.
export type OpenSet = (madeOn: NonNullable<Played["made_on"]>, step: string) => void;

export type BoardLive = {
  clock: Clock;
  isPlaying: boolean;
  setPlaying: (isOn: boolean) => void;
  hasLive: boolean;
  onOpenSet: OpenSet | null;
};

const LiveContext = createContext<BoardLive | null>(null);
export const LiveProvider = LiveContext.Provider;
export const useLive = (): BoardLive | null => useContext(LiveContext);

// Under this many screen px on its long side a picture is too small to see moving.
const SMALLEST_PLAYED = 24;

const wantsLessMotion = (): boolean =>
  typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

// What each entry plays, asked once per visit to a board: a body and its bar ask for the same one.
const asked = new Map<string, Promise<Played>>();
function playedOf(ref: string, anim: string | undefined): Promise<Played> {
  const key = `${ref}\n${anim ?? ""}`;
  let asking = asked.get(key);
  if (!asking) {
    asking = api.catalog.animations.played(ref, anim);
    asked.set(key, asking);
    asking.catch(() => asked.delete(key));
  }
  return asking;
}

// The board's clock and its switch. `hasLive`: the board holds something that plays; without
// one the clock stands still. A board opened is asked afresh what its things play.
export function useBoardLive(hasLive: boolean, onOpenSet: OpenSet | null = null): BoardLive {
  useState(() => asked.clear());
  const playback = usePlayback("board.play");
  const [isPlaying, setPlaying] = usePref<boolean>("board.animate", !wantsLessMotion(),
    { valid: (value) => typeof value === "boolean", scope: "global" });
  useEffect(() => { playback.setPlaying(isPlaying && hasLive); }, [isPlaying, hasLive]);
  return { clock: playback.clock, isPlaying, setPlaying, hasLive, onOpenSet };
}

// The head's switch: everything live on the board plays, or stands on its first frame. Drawn
// only while the board holds something that plays.
export function LiveSwitch({ live }: { live: BoardLive }): JSX.Element | null {
  if (!live.hasLive) return null;
  return <Switch label={t("animate")} title={t("play the animations on this board; off, each shows its first frame")}
    checked={live.isPlaying} onChange={(e) => live.setPlaying((e.currentTarget as HTMLInputElement).checked)} />;
}

// What a moving picture plays: undefined while it is asked, null when it cannot be read.
export function usePlayed(item: PictureItem): Played | null | undefined {
  const { ref, anim } = item.source;
  const [played, setPlayed] = useState<Played | null | undefined>(undefined);
  useEffect(() => {
    let isCurrent = true;
    playedOf(ref, anim).then((answer) => { if (isCurrent) setPlayed(answer); }).catch(() => { if (isCurrent) setPlayed(null); });
    return () => { isCurrent = false; };
  }, [ref, anim]);
  return played;
}

// Whether the element is in the window (what clips it counted), watched as the board is panned.
export function useSeen(elementRef: { current: HTMLElement | null }): boolean {
  const [isSeen, setSeen] = useState(false);
  useEffect(() => {
    const element = elementRef.current;
    if (!element || typeof IntersectionObserver === "undefined") { setSeen(true); return undefined; }
    const watch = new IntersectionObserver((entries) => setSeen(entries[entries.length - 1].isIntersecting));
    watch.observe(element);
    return () => watch.disconnect();
  }, []);
  return isSeen;
}

// The picture as a still: its thumbnail, as a picture that does not move is drawn.
function Still({ item }: { item: PictureItem }): JSX.Element {
  return <img class="px" src={pictureUrl(item, 400)} alt={item.name || t("picture")} draggable={false} />;
}

// A sheet's animation, cut from the sheet as the server says; a still while that is asked, or
// when the entry turns out to play nothing.
function SheetSprite({ item, clock, index }: { item: PictureItem; clock: Clock | null; index: number | null }): JSX.Element {
  const played = usePlayed(item);
  if (!played?.draw) return <Still item={item} />;
  return <Sprite url={sheetAnimUrl(played.draw)} clock={clock} index={index} alt={item.name || t("sheet")} />;
}

// A picture that moves, in its frame: playing on the board's clock while the switch is on and it
// is in the window and big enough; its first frame while the switch is off. Nothing is read
// before it has been seen once.
export function MovingPicture({ item, zoom }: { item: PictureItem; zoom: number }): JSX.Element {
  const live = useLive();
  const holderRef = useRef<HTMLSpanElement | null>(null);
  const isSeen = useSeen(holderRef);
  const isShown = isSeen && Math.max(item.w, item.h) * zoom >= SMALLEST_PLAYED;
  const [wasShown, setWasShown] = useState(false);
  useEffect(() => { if (isShown) setWasShown(true); }, [isShown]);
  const isPlaying = !!live?.isPlaying;
  const clock = live && isPlaying && isShown ? live.clock : null;
  const index = isPlaying ? null : 0;
  return (
    <span class={"bd-live" + (clock ? " playing" : "")} ref={holderRef}>
      {!wasShown ? <Still item={item} />
        : item.source.media === "sheet" ? <SheetSprite item={item} clock={clock} index={index} />
          : <Sprite url={api.library.imageUrl(item.source.ref)} clock={clock} index={index} alt={item.name || t("animation")} />}
    </span>
  );
}

// What a moving picture is, in a word and its frames: "animation · 8 frames", "sheet · 4 frames".
function whatItIs(item: PictureItem, played: Played | null | undefined): string {
  const word = item.source.media === "sheet" ? t("sheet") : t("animation");
  return played?.frames ? `${word} · ${tn(played.frames, "{n} frame", "{n} frames")}` : word;
}

// Which of the sheet's animations the picture shows; choosing one is one step of undo.
function AnimationChoice({ item, played, ctx }: { item: PictureItem; played: Played; ctx: KindContext }): JSX.Element | null {
  if (!played.animations.length) return null;
  return <SelectBox label={t("which of the sheet's animations it shows")} value={played.animation ?? ""}
    options={played.animations.map((one) => ({ value: one.name, label: one.name, detail: tn(one.count, "{n} frame", "{n} frames") }))}
    onChange={(e) => ctx.patch({ source: { ...item.source, anim: e.currentTarget.value } })} />;
}

// A moving picture's bar: what it is, its name, a sheet's animation, its colours, and the way to
// where it is changed (the set it was saved from, on the sheet's step).
export function MovingBar({ item, ctx }: { item: PictureItem; ctx: KindContext }): JSX.Element {
  const live = useLive();
  const played = usePlayed(item);
  const madeOn = played?.made_on;
  const onOpenSet = live?.onOpenSet;
  const isSheet = item.source.media === "sheet";
  return (
    <>
      <span class="hint">{whatItIs(item, played)}</span>{ctx.nameField}
      {isSheet && played && <AnimationChoice item={item} played={played} ctx={ctx} />}
      <button type="button" class="btn tonal small" onClick={ctx.coloursFrom}>{t("its colours")}</button>
      {madeOn && onOpenSet && <button type="button" class="btn text small" title={t("open the frame set it was saved from, where it is changed")}
        onClick={() => onOpenSet(madeOn, "animate")}>{isSheet ? t("open on its sheet →") : t("open in animate →")}</button>}
    </>
  );
}
