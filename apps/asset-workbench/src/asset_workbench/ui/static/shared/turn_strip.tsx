// The quick turn (TODO canvas 2026-11-16 (2), VB): a strip floating on the viewer's picture that
// turns it left or right, flips it left to right or upside down, and crops it, the change shown
// in place (use_turn.ts draws it); once something changed it says what, with undo, *replace this
// one…* and *save as a new asset*, and *open in the editor →* leads to the edit page of one
// picture. `TurnRow` is the row of the five icon buttons, which the edit page's turn row draws
// too.

import type { JSX } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { t, w } from "../lib/i18n.js";
import { defineKeys, useKeymap } from "../lib/keymap.js";
import { dragOnWindow } from "../lib/pointer.js";
import { IconCrop, IconFlipAcross, IconFlipDown, IconTurnLeft, IconTurnRight, IconUndo } from "../ui/icons.js";
import { ConfirmDialog } from "./confirm.js";
import { stepsText } from "./turn_model.js";
import type { CropBox, TurnOp } from "./turn_model.js";
import type { Turn, TurnTarget } from "./use_turn.js";

type TurnRowProps = { onTurn: (op: TurnOp) => void; onCrop?: (() => void) | null; cropOn?: boolean; disabled?: boolean };

// While a crop is drawn on the viewer's picture, Enter keeps the box and Escape gives it up. Its
// own scope, layered over the viewer's: the viewer's Escape waits until the crop is done.
defineKeys("viewer.crop", {
  cropKeep: { keys: ["enter"], label: w("keep the crop"), fixed: true, when: w("a crop is drawn") },
  cropCancel: { keys: ["escape"], label: w("give up the crop"), fixed: true, when: w("a crop is drawn") },
});

const TURNS: [TurnOp, () => string, typeof IconTurnLeft][] = [
  ["left", () => t("turn left"), IconTurnLeft],
  ["right", () => t("turn right"), IconTurnRight],
  ["flip_x", () => t("flip left to right"), IconFlipAcross],
  ["flip_y", () => t("flip upside down"), IconFlipDown],
];

export function TurnRow({ onTurn, onCrop = null, cropOn = false, disabled = false }: TurnRowProps): JSX.Element {
  return (
    <span class="turn-row" role="group" aria-label={t("turn")}>
      {TURNS.map(([op, words, Icon]) => (
        <button type="button" key={op} class="icon-btn" disabled={disabled} aria-label={words()} title={words()}
          onClick={() => onTurn(op)}><Icon size="md" /></button>
      ))}
      {onCrop && <button type="button" class={"icon-btn" + (cropOn ? " on" : "")} disabled={disabled} aria-pressed={cropOn}
        aria-label={t("crop")} title={t("crop: drag a box on the picture")} onClick={onCrop}><IconCrop size="md" /></button>}
    </span>
  );
}

const clamp01 = (value: number): number => Math.min(1, Math.max(0, value));

// A box dragged on the picture, as fractions of it; Enter or *crop* keeps it, Esc gives up.
export function CropVeil({ onCrop, onCancel }: { onCrop: (box: CropBox) => void; onCancel: () => void }): JSX.Element {
  const veil = useRef<HTMLDivElement | null>(null);
  const [box, setBox] = useState<CropBox | null>(null);
  useKeymap("viewer.crop", {
    cropCancel: () => { onCancel(); return true; },
    cropKeep: () => (box ? (onCrop(box), true) : false),
  });
  const handleDown = (event: PointerEvent) => {
    const rect = veil.current!.getBoundingClientRect();
    const at = (e: PointerEvent) => ({ x: clamp01((e.clientX - rect.left) / rect.width), y: clamp01((e.clientY - rect.top) / rect.height) });
    const start = at(event);
    event.preventDefault();
    dragOnWindow((move) => {
      const now = at(move);
      setBox({ x: Math.min(start.x, now.x), y: Math.min(start.y, now.y), w: Math.abs(now.x - start.x), h: Math.abs(now.y - start.y) });
    });
  };
  const pct = (value: number) => `${value * 100}%`;
  return (
    <div class="crop-veil" ref={veil} onPointerDown={handleDown} onClick={(event) => event.stopPropagation()}>
      {box && <div class="crop-box" style={{ left: pct(box.x), top: pct(box.y), width: pct(box.w), height: pct(box.h) }}>
        <button type="button" class="btn filled small" onPointerDown={(event) => event.stopPropagation()}
          onClick={() => onCrop(box)}>{t("crop")}</button>
      </div>}
    </div>
  );
}

// The picture as the steps leave it, with the crop veil over it while a crop is drawn.
export function TurnPicture({ turn, alt }: { turn: Turn; alt: string }): JSX.Element | null {
  if (!turn.preview) return null;
  return (
    <span class="turn-picture">
      <img class="lbx-img" src={turn.preview.url} alt={alt} />
      {turn.cropping && <CropVeil onCrop={turn.crop} onCancel={() => turn.setCropping(false)} />}
    </span>
  );
}

function ReplaceAsk({ target, onYes, onClose }: { target: TurnTarget; onYes: () => Promise<boolean>; onClose: () => void }): JSX.Element {
  return (
    <ConfirmDialog title={t("replace {name}?", { name: target.label })} action={t("replace")} onConfirm={onYes} onClose={onClose}
      body={t("The changed picture takes its place: its tags, its star and whatever uses it (the catalog, a board, a level) show it from now on. The picture it shows now is not lost: it is kept as “{name} · before”, dropped, to restore from dropped.", { name: target.label })} />
  );
}

// What changed, and the ways to keep it or take it back.
function Changed({ turn, target }: { turn: Turn; target: TurnTarget }): JSX.Element {
  const [asking, setAsking] = useState(false);
  return (
    <>
      <span class="turn-said">{turn.changed ? stepsText(turn.steps) : t("back as it was")}</span>
      <button type="button" class="btn text small" disabled={turn.busy} onClick={turn.undo}><IconUndo size="sm" /> {t("undo")}</button>
      <button type="button" class="btn tonal small" disabled={turn.busy || !turn.changed || !!target.replaceWhy}
        title={target.replaceWhy || ""} onClick={() => setAsking(true)}>{t("replace this one…")}</button>
      <button type="button" class="btn filled small" disabled={turn.busy || !turn.changed}
        onClick={() => turn.keep("new")}>{t("save as a new asset")}</button>
      {asking && <ReplaceAsk target={target} onYes={() => turn.keep("replace")} onClose={() => setAsking(false)} />}
    </>
  );
}

// `extra` (the viewer's before / after switch) stands after the turn row.
export function TurnStrip({ turn, target, extra = null }: { turn: Turn; target: TurnTarget; extra?: Children }): JSX.Element {
  return (
    <div class="turn-strip" onClick={(event) => event.stopPropagation()}>
      <TurnRow onTurn={turn.turn} onCrop={() => turn.setCropping(!turn.cropping)} cropOn={turn.cropping} disabled={turn.busy} />
      {extra}
      {turn.steps.length > 0
        ? <Changed turn={turn} target={target} />
        : target.onEditor && <button type="button" class="btn text small" onClick={target.onEditor}>{t("open in the editor →")}</button>}
    </div>
  );
}
