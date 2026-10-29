"use strict";

// The level editor's right-hand side (level_editor.js): what is selected, inspected and changed
// there (a character's sprite, a marker, a prop, a background layer with its seam check, a tile
// layer, or the level's own numbers when nothing is), and the drawer that adds a character.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { plural } from "../lib/format.js";
import { useAnswer } from "../lib/hooks.js";
import { useBanner } from "../ui/banner.js";
import { Segmented, Switch } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { NumberField, TextField } from "../ui/fields.js";
import { Drawer } from "../ui/drawer.js";
import { EmptyState, GoTo, Loading } from "../ui/empty.js";
import * as api from "../lib/api.js";
import { COLLISIONS, TilePalette, seams, useTileset } from "./level_tiles.js";

const NUMBERS = [
  ["w", "width", 16, 65536, 16], ["h", "height", 16, 65536, 16], ["view_w", "camera width", 16, 8192, 16],
  ["view_h", "camera height", 16, 8192, 16], ["tile", "tile", 4, 256, 1], ["actor_h", "a character stands", 4, 2048, 1],
];
const STATUS_WORDS = { approved: "approved", needs_review: "review", in_progress: "in progress", planned: "planned", missing: "missing" };
const slotLabel = (s) => `${s.owner} · ${s.animation}${s.direction ? ` · ${s.direction}` : ""}`;
// A number typed into a field, or null while it is not one yet.
const typed = (text) => (String(text).trim() === "" || Number.isNaN(Number(text)) ? null : Number(text));

export function SlotDrawer({ slots, onPick, onClose }) {
  return html`<${Drawer} title="add a character or NPC" hint="every slot of the catalog that has a sheet; it stays a pointer to the slot"
    label="add a character" onClose=${onClose}>
    ${slots.length === 0
      ? html`<${EmptyState} inline needs title="needs a character with a sheet" action=${html`<${GoTo} href="#/catalog">catalog<//>`}>A
          pack or animate save of a slot's frame set gives it one, or assign a library sheet to it in the catalog.<//>`
      : html`<div class="lv-slots">${slots.map((s) => html`<button type="button" key=${s.id} class="lv-slot" onClick=${() => onPick(s)}>
          <span class="lv-slot-pic">${s.draw && html`<${SlotPicture} slot=${s} />`}</span>
          <span class="lv-slot-text"><b>${s.owner}</b><span class="hint">${s.animation}${s.direction ? ` · ${s.direction}` : ""}</span></span>
          <span class=${"chip" + (s.status === "approved" ? " ok" : " warn")}>${STATUS_WORDS[s.status] || s.status}</span>
        </button>`)}</div>`}
  <//>`;
}

// A slot's first frame, fitted into a 40 px square.
function SlotPicture({ slot }) {
  const draw = slot.draw;
  const f = draw.frames[0];
  const s = 40 / Math.max(f.w, f.h);
  return html`<span style=${`width:${f.w * s}px;height:${f.h * s}px;background-image:url("${draw.image}");` +
    `background-size:${draw.sheet_w * s}px ${draw.sheet_h * s}px;background-position:${-f.x * s}px ${-f.y * s}px`}></span>`;
}

