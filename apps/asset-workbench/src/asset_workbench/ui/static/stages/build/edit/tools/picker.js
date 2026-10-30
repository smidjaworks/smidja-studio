"use strict";

// The picker: a click takes the colour of the pixel as the frame shows it. The options bar
// offers the shades around the pointer, the commonest ten in the bar and every one in a tray.

import { useRef, useState } from "../../../../vendor/hooks.module.js";
import { html } from "../../../../lib/html.js";
import { Slider } from "../../components.js";
import { useAnchoredList } from "../../../../ui/anchored_list.js";
import { IconChevronDown, IconChevronUp, IconPipette } from "../../../../ui/icons.js";
import { Swatch } from "./options.js";

const IN_BAR = 10;

function ShadeChip({ shade, under, colour, onPick }) {
  return html`<button type="button" class=${"shade-chip" + (shade.hex === under ? " under" : "") + (shade.hex === colour ? " on" : "")}
    style=${{ background: shade.hex }} title=${`${shade.hex} · ${shade.n} px`} aria-label=${shade.hex}
    onClick=${() => onPick(shade.hex)}></button>`;
}

function ShadeTray({ trayRef, style, shades, colour, close, onPick }) {
  return html`<div class="dd-list shade-tray" ref=${trayRef} style=${{ ...style, maxWidth: "640px" }} tabindex="-1" role="dialog"
    aria-label="nearby shades">
    <div class="shade-head">
      <b>${shades.shades.length} shades within ${close}% of ${shades.under.slice(1)}</b>
      <span>lightest first</span>
    </div>
    <div class="shade-grid">
      ${shades.shades.map((s) => html`<div class="shade-cell" key=${s.hex}>
        <${ShadeChip} shade=${s} under=${shades.under} colour=${colour} onPick=${onPick} />
        <span class="shade-hex">${s.hex.slice(1)}</span>
      </div>`)}
    </div>
    <div class="shade-foot">click a shade to take it · esc closes</div>
  </div>`;
}

function PickerOptions({ settings, setSettings, palette, shades, sample }) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef(null);
  const moreRef = useRef(null);
  const trayRef = useRef(null);
  const style = useAnchoredList(moreRef, trayRef, open && !!shades);
  const found = shades ? shades.shades : [];
  const common = [...found].sort((a, b) => b.n - a.n).slice(0, IN_BAR);
  const more = found.length - common.length;
  const take = (colour) => { setSettings({ colour }); setOpen(false); };

  return html`<${Swatch} settings=${settings} setSettings=${setSettings} palette=${palette} sample=${sample} />
    <span class="shade-row" ref=${wrapRef}
      onKeyDown=${(e) => { if (e.key === "Escape" && open) { e.preventDefault(); e.stopPropagation(); setOpen(false); } }}
      onFocusOut=${(e) => { if (open && !(wrapRef.current && wrapRef.current.contains(e.relatedTarget))) setOpen(false); }}>
      <span class="option-label">nearby</span>
      ${shades
        ? html`${common.map((s) => html`<${ShadeChip} key=${s.hex} shade=${s} under=${shades.under} colour=${settings.colour} onPick=${take} />`)}
          ${more > 0 && html`<button type="button" ref=${moreRef} class=${"shade-more" + (open ? " open" : "")}
            aria-haspopup="dialog" aria-expanded=${open} onClick=${() => setOpen(!open)}>+${more} more ${open ? html`<${IconChevronUp} size="sm" />` : html`<${IconChevronDown} size="sm" />`}</button>`}`
        : html`<span class="option-hint">point at a pixel to see the shades around it</span>`}
      ${open && shades && html`<${ShadeTray} trayRef=${trayRef} style=${style} shades=${shades}
        colour=${settings.colour} close=${settings.pickerClose} onPick=${take} />`}
    </span>
    <span class="vsep"></span>
    <${Slider} layout="option" label="window" min="3" max="31" step="2" value=${settings.pickerWindow}
      onInput=${(e) => setSettings({ pickerWindow: Number(e.currentTarget.value) })} />
    <${Slider} layout="option" label="close" min="1" max="30" unit="%" value=${settings.pickerClose}
      onInput=${(e) => setSettings({ pickerClose: Number(e.currentTarget.value) })} />`;
}

export default {
  id: "picker", label: "picker", Icon: IconPipette,
  hint: "click a pixel to take its colour",
  cursor: "pixel",
  cursorSide: () => 1,
  Options: PickerOptions,
  down(ctx, event, p) {
    const at = ctx.view.colourAt(p);
    if (at && at.alpha) ctx.settings.set({ colour: at.hex });
  },
};
