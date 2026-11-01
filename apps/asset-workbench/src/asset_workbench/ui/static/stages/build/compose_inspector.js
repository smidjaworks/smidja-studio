"use strict";

// Compose's inspector: the selected layer's set, the point it rides, its place on the frame in
// view and how its own frames line up with the base's. Each change comes up as a patch of the
// layer, or as a key on the frames the scope reaches (see compose_model.js).

import { html } from "../../lib/html.js";
import { Pills } from "./edit/pills.js";
import { FrameStrip } from "./compose_strip.js";
import { framesOf, isShadow, nameOf, sourceLabel } from "./compose_model.js";
import { NumberField } from "../../ui/fields.js";
import { Select } from "../../ui/select.js";
import { Switch } from "../../ui/toggles.js";

const MODES = [["time", "own timing"], ["fit", "fit"], ["runs", "runs"], ["once", "once"], ["pin", "pin"]];
const SCOPES = [["this", "this frame"], ["from", "from here"], ["all", "all frames"]];
const MISSING = [["hold", "stay"], ["interpolate", "work out"], ["hide", "hide"]];
const BLENDS = [["normal", "normal"], ["add", "add"], ["multiply", "multiply"]];
const BLEND_HINT = {
  normal: "it covers what is under it",
  add: "its light is added to what is under it: a glow, a spark, fire",
  multiply: "it darkens what is under it: a shade, a stain",
};
const MODE_HINT = {
  time: "it plays at its own milliseconds against the base's (a sheet animation's; others run a frame a position)",
  fit: "its frames are spread over the base's",
  runs: "it cycles on its own; the file is as long as it takes to line up again",
  once: "it plays once from a position, then rests",
  pin: "each position names the frame it shows",
};

const number = (value) => (value === "" || Number.isNaN(Number(value)) ? null : Number(value));

