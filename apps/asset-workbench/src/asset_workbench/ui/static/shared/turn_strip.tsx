// The quick turn (TODO canvas 2026-11-16 (2), VB): a strip floating on the viewer's picture that
// turns it left or right, flips it left to right or upside down, and crops it, the change shown
// in place (use_turn.ts draws it); once something changed it says what, with undo, *replace this
// one…* and *save as a new asset*, and *open in the editor →* leads to the edit page of one
// picture. `TurnRow` is the row of the five icon buttons, which the edit page's turn row draws
// too.

import type { JSX } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { clamp } from "../lib/format.js";
import { t, w } from "../lib/i18n.js";
import { defineKeys, useKeymap } from "../lib/keymap.js";
import { dragOnWindow } from "../lib/pointer.js";
import { IconButton } from "../ui/icon_button.js";
import { IconCrop, IconFlipAcross, IconFlipDown, IconTurnLeft, IconTurnRight, IconUndo } from "../ui/icons.js";
import { ConfirmDialog } from "./confirm.js";
import { HANDLES, boxStyle, dragged } from "./crop_drag.js";
import type { Grip } from "./crop_drag.js";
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
        <IconButton key={op} icon={Icon} disabled={disabled} label={words()} onClick={() => onTurn(op)} />
      ))}
      {onCrop && <IconButton icon={IconCrop} disabled={disabled} pressed={cropOn}
        label={t("crop")} hint={t("crop: drag a box on the picture")} onClick={onCrop} />}
    </span>
  );
}

const clamp01 = (value: number): number => clamp(value, 0, 1);

type Grab = (event: PointerEvent, grip: Grip) => void;

// A press on the veil, the box or a handle, followed until it is let go: the box as it goes.
function useBoxGrab(veil: { current: HTMLDivElement | null }, box: CropBox | null, onBox: (box: CropBox) => void): Grab {
  return (event, grip) => {
    event.stopPropagation();
    event.preventDefault();
    const rect = veil.current!.getBoundingClientRect(); // the veil is drawn by the time it is pressed
    const at = (e: PointerEvent) => ({ x: clamp01((e.clientX - rect.left) / rect.width), y: clamp01((e.clientY - rect.top) / rect.height) });
    const from = at(event);
    const start = box && grip !== "draw" ? box : { x: from.x, y: from.y, w: 0, h: 0 };
    dragOnWindow((move) => onBox(dragged(start, grip, from, at(move))));
  };
}

// The eight handles of a held box, each resizing the sides its compass point names.
function CropHandles({ onGrab }: { onGrab: Grab }): JSX.Element {
  return <>{HANDLES.map((handle) => <span key={handle} class="crop-handle" data-at={handle} aria-hidden="true"
    onPointerDown={(event) => onGrab(event, handle)}></span>)}</>;
}

// `box`/`onBox` hold the box (the crop dialog's): it has handles, moves when dragged, shows `chip`
// (its size) under it and the dashed `ghosts` beside it. Without them the box is the veil's own and
// *crop* or Enter hands it to `onCrop`, Esc to `onCancel`.
type CropVeilProps = {
  onCrop?: (box: CropBox) => void; onCancel?: () => void;
  box?: CropBox | null; onBox?: (box: CropBox) => void; ghosts?: ReadonlyArray<CropBox>; chip?: string;
};

// A box dragged on the picture, as fractions of it.
export function CropVeil({ onCrop, onCancel, box: held = null, onBox, ghosts = [], chip }: CropVeilProps): JSX.Element {
  const veil = useRef<HTMLDivElement | null>(null);
  const [drawn, setDrawn] = useState<CropBox | null>(null);
  const box = onBox ? held : drawn;
  useKeymap("viewer.crop", {
    cropCancel: () => (onCancel ? (onCancel(), true) : false),
    cropKeep: () => (box && onCrop ? (onCrop(box), true) : false),
  });
  const grab = useBoxGrab(veil, box, onBox || setDrawn);
  return (
    <div class={"crop-veil" + (onBox ? " held" : "")} ref={veil} onPointerDown={(event) => grab(event, "draw")} onClick={(event) => event.stopPropagation()}>
      {ghosts.map((ghost, at) => <span key={at} class="crop-ghost" style={boxStyle(ghost)} aria-hidden="true"></span>)}
      {box && <div class="crop-box" style={boxStyle(box)} onPointerDown={onBox ? (event) => grab(event, "move") : undefined}>
        {onBox ? <CropHandles onGrab={grab} /> : <button type="button" class="btn filled small" onPointerDown={(event) => event.stopPropagation()}
          onClick={() => onCrop && onCrop(box)}>{t("crop")}</button>}
        {chip && <span class="crop-chip">{chip}</span>}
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

type ReplaceAskProps = { label: string; onYes: () => Promise<boolean>; onClose: () => void };

// Whether a changed picture takes the place of the one it was made from (`label`), here and on edit's page.
export function ReplaceAsk({ label, onYes, onClose }: ReplaceAskProps): JSX.Element {
  return (
    <ConfirmDialog title={t("replace {name}?", { name: label })} action={t("replace")} onConfirm={onYes} onClose={onClose}
      body={t("The changed picture takes its place: its tags, its star and whatever uses it (the catalog, a board, a level) show it from now on. The picture it shows now is not lost: it is kept as “{name} · before”, dropped, to restore from dropped.", { name: label })} />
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
      <button type="button" class="btn filled small" disabled={turn.busy || !turn.changed} aria-busy={turn.busy}
        onClick={() => turn.keep("new")}>{t("save as a new asset")}</button>
      {asking && <ReplaceAsk label={target.label} onYes={() => turn.keep("replace")} onClose={() => setAsking(false)} />}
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
