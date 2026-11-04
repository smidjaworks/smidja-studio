"use strict";

// The levels place: every area of the catalog drawn as a level, a card each (its layers stacked as a
// picture, its size, who stands in it), and "+ level", which makes a new area with its level and the
// backgrounds of a layer preset. A card opens the level's editor (?level=<area id>); its ⋯ menu opens
// or removes it (canvas 2026-10-24, 1A). A level is the catalog's area: its parallax layers are the
// same rows as catalog › Backgrounds, and removing the level removes the area and them.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { plural } from "../lib/format.js";
import { placeItem, setHashParams, useHashParam } from "../lib/route.js";
import { useBanner } from "../ui/banner.js";
import { SelectBox } from "../ui/select.js";
import { NumberField, TextField } from "../ui/fields.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { IconArrowRight, IconLevel, IconPlus } from "../ui/icons.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { EmptySlot, EmptyState, Loading } from "../ui/empty.js";
import { PageHead } from "../ui/page_head.js";
import { ItemMenu } from "../shared/item_menu.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { LevelEditor } from "./level_editor.js";

const AREA_KINDS = ["level", "biome", "screen"];

// The area's drawn layers stacked back to front, as the card's picture.
function Stack({ layers }) {
  const drawn = layers.filter((l) => l.drawn && l.image);
  if (drawn.length === 0) {
    const missing = layers.filter((l) => l.status === "missing").length;
    return html`<${EmptySlot} className="lv-card-pic" icon=${IconLevel}>${layers.length === 0 ? "no layers yet" : `${plural(missing, "layer")} to draw`}<//>`;
  }
  return html`<div class="lv-card-pic">
    ${drawn.map((l) => html`<span key=${l.name} class="lv-card-layer" style=${`background-image:url("${l.image}")`}></span>`)}
  </div>`;
}

function LevelCard({ card, onOpen, onRemove }) {
  const { area, level, layers, missing, who } = card;
  return html`<div class="lv-card">
    <button type="button" class="lv-card-open" onClick=${onOpen} aria-label=${`open ${area.name}`}>
    <${Stack} layers=${layers} />
    <span class="lv-card-body">
      <span class="lv-card-title"><b>${area.name}</b><span class="hint">${area.kind}</span></span>
      <span class="hint">${level ? `${level.w} × ${level.h} · ${level.tile} px tiles · ${Math.ceil(level.w / level.view_w)} screens` : "not drawn as a level yet"}</span>
      <span class="lv-chips">
        <span class="chip">${plural(layers.length, "layer")}</span>
        ${missing > 0 && html`<span class="chip warn">${missing} missing</span>`}
        ${who.map((w) => html`<span key=${w.name} class="chip">${w.name}${w.count > 1 ? ` ×${w.count}` : ""}</span>`)}
      </span>
    </span>
    </button>
    <span class="lv-card-menu"><${ItemMenu} label=${`more for ${area.name}`}
      items=${[{ id: "open", label: "open", icon: html`<${IconArrowRight} size="md" />`, onPick: onOpen }]} onRemove=${onRemove} /></span>
  </div>`;
}

// What goes with a level: the area, its backgrounds (the layers), and what was placed in it.
function goesWith({ layers, who, markers }) {
  const placed = who.reduce((sum, w) => sum + w.count, 0);
  return [["the level and its area in the catalog", 1], ["backgrounds (its layers)", layers.length],
    ["placed sprites", placed], ["markers", markers || 0]];
}

