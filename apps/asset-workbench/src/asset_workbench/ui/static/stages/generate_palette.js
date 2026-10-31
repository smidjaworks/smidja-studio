"use strict";

// "palette", a fold of the render step (canvas D3 A2). A palette is a list of colours that
// can go three places: in the words of every prompt, as a strip of swatches in the pipeline's own
// "palette" source picture, and as the colours every finished picture is snapped to. It is off until
// switched on, and while off it changes nothing about a render and shows nothing else.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Check, Switch } from "../ui/toggles.js";
import { ColorBox } from "../ui/color_box.js";
import { IconPlus, IconX } from "../ui/icons.js";
import { ImagePicker } from "../shared/imagepicker.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { plural } from "../lib/format.js";

export const MAX_COLOURS = 16;
export const PALETTE_OFF = { on: false, colors: [], prompt: true, picture: false, snap: false };
const HEX = /^#[0-9a-f]{6}$/i;

export const validPalette = (v) =>
  !!v && typeof v === "object" && typeof v.on === "boolean" && Array.isArray(v.colors) &&
  v.colors.length <= MAX_COLOURS && v.colors.every((c) => typeof c === "string" && HEX.test(c));

// A pipeline's source picture titled "palette" is the strip's place, not one to choose a picture for.
export const isPaletteSlot = (source) => /palette/i.test(source.label || "");

// What the render asks of the server: nothing while the palette is off or empty.
export function paletteBody(p, hasSlot) {
  if (!p.on || p.colors.length === 0) return null;
  return { colors: p.colors, prompt: p.prompt, picture: p.picture && hasSlot, snap: p.snap };
}

// Why a render cannot start for the palette, or null: a pipeline with a palette slot needs the strip.
export function paletteBlocker(p, hasSlot) {
  if (!hasSlot) return null;
  if (!p.on || p.colors.length === 0) return "this pipeline has a palette picture slot: turn the palette on and add colours";
  if (!p.picture) return "this pipeline has a palette picture slot: turn on 'send it as a picture'";
  return null;
}

// The palette fold's one line: "off", or how many colours and where they go. `changed` is whether
// a render comes out any different for it.
export function paletteSummary(p, hasSlot) {
  if (!p.on) return { summary: "off", changed: false };
  if (p.colors.length === 0) return { summary: "on · no colours yet", changed: false };
  const where = [p.prompt && "in the prompt", p.picture && hasSlot && "as a picture", p.snap && "snapped"].filter(Boolean);
  return {
    summary: plural(p.colors.length, "colour") + " · " + (where.length ? where.join(", ") : "going nowhere"),
    changed: where.length > 0,
  };
}

const NEW_COLOUR = "#808080";

// The palette fold's body: its switch, and while on its colours and where they go.
export function PalettePanel({ value, onChange, hasSlot, pictures }) {
  const showBanner = useBanner();
  const [choosing, setChoosing] = useState(false);
  const set = (change) => onChange({ ...value, ...change });

  const setColour = (at, hex) => set({ colors: value.colors.map((c, i) => (i === at ? hex : c)) });
  const addColour = () => set({ colors: [...value.colors, NEW_COLOUR].slice(0, MAX_COLOURS) });
  const removeColour = (at) => set({ colors: value.colors.filter((_, i) => i !== at) });
  const fromImage = (id) => {
    setChoosing(false);
    api.generate.paletteFrom(id, 5)
      .then((d) => set({ on: true, colors: d.colors }))
      .catch((e) => showBanner.error(e));
  };

  return html`<div class="palette-panel" role="group" aria-label="palette">
    <div class="palette-switch">
      <${Switch} label="use a palette" checked=${value.on} onChange=${(e) => set({ on: e.currentTarget.checked })} />
      <span class="hint">${value.on ? "its colours go where you choose below" : "off: renders ignore it completely"}</span>
    </div>
    ${value.on && html`
      <div class="palette-colours">
        ${value.colors.map((c, i) => html`<span class="palette-colour" key=${i}>
          <${ColorBox} label=${`colour ${i + 1}`} value=${c} onInput=${(e) => setColour(i, e.currentTarget.value)}
            palette=${() => value.colors} paletteLabel="in this palette" />
          <button type="button" class="palette-x" aria-label=${`remove colour ${i + 1}`} onClick=${() => removeColour(i)}>
            <${IconX} size="xs" /></button>
        </span>`)}
        <button type="button" class="palette-add" aria-label="add a colour" disabled=${value.colors.length >= MAX_COLOURS}
          onClick=${addColour}><${IconPlus} size="md" /></button>
        <span class="palette-tools">
          <button type="button" class="btn tonal small" disabled=${pictures.length === 0}
            title=${pictures.length === 0 ? "no pictures in this project yet" : "take the colours from a picture"}
            onClick=${() => setChoosing(true)}>from an image</button>
          ${value.colors.length > 0 && html`<span class="hint">${plural(value.colors.length, "colour")}</span>`}
        </span>
      </div>
      <div class="palette-how">
        <${Check} label="write it into the prompt" checked=${value.prompt}
          onChange=${(e) => set({ prompt: e.currentTarget.checked })} />
        <${Check} label=${html`send it as a picture${!hasSlot ? html` <span class="hint">(this pipeline has no picture titled “palette”)</span>` : ""}`}
          checked=${value.picture && hasSlot} disabled=${!hasSlot}
          onChange=${(e) => set({ picture: e.currentTarget.checked })} />
        <${Check} label="snap the results to the palette" checked=${value.snap}
          title="every pixel moves to its nearest palette colour; the render as it was is kept beside it"
          onChange=${(e) => set({ snap: e.currentTarget.checked })} />
      </div>`}
    ${choosing && html`<${ImagePicker} images=${pictures} title="take the colours from" current=${null}
      onPick=${fromImage} onClose=${() => setChoosing(false)} />`}
  </div>`;
}
