"use strict";

// "palette" in the How card: a button that opens a small panel. A palette is a list of colours that
// can go three places: in the words of every prompt, as a strip of swatches in the pipeline's own
// "palette" source picture, and as the colours every finished picture is snapped to. It is off until
// switched on, and while off it changes nothing about a render and shows nothing else.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Check, Switch } from "../ui/toggles.js";
import { useAnchoredList } from "../ui/anchored_list.js";
import { ColorBox } from "../ui/color_box.js";
import { IconChevronDown, IconPlus, IconX } from "../ui/icons.js";
import { ImagePicker } from "../shared/imagepicker.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { useKeys } from "../lib/keys.js";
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

const NEW_COLOUR = "#808080";

export function PaletteButton({ value, onChange, hasSlot, pictures }) {
  const showBanner = useBanner();
  const [open, setOpen] = useState(false);
  const [choosing, setChoosing] = useState(false);
  const wrapRef = useRef(null);
  const boxRef = useRef(null);
  const popRef = useRef(null);
  const style = useAnchoredList(boxRef, popRef, open);
  const set = (change) => onChange({ ...value, ...change });

  // Closed by a click anywhere outside, or Escape; one inside it (the colour picker's own panel too) is not.
  useEffect(() => {
    if (!open) return;
    const away = (e) => { if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false); };
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, [open]);
  useKeys((e, key) => {
    if (key !== "escape") return false;
    setOpen(false);
    boxRef.current && boxRef.current.focus();
    return true;
  }, { active: open && !choosing, typing: "escape" });

  const setColour = (at, hex) => set({ colors: value.colors.map((c, i) => (i === at ? hex : c)) });
  const addColour = () => set({ colors: [...value.colors, NEW_COLOUR].slice(0, MAX_COLOURS) });
  const removeColour = (at) => set({ colors: value.colors.filter((_, i) => i !== at) });
  const fromImage = (id) => {
    setChoosing(false);
    api.generate.paletteFrom(id, 5)
      .then((d) => set({ on: true, colors: d.colors }))
      .catch((e) => showBanner.error(e));
  };

  const live = value.on && value.colors.length > 0;
  return html`<div class="palette" ref=${wrapRef}>
    <button type="button" ref=${boxRef} class=${"palette-btn" + (open ? " open" : "")}
      aria-haspopup="dialog" aria-expanded=${open} onClick=${() => setOpen(!open)}>
      <span class="palette-btn-label">palette</span>
      ${live
        ? html`<span class="palette-dots" aria-label=${`${value.colors.length} colours`}>
            ${value.colors.slice(0, 6).map((c, i) => html`<i key=${i} style=${{ background: c }}></i>`)}</span>`
        : html`<span class="palette-off">off</span>`}
      <span class="palette-caret" aria-hidden="true"><${IconChevronDown} size="sm" /></span>
    </button>
    ${open && html`<div class="dd-list palette-pop" ref=${popRef} style=${style} role="dialog" aria-label="palette">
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
        </div>
        <div class="palette-tools">
          <button type="button" class="btn tonal small" disabled=${pictures.length === 0}
            title=${pictures.length === 0 ? "no pictures in this project yet" : "take the colours from a picture"}
            onClick=${() => setChoosing(true)}>from an image</button>
          ${value.colors.length > 0 && html`<span class="hint">${plural(value.colors.length, "colour")}</span>`}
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
    </div>`}
    ${choosing && html`<${ImagePicker} images=${pictures} title="take the colours from" current=${null}
      onPick=${fromImage} onClose=${() => setChoosing(false)} />`}
  </div>`;
}