function NewLevel({ presets, onMade, onClose }) {
  const showBanner = useBanner();
  const [d, setD] = useState({ name: "", kind: "level", preset_id: presets[0]?.id || "", w: "1920", h: "360", tile: "16" });
  const [busy, setBusy] = useState(false);
  const make = () => {
    setBusy(true);
    api.levels.make({ name: d.name.trim(), kind: d.kind, preset_id: d.preset_id || null, w: Number(d.w), h: Number(d.h), tile: Number(d.tile) })
      .then((made) => onMade(made.area_id))
      .catch((error) => { setBusy(false); showBanner.error(error); });
  };
  const options = [{ value: "", label: "none" }, ...presets.map((p) => ({ value: p.id, label: p.name, detail: plural(p.layers, "layer") }))];
  return html`<${Dialog} label="new level" size="small" onClose=${onClose} locked=${busy}>
    <${DialogHeader} title="new level" step="an area of the catalog, drawn as a level" disabled=${busy} onClose=${onClose} />
    <div class="dialog-body lv-form">
      <${TextField} label="name" value=${d.name} placeholder="Whispering Woods 1-1" autoFocus=${true}
        onInput=${(e) => setD({ ...d, name: e.currentTarget.value })} onEnter=${() => d.name.trim() && make()} />
      <div class="lv-form-row">
        <div class="knob"><span class="knob-label">kind</span>
          <${SelectBox} label="kind" value=${d.kind} options=${AREA_KINDS} onChange=${(e) => setD({ ...d, kind: e.currentTarget.value })} /></div>
        <div class="knob"><span class="knob-label">layer preset</span>
          <${SelectBox} label="layer preset" value=${d.preset_id} options=${options} onChange=${(e) => setD({ ...d, preset_id: e.currentTarget.value })} /></div>
      </div>
      <div class="lv-form-row three">
        <${NumberField} label="width" unit="px" min=${16} max=${65536} step=${16} value=${d.w} onInput=${(e) => setD({ ...d, w: e.currentTarget.value })} />
        <${NumberField} label="height" unit="px" min=${16} max=${65536} step=${16} value=${d.h} onInput=${(e) => setD({ ...d, h: e.currentTarget.value })} />
        <${NumberField} label="tile" unit="px" min=${4} max=${256} value=${d.tile} onInput=${(e) => setD({ ...d, tile: e.currentTarget.value })} />
      </div>
      <p class="hint">Makes the area in the catalog, with one background to draw per layer of the preset (status missing).</p>
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${busy || !d.name.trim()} onClick=${make}>make the level</button>
    </div>
  <//>`;
}

export function LevelsPlace({ version, onChanged }) {
  const showBanner = useBanner();
  const open = useHashParam("level");
  const [making, setMaking] = useState(false);
  const [removing, setRemoving] = useState(null);
  const [data, , load] = useAnswer(() => (open ? null : api.levels.overview()), [version, open], { onError: (e) => showBanner.error(e) });
  const go = (areaId) => setHashParams({ level: areaId }, { push: true });

  if (open) return html`<${LevelEditor} key=${open} areaId=${open} version=${version} onChanged=${onChanged}
    onBack=${() => setHashParams({ level: null })} />`;

  const cards = data ? data.levels : [];
  return html`<div class="stage">
    <${PageHead} title="levels" place=${placeItem("levels")} count=${data !== null && plural(cards.length, "level")}
      hint="every area of the catalog, drawn as a level: its parallax, who stands where">
      <button type="button" class="btn filled small" disabled=${data === null} onClick=${() => setMaking(true)}><${IconPlus} size="md" /> level</button>
    <//>
    <div class="stage-body">
      ${data === null
        ? html`<${Loading}>reading the levels…<//>`
        : cards.length === 0
        ? html`<${EmptyState} icon=${IconLevel} title="no levels yet"
            action=${html`<button type="button" class="btn filled" onClick=${() => setMaking(true)}>make a level</button>`}>A level is
            an area of the catalog: its backgrounds are the parallax layers, and the sprites placed in it are the catalog's slots.<//>`
        : html`<div class="lv-cards">
            ${cards.map((card) => html`<${LevelCard} key=${card.area.id} card=${card} onOpen=${() => go(card.area.id)}
              onRemove=${() => setRemoving(card)} />`)}
          </div>`}
    </div>
    ${removing && html`<${RemoveDialog} what=${removing.area.name} kind="level" goes=${goesWith(removing)}
      stays="The pictures in assets stay, and so does a scene already exported to the Godot game."
      onConfirm=${() => api.catalog.areas.remove(removing.area.id)
        .then(() => { showBanner.done(`removed ${removing.area.name}`); load(); onChanged(); })
        .catch((e) => { showBanner.error(e); return false; })}
      onClose=${() => setRemoving(null)} />`}
    ${making && html`<${NewLevel} presets=${data.presets} onClose=${() => setMaking(false)}
      onMade=${(areaId) => { setMaking(false); onChanged(); go(areaId); }} />`}
  </div>`;
}
