"use strict";

// "Turn by…" and "on every frame…" (canvas 2026-10-30, 11B): the frame's and the filmstrip's menus
// ask here what a transform is and how it lands, in the shared dialog shell. Enter applies.

import { useState } from "../../../vendor/hooks.module.js";
import { html } from "../../../lib/html.js";
import { t, tn } from "../../../lib/i18n.js";
import { Dialog, DialogHeader } from "../../../ui/dialog.js";
import { number, NumberField } from "../../../ui/fields.js";
import { SPECS, turnBy } from "./model/transform.js";
import { Segmented } from "../../../ui/toggles.js";

// `count` is how many frames it lands on; `choose` asks which transform as well as the angle (on every
// frame); `edges` and `pixels` start as the tool's. `onApply(spec, {edges, pixels})`.
export function TurnDialog({ count, choose = false, edges, pixels, onApply, onClose }) {
  const [what, setWhat] = useState("turn");
  const [text, setText] = useState("90");
  const [edge, setEdge] = useState(edges);
  const [pixel, setPixel] = useState(pixels);
  const angle = number(text);
  const turning = what === "turn";
  const ready = !turning || (angle !== null && angle >= -360 && angle <= 360 && angle % 360 !== 0);
  const title = choose ? t("transform every frame") : t("turn by…");
  const go = () => {
    if (!ready) return;
    onApply(turning ? turnBy(angle) : SPECS[what], { edges: edge, pixels: pixel });
    onClose();
  };
  return html`<${Dialog} label=${title} className="turn-dialog" onClose=${onClose}>
    <${DialogHeader} title=${title} step=${tn(count, "{n} frame", "{n} frames")} onClose=${onClose} />
    <div class="dialog-body" onKeyDown=${(e) => { if (e.key === "Enter" && e.target.tagName === "INPUT") { e.preventDefault(); go(); } }}>
      ${choose && html`<${Segmented} label=${t("what")} value=${what} onChange=${setWhat}
        options=${[["flipX", t("flip across")], ["flipY", t("flip down")], ["turn", t("turn")]]} />`}
      ${turning && html`<${NumberField} label=${t("angle, clockwise")} value=${text} min="-360" max="360" step="1" unit="°"
        onInput=${(e) => setText(e.currentTarget.value)} />`}
      ${turning && html`<div class="knob"><span class="knob-label">${t("edges")}</span>
        <${Segmented} label=${t("edges")} value=${edge} onChange=${setEdge} options=${[["grow", t("grow canvas")], ["crop", t("crop")]]} /></div>`}
      ${turning && html`<div class="knob"><span class="knob-label">${t("pixels")}</span>
        <${Segmented} label=${t("pixels")} value=${pixel} onChange=${setPixel} options=${[["nearest", t("nearest")], ["smooth", t("smooth")]]} /></div>`}
      ${turning && edge === "grow" && html`<span class="hint">${t("a frame that grows grows every frame of the set with it, so they stay one size")}</span>`}
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn filled" disabled=${!ready} onClick=${go}>${turning ? t("turn") : t("flip")}</button>
    </div>
  <//>`;
}
