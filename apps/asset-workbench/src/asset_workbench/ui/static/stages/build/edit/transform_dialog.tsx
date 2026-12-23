// "Turn by…" and "on every frame…" (canvas 2026-10-30, 11B): the frame's and the filmstrip's menus
// ask here what a transform is and how it lands: a form of rows. Enter applies.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { t, tn } from "../../../lib/i18n.js";
import { Dialog, DialogHeader } from "../../../ui/dialog.js";
import { number, NumberField } from "../../../ui/fields.js";
import { DialogFoot } from "../../../ui/dialog_foot.js";
import { FormRow, FormRows } from "../../../ui/form_rows.js";
import { SPECS, turnBy, MAX_ANGLE } from "./model/transform.js";
import type { Edges, Spec } from "./model/transform.js";
import { inWords } from "./anchors.js";
import { EDGES, TURN_PIXELS } from "./transforming.js";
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
const isTurnReady = (angle: number | null): boolean => angle !== null && Math.abs(angle) <= MAX_ANGLE && angle % MAX_ANGLE !== 0;

type TurnKnobRowsProps = {
  text: string; setText: (text: string) => void; edge: Edges; setEdge: (edge: Edges) => void; pixel: string; setPixel: (pixel: string) => void;
};

// The angle, edges and pixels rows of a turn.
function TurnKnobRows({ text, setText, edge, setEdge, pixel, setPixel }: TurnKnobRowsProps): JSX.Element {
  return (
    <>
      <FormRow label={t("angle, clockwise")} narrow>
        <span class="set-knob"><NumberField label={t("angle, clockwise")} value={text} min={-MAX_ANGLE} max={MAX_ANGLE} step="1" unit="°"
          onInput={(e) => setText(e.currentTarget.value)} /></span></FormRow>
      <FormRow label={t("edges")} hint={edge === "grow" ? t("a frame that grows grows every frame of the set with it, so they stay one size") : null}>
        <Segmented label={t("edges")} value={edge} onChange={setEdge} options={inWords(EDGES)} /></FormRow>
      <FormRow label={t("pixels")}>
        <Segmented label={t("pixels")} value={pixel} onChange={setPixel} options={inWords(TURN_PIXELS)} /></FormRow>
    </>
  );
}

// `count` is how many frames it lands on; `choose` asks which transform as well as the angle (on every
// frame); `edges` and `pixels` start as the tool's. `onApply(spec, {edges, pixels})`. Enter applies
// (the dialog presses the foot's yes).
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
  return (
    <Dialog label={title} size="rows" onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <FormRows>
        {choose && <FormRow label={t("what")}><Segmented label={t("what")} value={what} onChange={setWhat}
          options={[["flipX", t("flip across")], ["flipY", t("flip down")], ["turn", t("turn")]]} /></FormRow>}
        {isTurning && <TurnKnobRows text={text} setText={setText} edge={edge} setEdge={setEdge} pixel={pixel} setPixel={setPixel} />}
      </FormRows>
      <DialogFoot onCancel={onClose} disabled={!isReady} onCommit={go}
        commit={isTurning ? tn(count, "turn {n} frame", "turn {n} frames") : tn(count, "flip {n} frame", "flip {n} frames")} />
    </Dialog>
  );
}
