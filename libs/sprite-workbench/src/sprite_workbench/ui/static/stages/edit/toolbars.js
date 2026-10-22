"use strict";

// The two bars around the canvas: the options bar along the top, which
// follows the tool in hand, and the tool rail down the left. Both are
// props-only; index.js owns the settings they show.

import { html } from "../../html.js";
import { Check, OptionSlider } from "../../components.js";
import { IconRedo, IconUndo } from "../../icons.js";
import { APPLY, PLACES, SHAPES } from "./anchors.js";
import { Pills } from "./pills.js";
import { BRUSH_LIKE, TOOLS } from "./tools.js";

const PENCIL_SIZES = [[1, "1 px"], [2, "2"], [3, "3"], [4, "4"]];
const PENCIL_MODES = [["draw", "draw"], ["erase", "erase"]];

// `tool` is the record of the tool in effect -- the hand while space is
// held, the restore brush while alt is -- not just the one selected.
export function OptionsBar({ tool, settings, setSettings, canUndo, canRedo, onUndo, onRedo, checkedCount = 0 }) {
  const brushLike = BRUSH_LIKE.has(tool.id);
  return html`<div class="edit-options">
    <span class="tool-name">
      <span class="tool-glyph"><${tool.Icon} size=${13} /></span>
      ${tool.label}
    </span>
    <span class="vsep"></span>
    ${brushLike &&
    html`<${OptionSlider} label="size" min="1" max="200" value=${settings.size}
        onInput=${(e) => setSettings({ size: Number(e.currentTarget.value) })} />
      <${OptionSlider} label="hardness" min="0" max="100" value=${settings.hardness} unit="%"
        onInput=${(e) => setSettings({ hardness: Number(e.currentTarget.value) })} />
      <${OptionSlider} label="opacity" min="1" max="100" value=${settings.opacity} unit="%"
        onInput=${(e) => setSettings({ opacity: Number(e.currentTarget.value) })} />
      ${tool.id === "colour" &&
      html`<label class="option">colour
        <input type="color" class="swatch" value=${settings.colour}
               onInput=${(e) => setSettings({ colour: e.currentTarget.value })} />
      </label>`}
      <span class="vsep"></span>
      <${Check} label="pen pressure" checked=${settings.pressure}
        onChange=${(e) => setSettings({ pressure: e.currentTarget.checked })} />`}
    ${tool.id === "pencil" &&
    html`<span class="option-label">size</span>
      <${Pills} value=${settings.pixelSize} options=${PENCIL_SIZES}
        onPick=${(pixelSize) => setSettings({ pixelSize })} />
      <label class="option">colour
        <input type="color" class="swatch" value=${settings.colour}
               onInput=${(e) => setSettings({ colour: e.currentTarget.value })} />
      </label>
      <span class="vsep"></span>
      <${Pills} value=${settings.pencilMode} options=${PENCIL_MODES}
        onPick=${(pencilMode) => setSettings({ pencilMode })} />
      <span class="option-hint">${tool.hint}</span>`}
    ${tool.id === "picker" &&
    html`<label class="option">colour
        <input type="color" class="swatch" value=${settings.colour}
               onInput=${(e) => setSettings({ colour: e.currentTarget.value })} />
      </label>
      <span class="option-hint">${tool.hint}</span>`}
    ${tool.id === "wand" &&
    html`<${OptionSlider} label="tolerance" min="0" max="100" value=${settings.tolerance}
        onInput=${(e) => setSettings({ tolerance: Number(e.currentTarget.value) })} />
      <${Check} label="contiguous" checked=${settings.contiguous}
        onChange=${(e) => setSettings({ contiguous: e.currentTarget.checked })} />`}
    ${tool.id === "anchors" &&
    html`<span class="option-label">place</span>
      <${Pills} value=${settings.anchors.place}
        options=${PLACES} onPick=${(place) => setSettings({ anchors: { place } })} />
      <span class="option-label" title="the shape of a hurtbox or hitbox">shape</span>
      <${Pills} value=${settings.anchors.shape} options=${SHAPES}
        onPick=${(shape) => {
          // A shape is for a box: choosing one from pivot or point moves to the hurtbox.
          const box = settings.anchors.place === "hurtbox" || settings.anchors.place === "hitbox";
          setSettings({ anchors: box ? { shape } : { shape, place: "hurtbox" } });
        }} />
      <span class="option-label">apply to</span>
      <${Pills} value=${settings.anchors.apply}
        options=${APPLY.map(([key, text]) => [key, key === "checked" ? `checked · ${checkedCount}` : text])}
        onPick=${(apply) => setSettings({ anchors: { apply } })} />
      <${Check} label="pivot follows foot line" checked=${settings.anchors.follow}
        onChange=${(e) => setSettings({ anchors: { follow: e.currentTarget.checked } })} />`}
    ${tool.id === "hand" && html`<span class="option-hint">${tool.hint}</span>`}
    <span class="grow"></span>
    <button class="square-btn" title="undo (ctrl+z)" disabled=${!canUndo} onClick=${onUndo}>
      <${IconUndo} size=${14} />
    </button>
    <button class="square-btn" title="redo (ctrl+shift+z)" disabled=${!canRedo} onClick=${onRedo}>
      <${IconRedo} size=${14} />
    </button>
  </div>`;
}

export function ToolRail({ current, onPick }) {
  return html`<div class="tool-rail">
    ${TOOLS.map(
      (t, i) => html`${(i === 1 || t.id === "pencil" || t.id === "anchors") && html`<span class="rail-sep"></span>`}
        <button
          key=${t.id}
          class=${"tool" + (t.id === current ? " on" : "")}
          title=${t.label + " (" + t.key + ")"}
          onClick=${() => onPick(t.id)}
        >
          <${t.Icon} size=${16} />
          <span class="tool-key">${t.key}</span>
        </button>`
    )}
  </div>`;
}
