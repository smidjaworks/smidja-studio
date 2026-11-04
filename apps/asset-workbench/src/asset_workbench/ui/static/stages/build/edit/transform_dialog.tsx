// "Turn by…" and "on every frame…" (canvas 2026-10-30, 11B): the frame's and the filmstrip's menus
// ask here what a transform is and how it lands, in the shared dialog shell. Enter applies.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { t, tn } from "../../../lib/i18n.js";
import { Dialog, DialogHeader } from "../../../ui/dialog.js";
import { number, NumberField } from "../../../ui/fields.js";
import { SPECS, turnBy } from "./model/transform.js";
import type { Edges, Spec } from "./model/transform.js";
import { Segmented } from "../../../ui/toggles.js";

type What = "turn" | "flipX" | "flipY";
type TurnKnobs = { edges: Edges; pixels: string };

type TurnDialogProps = {
  count: number;
  choose?: boolean;
  edges: Edges;
  pixels: string;
  onApply: (spec: Spec, knobs: TurnKnobs) => void;
  onClose: () => void;
};

// A turn is ready with an angle that turns: within a whole turn either way, not a whole turn.
const isTurnReady = (angle: number | null): boolean => angle !== null && angle >= -360 && angle <= 360 && angle % 360 !== 0;

type TurnKnobRowsProps = {
  text: string; setText: (text: string) => void; edge: Edges; setEdge: (edge: Edges) => void; pixel: string; setPixel: (pixel: string) => void;
};

// The angle, edges and pixels rows of a turn.
function TurnKnobRows({ text, setText, edge, setEdge, pixel, setPixel }: TurnKnobRowsProps): JSX.Element {
  return (
    <>
      <NumberField label={t("angle, clockwise")} value={text} min="-360" max="360" step="1" unit="°"
        onInput={(e) => setText(e.currentTarget.value)} />
      <div class="knob"><span class="knob-label">{t("edges")}</span>
        <Segmented label={t("edges")} value={edge} onChange={setEdge} options={[["grow", t("grow canvas")], ["crop", t("crop")]]} /></div>
      <div class="knob"><span class="knob-label">{t("pixels")}</span>
        <Segmented label={t("pixels")} value={pixel} onChange={setPixel} options={[["nearest", t("nearest")], ["smooth", t("smooth")]]} /></div>
      {edge === "grow" && <span class="hint">{t("a frame that grows grows every frame of the set with it, so they stay one size")}</span>}
    </>
  );
}

// `count` is how many frames it lands on; `choose` asks which transform as well as the angle (on every
// frame); `edges` and `pixels` start as the tool's. `onApply(spec, {edges, pixels})`.
export function TurnDialog({ count, choose = false, edges, pixels, onApply, onClose }: TurnDialogProps): JSX.Element {
  const [what, setWhat] = useState<What>("turn");
  const [text, setText] = useState("90");
  const [edge, setEdge] = useState<Edges>(edges);
  const [pixel, setPixel] = useState(pixels);
  const angle = number(text);
  const isTurning = what === "turn";
  const isReady = !isTurning || isTurnReady(angle);
  const title = choose ? t("transform every frame") : t("turn by…");
  const go = () => {
    if (!isReady) return;
    onApply(what === "turn" ? turnBy(angle) : SPECS[what], { edges: edge, pixels: pixel });
    onClose();
  };
  const handleKeyDown = (e: KeyboardEvent) => {
    if (e.key === "Enter" && (e.target as HTMLElement).tagName === "INPUT") { e.preventDefault(); go(); } // a key event's target is an element
  };
  return (
    <Dialog label={title} className="turn-dialog" onClose={onClose}>
      <DialogHeader title={title} step={tn(count, "{n} frame", "{n} frames")} onClose={onClose} />
      <div class="dialog-body" onKeyDown={handleKeyDown}>
        {choose && <Segmented label={t("what")} value={what} onChange={setWhat}
          options={[["flipX", t("flip across")], ["flipY", t("flip down")], ["turn", t("turn")]]} />}
        {isTurning && <TurnKnobRows text={text} setText={setText} edge={edge} setEdge={setEdge} pixel={pixel} setPixel={setPixel} />}
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!isReady} onClick={go}>{isTurning ? t("turn") : t("flip")}</button>
      </div>
    </Dialog>
  );
}