export function SpriteInspector({ sprite, slot, slots, onChange, onRemove }) {
  const options = slots.map((s) => ({ value: s.id, label: slotLabel(s), detail: STATUS_WORDS[s.status] || s.status }));
  if (sprite.animation_id && !slots.some((s) => s.id === sprite.animation_id) && slot) options.unshift({ value: slot.id, label: slotLabel(slot), detail: "no sheet" });
  const num = (key) => (e) => { const n = typed(e.currentTarget.value); if (n !== null) onChange({ [key]: n }); };
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>${sprite.name || slot?.owner || "sprite"}</b>
      <span class="hint">${slot ? `${slot.owner_kind} · ${STATUS_WORDS[slot.status] || slot.status}` : "its slot is gone"}</span></div>
    <div class="knob"><span class="knob-label">slot</span>
      <${SelectBox} label="slot" value=${sprite.animation_id || ""} options=${options} placeholder="choose a slot…"
        onChange=${(e) => onChange({ animation_id: e.currentTarget.value || null })} /></div>
    <${TextField} label="name in the game" value=${sprite.name} placeholder=${slot?.owner || ""}
      onInput=${(e) => onChange({ name: e.currentTarget.value })} />
    <div class="lv-form-row">
      <${NumberField} label="x" unit="px" min=${0} value=${String(sprite.x)} onInput=${num("x")} />
      <${NumberField} label="y" unit="px" min=${0} value=${String(sprite.y)} onInput=${num("y")} />
    </div>
    <${NumberField} label="scale" min=${0.05} max=${20} step=${0.05} value=${String(sprite.scale)} onInput=${num("scale")} />
    <${Switch} label="flip" checked=${sprite.flip} onChange=${(e) => onChange({ flip: e.currentTarget.checked })} />
    ${slot && slot.status !== "approved" && html`<p class="hint warn">This slot is ${STATUS_WORDS[slot.status] || slot.status}: only approved slots go to the game.</p>`}
    ${slot && !slot.draw && html`<p class="hint warn">This slot has no sheet yet, so it is drawn as a box.</p>`}
    <button type="button" class="btn text danger" onClick=${onRemove}>remove from the level</button>
  </div>`;
}

export function MarkerInspector({ marker, onChange, onRemove }) {
  const num = (key) => (e) => { const n = typed(e.currentTarget.value); if (n !== null) onChange({ [key]: n }); };
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>${marker.name}</b><span class="hint">a marker: a point the game looks up by name</span></div>
    <${TextField} label="name" value=${marker.name} onInput=${(e) => onChange({ name: e.currentTarget.value })} />
    <div class="lv-form-row">
      <${NumberField} label="x" unit="px" min=${0} value=${String(marker.x)} onInput=${num("x")} />
      <${NumberField} label="y" unit="px" min=${0} value=${String(marker.y)} onInput=${num("y")} />
    </div>
    <button type="button" class="btn text danger" onClick=${onRemove}>remove the marker</button>
  </div>`;
}

