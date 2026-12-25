// Play mode: a character run through the level in the page. It starts on the spawn marker, runs
// (arrows or A / D), jumps (space, up or W) and attacks (X); the camera follows, so the parallax
// moves as it will in the game. Each state plays the character's slot for it -- idle, run (or walk),
// jump, attack -- and a missing one falls back to idle, which the findings say. Nothing is saved.
// The rules are play_model.ts.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { useLatest } from "../../lib/hooks.js";
import { defineKeys, useKeymap } from "../../lib/keymap.js";
import { checkedOf, Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { Knob, NumberField } from "../../ui/fields.js";
import { ATTACK_MS, startBody, stepBody, worldOf } from "./play_model.js";
import type { Body, Finding, PlayFrame } from "./play_model.js";
import { InspectHead, rangedNumber } from "./inspect_parts.js";
import type { Level, Range, Slot } from "./model.js";
import { t, tn, tc } from "../../lib/i18n.js";

// Play mode's keys (lib/keymap.js), held while the game runs.
defineKeys("level.play", {
  runLeft: { keys: ["arrowleft", "a"], label: t("run left") },
  runRight: { keys: ["arrowright", "d"], label: t("run right") },
  jump: { keys: ["arrowup", "w", "space"], label: t("jump") },
  attack: { keys: ["x"], label: t("attack") },
  exit: { keys: ["escape"], label: t("back to edit"), fixed: true },
});

// How the character plays: its speed and jump, and whether its box shows and time runs slow.
export type PlaySettings = { run: number; jump: number; boxes: boolean; slow: boolean };

// How fast it may run (px a second) and how high it may jump (tiles).
const RUN_SPEED: Range = [10, 2000];
const JUMP_TILES: Range = [0.5, 20];

// A key in a field that takes text is the field's; a switch or a button just clicked keeps the game's keys.
const inText = (event: KeyboardEvent): boolean => {
  const el = event.target as HTMLInputElement | null; // a key comes from an element
  return !!el && (el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable ||
    (el.tagName === "INPUT" && !["checkbox", "radio", "button"].includes(el.type)));
};

// The keys held (the level.play scope of lib/keymap.js), by action, until let go.
function useHeldKeys(isOn: boolean, body: { current: Body | null }, onExit: () => void): { current: Set<string> } {
  const held = useRef(new Set<string>());
  const press = (id: string) => (event: KeyboardEvent): boolean => {
    if (inText(event)) return false;
    event.preventDefault();
    if (id === "attack" && body.current && !held.current.has("attack")) body.current.attack = ATTACK_MS;
    held.current.add(id);
    return true;
  };
  useKeymap("level.play", {
    runLeft: press("runLeft"),
    runRight: press("runRight"),
    jump: press("jump"),
    attack: press("attack"),
    exit: (event) => { if (inText(event)) return false; onExit(); },
  }, {
    active: isOn,
    typing: true,
    onUp: (event, key, id) => { if (id) held.current.delete(id); },
  });
  return held;
}

type UsePlayOptions = { isOn: boolean; level: Level | null; run: number; jump: number; isSlow: boolean; onExit: () => void };

// The game: runs while `isOn`, answers the body ({x, y, facing, state, ms}) and the camera. Esc calls `onExit`.
export function usePlay({ isOn, level, run, jump, isSlow, onExit }: UsePlayOptions): PlayFrame | null {
  const [frame, setFrame] = useState<PlayFrame | null>(null);
  const body = useRef<Body | null>(null);
  const held = useHeldKeys(isOn, body, onExit);
  // Read at each step, so a setting changed while playing leaves the body where it is.
  const settings = useLatest({ run, jump, isSlow });
  useEffect(() => {
    if (!isOn || !level) { setFrame(null); return undefined; }
    const playing = startBody(level);
    body.current = playing;
    const world = worldOf(level);
    let last = performance.now();
    let raf = 0;
    const step = (now: number): void => {
      const playingAt = settings.current;
      const dt = Math.min(0.05, (now - last) / 1000) * (playingAt.isSlow ? 0.25 : 1);
      last = now;
      setFrame(stepBody(world, playing, held.current, dt, playingAt));
      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => { cancelAnimationFrame(raf); held.current.clear(); };
  }, [isOn, level]);
  return frame;
}

type PlayPanelProps = {
  owners: Map<string, Slot[]>; owner: string; onOwner: (owner: string) => void;
  settings: PlaySettings; onSettings: (patch: Partial<PlaySettings>) => void; found: Finding[]; frame: PlayFrame | null;
};

// How fast and how high, each passed up only when it is in range.
function PlayNumbers({ settings, onSettings }: Pick<PlayPanelProps, "settings" | "onSettings">): JSX.Element {
  return (
    <>
      <NumberField label={t("run")} unit="px/s" min={RUN_SPEED[0]} max={RUN_SPEED[1]} step={10} value={String(settings.run)}
        onInput={rangedNumber(RUN_SPEED, (run) => onSettings({ run }))} />
      <NumberField label={t("jump")} unit={tc("level", "tiles")} min={JUMP_TILES[0]} max={JUMP_TILES[1]} step={0.5} value={String(settings.jump)}
        onInput={rangedNumber(JUMP_TILES, (jump) => onSettings({ jump }))} />
    </>
  );
}

// The right column in play mode: who plays, how fast, and what playing found.
export function PlayPanel({ owners, owner, onOwner, settings, onSettings, found, frame }: PlayPanelProps): JSX.Element {
  return (
    <div class="lv-inspect">
      <InspectHead name={tc("level", "play")} hint={t("a try in the page; nothing is saved")} />
      <Knob label={t("as")}>
        <SelectBox label={t("play as")} value={owner || ""} placeholder={t("choose who plays…")}
          options={[...owners.keys()].map((name) => ({ value: name, label: name, detail: tn((owners.get(name) ?? []).length, "{n} slot", "{n} slots") }))}
          onChange={(e) => onOwner(e.currentTarget.value)} /></Knob>
      {owners.size === 0 && <EmptyState inline needs title={t("needs a character with a sheet")}
        action={<GoTo href="#/catalog">{t("catalog")}</GoTo>}>{t("A pack or animate save of a slot's frame set gives it one.")}</EmptyState>}
      <PlayNumbers settings={settings} onSettings={onSettings} />
      <Switch label={t("boxes")} checked={settings.boxes} onChange={(e) => onSettings({ boxes: checkedOf(e) })} />
      <Switch label={t("slow ×0.25")} checked={settings.slow} onChange={(e) => onSettings({ slow: checkedOf(e) })} />
      {frame && <p class="hint mono" role="status">{frame.state} · {frame.x}, {frame.y}</p>}
      <span class="cap">{t("what playing found")}</span>
      {found.length === 0
        ? <p class="hint">{t("Choose who plays.")}</p>
        : found.map((finding, i) => <div key={i} class={"lv-finding " + finding.tone}><b>{finding.title}</b><span class="hint">{finding.text}</span></div>)}
    </div>
  );
}