export function Inspector({
  layer, data, sheet, row, position, scope, onScope, onPatch, onKey, onClearKey, onRemove, shown, onPin,
  onWindow, onReplace, onDuplicate,
}) {
  const set = data.sets.find((entry) => entry.name === layer.set);
  const sets = data.sets.map((entry) => [entry.name, sourceLabel(entry.name, sheet)]);
  const field = (name, value) => html`<${NumberField} label=${name === "rot" ? "turn" : name}
    title=${name === "rot" ? "degrees, clockwise, about its grip" : `pixels from the point, ${name === "dx" ? "right" : "down"}`}
    step=${name === "rot" ? 5 : 1} value=${value}
    onInput=${(e) => { const n = number(e.currentTarget.value); if (n !== null) onKey({ [name]: n }); }} />`;
  const keyed = !!row && row.keyed;
  const here = row ? { dx: Math.round(row.x + row.grip[0] - row.hand[0]), dy: Math.round(row.y + row.grip[1] - row.hand[1]), rot: Math.round(row.rot) } : { dx: 0, dy: 0, rot: 0 };
  const shadow = isShadow(layer);
  // How it is laid on what is under it; its opacity is keyed like its place, by the scope.
  const look = html`<div class="ci-sec"><b>look</b><span class="count">${row ? `${Math.round(row.opacity ?? 100)}% · ${layer.blend || "normal"}` : ""}</span></div>
    ${!shadow && html`<${Pills} label="blend" value=${layer.blend || "normal"} options=${BLENDS} onPick=${(blend) => onPatch({ blend })} />
    <span class="ci-hint">${BLEND_HINT[layer.blend || "normal"]}</span>`}
    <div class="ci-fields">
      <${NumberField} label="opacity %" title="how much of it shows, on the frames the scope reaches" min="0" max="100" step="5"
        value=${row ? Math.round(row.opacity ?? 100) : layer.opacity ?? 100}
        onInput=${(e) => { const n = number(e.currentTarget.value); if (n !== null) onKey({ opacity: Math.max(0, Math.min(100, n)) }); }} />
    </div>`;

  if (shadow) {
    return html`<div class="ci">
      <div class="ci-head">
        <b>${nameOf(layer)}</b>
        <span class="ci-actions"><button class="btn text small" onClick=${onRemove}>remove</button></span>
      </div>
      <div class="ci-sec"><b>shadow</b><span class="count">under the base's pivot</span></div>
      <div class="ci-fields">
        <${NumberField} label="size %" title="its width against what the base draws" min="10" max="400" step="5" value=${layer.size}
          onInput=${(e) => { const n = number(e.currentTarget.value); if (n) onPatch({ size: Math.max(10, Math.min(400, n)) }); }} />
        <${NumberField} label="softness px" title="how far its edge is blurred" min="0" max="64" value=${layer.softness}
          onInput=${(e) => { const n = number(e.currentTarget.value); if (n !== null) onPatch({ softness: Math.max(0, Math.min(64, n)) }); }} />
      </div>
      <${Switch} label="shrink as the pivot rises" checked=${layer.shrink} onChange=${(e) => onPatch({ shrink: e.currentTarget.checked })} />
      <span class="ci-hint">it stays on the ground line of the lowest frame; a jump makes it smaller</span>
      ${look}
      <div class="ci-sec"><b>place</b><span class="count">${keyed ? "moved on this frame" : "under the feet"}</span></div>
      <div class="ci-fields">${field("dx", here.dx)}${field("dy", here.dy)}</div>
      <${Pills} label="apply to" value=${scope} options=${SCOPES} onPick=${onScope} />
      <div class="ci-fields">
        <button class="btn tonal small" disabled=${!keyed} onClick=${onClearKey}>back under the feet</button>
      </div>
    </div>`;
  }

  return html`<div class="ci">
    <div class="ci-head">
      <b>${nameOf(layer)}</b>
      <span class="ci-actions">
        <button class="btn text small" title="a copy with the same keys" onClick=${onDuplicate}>duplicate</button>
        <button class="btn text small" title="pick other pictures; its point and keys stay" onClick=${onReplace}>replace</button>
        <button class="btn text small" onClick=${onRemove}>remove</button>
      </span>
    </div>
    <${Select} label="its set" value=${layer.set} options=${sets}
      onChange=${(e) => onPatch({ set: e.currentTarget.value, start: 0, pin: {}, use: undefined })} />

    <div class="ci-sec"><b>attach</b><span class=${"count" + (row && row.missing ? " warn" : "")}>
      ${data.base.points.includes(layer.to) ? "" : `the base has no ${layer.to} point`}</span></div>
    <${Select} label="to point" title="a point placed on the base in edit's anchors tool"
      value=${layer.to} options=${data.base.points.length ? data.base.points : [layer.to]}
      onChange=${(e) => onPatch({ to: e.currentTarget.value })} />
    <${Select} label="its grip" title="the pivot of its frames, or a point of its own"
      value=${layer.grip} options=${["pivot", ...((set && set.points) || [])]}
      onChange=${(e) => onPatch({ grip: e.currentTarget.value })} />
    <${Pills} label="no point" value=${layer.missing} options=${MISSING} onPick=${(missing) => onPatch({ missing })} />

    <div class="ci-sec"><b>place</b><span class="count">${keyed ? "moved on this frame" : "follows the hand"}</span></div>
    <div class="ci-fields">${field("dx", here.dx)}${field("dy", here.dy)}${field("rot", here.rot)}</div>
    <${Pills} label="apply to" value=${scope} options=${SCOPES} onPick=${onScope} />
    <${Pills} label="order" value=${row ? row.z : layer.order}
      options=${[["front", "in front"], ["behind", "behind"]]} onPick=${(z) => onKey({ z })} />
    <div class="ci-fields">
      <${Switch} label="flip" checked=${layer.flip} onChange=${(e) => onPatch({ flip: e.currentTarget.checked })} />
      <button class="btn tonal small" disabled=${!keyed} onClick=${onClearKey}>follow the hand</button>
    </div>
    <${Pills} label="between keys" value=${layer.between}
      options=${[["hold", "hold"], ["linear", "linear"], ["ease", "ease"]]} onPick=${(between) => onPatch({ between })} />

    ${look}

    <div class="ci-sec"><b>its timing</b><span class="count">${set ? `${framesOf(layer, set)} of ${set.count} frames` : ""}</span></div>
    ${set && set.count > 1 && html`<${FrameStrip} set=${set.name} count=${set.count}
      range=${layer.use || [0, set.count - 1]} onRange=${onWindow} />`}
    <${Pills} label="mode" value=${layer.mode} options=${MODES} onPick=${(mode) => onPatch({ mode })} />
    <span class="ci-hint">${MODE_HINT[layer.mode]}</span>
    ${(layer.mode === "runs" || layer.mode === "time") && html`<div class="ci-fields">
      <${NumberField} label="speed" min="0.1" step="0.5" value=${layer.speed}
        onInput=${(e) => { const n = number(e.currentTarget.value); if (n) onPatch({ speed: n }); }} />
      <${NumberField} label="starts at" min="0" value=${layer.start}
        onInput=${(e) => { const n = number(e.currentTarget.value); if (n !== null) onPatch({ start: n }); }} />
    </div>`}
    ${layer.mode === "once" && html`<div class="ci-fields">
      <${NumberField} label="from position" min="0" value=${layer.at}
        onInput=${(e) => { const n = number(e.currentTarget.value); if (n !== null) onPatch({ at: n }); }} />
      <${Select} label="before" value=${layer.before} options=${["first", "hidden"]}
        onChange=${(e) => onPatch({ before: e.currentTarget.value })} />
      <${Select} label="after" value=${layer.after} options=${["last", "first", "hidden"]}
        onChange=${(e) => onPatch({ after: e.currentTarget.value })} />
    </div>`}
    ${layer.mode === "pin" && html`<${Select} label=${`position ${position} shows`} value=${shown}
      options=${["hidden", ...Array.from({ length: framesOf(layer, set) }, (_, n) => String(n))]}
      onChange=${(e) => onPin(e.currentTarget.value)} />`}
  </div>`;
}