export function PropInspector({ prop, onChange, onReplace, onRemove }) {
  const num = (key) => (e) => { const n = typed(e.currentTarget.value); if (n !== null) onChange({ [key]: n }); };
  const draw = prop.draw;
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>${prop.name || "prop"}</b>
      <span class="hint">${draw ? `a prop · ${draw.w} × ${draw.h} picture` : "its picture is gone"}</span></div>
    <div class="lv-prop-pic">
      <span class=${"lv-thumb" + (draw ? "" : " none")} style=${draw ? `background-image:url("${draw.image}")` : ""} aria-hidden="true"></span>
      <button type="button" class="btn tonal small" onClick=${onReplace}>${draw ? "replace the picture…" : "choose a picture…"}</button>
    </div>
    <${TextField} label="name in the game" value=${prop.name} placeholder="prop"
      onInput=${(e) => onChange({ name: e.currentTarget.value })} />
    <div class="lv-form-row">
      <${NumberField} label="x" unit="px" min=${0} value=${String(prop.x)} onInput=${num("x")} />
      <${NumberField} label="y" unit="px" min=${0} value=${String(prop.y)} onInput=${num("y")} />
    </div>
    <${NumberField} label="scale" min=${0.01} max=${20} step=${0.05} value=${String(prop.scale)}
      onInput=${(e) => { const n = typed(e.currentTarget.value); if (n !== null && n >= 0.01 && n <= 20) onChange({ scale: n }); }} />
    <${Switch} label="flip" checked=${prop.flip} onChange=${(e) => onChange({ flip: e.currentTarget.checked })} />
    <div class="knob"><span class="knob-label">drawn</span>
      <${Segmented} label="drawn" value=${prop.front ? "front" : "behind"} options=${[["behind", "behind the characters"], ["front", "in front"]]}
        onChange=${(v) => onChange({ front: v === "front" })} /></div>
    <${Switch} label="solid: stood on" checked=${prop.solid} onChange=${(e) => onChange({ solid: e.currentTarget.checked })} />
    <p class="hint">In Godot a Sprite2D${prop.solid ? ", inside a StaticBody2D with a box round the picture" : ""}. Its point is the
      bottom middle.</p>
    <button type="button" class="btn text danger" onClick=${onRemove}>remove from the level</button>
  </div>`;
}

// Whether a repeating layer's right edge runs into its left, and mending it when it does not.
function SeamCheck({ layer, onMended }) {
  const showBanner = useBanner();
  const [strip, setStrip] = useState(64);
  const [busy, setBusy] = useState(false);
  const [seam] = useAnswer(() => api.levels.seam(layer.id), [layer.id, layer.image], { onError: (e) => showBanner.error(e) });
  const mend = () => {
    setBusy(true);
    api.levels.mend({ background_id: layer.id, strip })
      .then((answer) => { showBanner(answer.seam.wraps ? "mended: the edges now meet" : "mended, but the edges still differ"); onMended(answer.entry_id); })
      .catch((e) => showBanner.error(e))
      .finally(() => setBusy(false));
  };
  return html`<div class="lv-seam">
    <span class="cap">wraps?</span>
    ${!seam ? html`<${Loading} inline>measuring the edges…<//>` : html`
      <div class="lv-seam-edges" aria-label="the right edge beside the left">
        <span style=${`background-image:url(${layer.image});background-position:right center`}></span>
        <i class=${seam.wraps ? "" : "warn"}></i>
        <span style=${`background-image:url(${layer.image});background-position:left center`}></span>
      </div>
      <span class=${"hint" + (seam.wraps ? "" : " warn")} role="status">${seam.wraps
        ? `The edges meet (ΔE ${seam.delta} down the seam).`
        : `The right edge doesn't meet the left: ΔE ${seam.delta} down the seam.`}</span>
      ${!seam.wraps && html`<${NumberField} label="strip" unit="px" min=${4} max=${1024} step=${4} value=${String(strip)}
          onInput=${(e) => { const n = Number(e.currentTarget.value); if (n >= 4 && n <= 1024) setStrip(Math.round(n)); }} />
        <button type="button" class="btn tonal small" disabled=${busy} onClick=${mend}>${busy ? "mending…" : "mend the seam"}</button>
        <p class="hint">Blends ${strip} px at each edge into the picture's middle, so the edges meet. Makes a new picture; the old one
          stays in the library.</p>`}`}
  </div>`;
}

export function LayerInspector({ layer, onChange, onFront, onPicture, onMended }) {
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>${layer.name}</b>
      <span class="hint">${layer.type}${layer.variant ? ` · ${layer.variant}` : ""} · ${STATUS_WORDS[layer.status] || layer.status}</span></div>
    ${!layer.image && html`<${EmptyState} inline needs title="needs a picture">Choose one below, link one to this background in
      the catalog, or split one.<//>`}
    <div class="lv-prop-pic">
      ${layer.image && html`<span class="lv-thumb" style=${`background-image:url("${layer.image}")`} aria-hidden="true"></span>`}
      <button type="button" class="btn tonal small" onClick=${onPicture}>${layer.image ? "replace the picture…" : "choose a picture…"}</button>
    </div>
    ${layer.drawn && html`<${Switch} label="in front of the characters" checked=${layer.front} onChange=${(e) => onFront(e.currentTarget.checked)} />`}
    ${layer.drawn && html`<${NumberField} label="scroll" unit="× camera" min=${0} max=${4} step=${0.05}
      value=${layer.scroll === null ? "" : String(layer.scroll)} placeholder=${String(layer.suggested)}
      onInput=${(e) => { const n = typed(e.currentTarget.value); if (n !== null || e.currentTarget.value === "") onChange({ scroll: n }); }} />
      <p class="hint">1 moves with the ground, 0 stays put; blank uses ${layer.suggested}, from its place in the stack.</p>
      <${Switch} label="repeat across" checked=${layer.tileable} onChange=${(e) => onChange({ tileable: e.currentTarget.checked })} />`}
    ${layer.drawn && layer.image && layer.tileable && html`<${SeamCheck} layer=${layer} onMended=${onMended} />`}
  </div>`;
}

export function TileInspector({ layer, level, tilesets, stamp, marking, onStamp, onMarking, onChange, onRemove }) {
  const tileset = tilesets.find((l) => l.id === layer.tileset_id) || null;
  const set = useTileset(tileset?.image, layer.src);
  const found = seams(layer.cells, set).length;
  const toggleSolid = ([tx, ty]) => {
    const has = layer.solid.some((t) => t[0] === tx && t[1] === ty);
    onChange({ solid: has ? layer.solid.filter((t) => t[0] !== tx || t[1] !== ty) : [...layer.solid, [tx, ty]] });
  };
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>${layer.name}</b>
      <span class="hint">a tile layer · ${plural(layer.cells.length, "cell")}${set ? ` · ${set.columns * set.rows} tiles` : ""}</span></div>
    <${TextField} label="name" value=${layer.name} onInput=${(e) => onChange({ name: e.currentTarget.value })} />
    <div class="knob"><span class="knob-label">tileset</span>
      <${SelectBox} label="tileset" value=${layer.tileset_id || ""} placeholder="choose a tileset…"
        options=${tilesets.map((l) => ({ value: l.id, label: l.name, detail: l.image ? "" : "no picture" }))}
        onChange=${(e) => onChange({ tileset_id: e.currentTarget.value || null })} /></div>
    ${tilesets.length === 0 && html`<p class="hint warn">This area has no tileset yet: add a background of type tileset to it in catalog ›
      Backgrounds, and link its picture.</p>`}
    ${tileset && !tileset.image && html`<p class="hint warn">${tileset.name} has no picture yet: link one in catalog › Backgrounds.</p>`}
    <${NumberField} label="a tile in the tileset" unit="px" min=${1} max=${1024} value=${String(layer.src)}
      onInput=${(e) => { const n = typed(e.currentTarget.value); if (n !== null && n >= 1 && n <= 1024) onChange({ src: Math.round(n) }); }} />
    ${set && html`<${TilePalette} set=${set} stamp=${stamp} solid=${layer.solid} marking=${marking} onStamp=${onStamp} onSolid=${toggleSolid} />
      <p class="hint">${marking ? "Click a tile to make it solid or not." : "Click a tile to paint with it; drag for a block. Alt-click the level picks one up."}</p>`}
    <${Switch} label="mark solid tiles" checked=${marking} onChange=${(e) => onMarking(e.currentTarget.checked)} />
    <div class="knob"><span class="knob-label">collision</span>
      <${Segmented} label="collision" value=${layer.collision} options=${COLLISIONS} onChange=${(collision) => onChange({ collision })} /></div>
    <p class="hint">${layer.collision === "one_way" ? "Solid tiles are stood on from above and jumped through from below."
      : layer.collision === "solid" ? `${plural(layer.solid.length, "solid tile")}: walls and floors in the game.` : "Nothing in this layer stops a character."}</p>
    ${set?.pixels && html`<p class=${"hint" + (found ? " warn" : "")}>${found
      ? `${plural(found, "edge")} where two tiles don't meet, outlined amber.`
      : "Every painted edge meets its neighbour."}</p>`}
    <button type="button" class="btn text danger" onClick=${onRemove}>remove the tile layer</button>
  </div>`;
}

export function LevelInspector({ level, onChange }) {
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>the level</b><span class="hint">in game pixels</span></div>
    <div class="lv-form-row">
      ${NUMBERS.map(([key, label, min, max, step]) => html`<${NumberField} key=${key} label=${label} unit="px" min=${min} max=${max} step=${step}
        value=${String(level[key])} onInput=${(e) => { const n = typed(e.currentTarget.value); if (n !== null && n >= min && n <= max) onChange({ [key]: Math.round(n) }); }} />`)}
    </div>
    <p class="hint">A character's standing height (catalog › characters) is drawn ${level.actor_h} px tall here; a sprite's scale
      multiplies it.</p>
  </div>`;
}
