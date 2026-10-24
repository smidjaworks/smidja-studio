"use strict";

// One level, edited: its layers (the area's backgrounds, back to front), the sprites placed in it
// and its markers down the left; the level in the middle, with the camera's strip under it; what is
// selected on the right, or the level's own numbers when nothing is. Every change is saved a moment
// after it is made: the level through /levels/save, a layer's scroll and repeat as that background.
// A sprite is a slot of the catalog; "+ sprite" lists every slot that has a sheet.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { plural } from "../lib/format.js";
import { useAnswer, useDebounced } from "../lib/hooks.js";
import { useKeys } from "../lib/keys.js";
import { useBanner } from "../ui/banner.js";
import { KeyHints, NumberField, Segmented, SelectBox, Switch, TextField } from "../ui/components.js";
import { Drawer } from "../ui/drawer.js";
import { IconChevronLeft, IconPlus } from "../ui/icons.js";
import { Loading } from "../ui/empty.js";
import * as api from "../lib/api.js";
import { LevelCanvas, ScreenStrip } from "./level_canvas.js";

const NUMBERS = [
  ["w", "width", 16, 65536, 16], ["h", "height", 16, 65536, 16], ["view_w", "camera width", 16, 8192, 16],
  ["view_h", "camera height", 16, 8192, 16], ["tile", "tile", 4, 256, 1], ["actor_h", "a character stands", 4, 2048, 1],
];
const STATUS_WORDS = { approved: "approved", needs_review: "review", in_progress: "in progress", planned: "planned", missing: "missing" };
const slotLabel = (s) => `${s.owner} · ${s.animation}${s.direction ? ` · ${s.direction}` : ""}`;
const plain = (sprites) => sprites.map(({ slot, ...kept }) => kept);

// A number typed into a field, or null while it is not one yet.
const typed = (text) => (String(text).trim() === "" || Number.isNaN(Number(text)) ? null : Number(text));

function useFitZoom(ref, width) {
  const [fit, setFit] = useState(1);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return undefined;
    const watch = new ResizeObserver(() => setFit(Math.max(0.05, (el.clientWidth - 24) / width)));
    watch.observe(el);
    return () => watch.disconnect();
  }, [width]);
  return fit;
}

function Row({ on, label, detail, hidden, onToggle, onClick }) {
  return html`<div class=${"lv-row" + (on ? " on" : "")}>
    ${onToggle && html`<button type="button" class=${"lv-eye" + (hidden ? " off" : "")} aria-pressed=${!hidden}
      aria-label=${`${hidden ? "show" : "hide"} ${label}`} title=${hidden ? "show" : "hide"} onClick=${onToggle}></button>`}
    <button type="button" class="lv-row-name" onClick=${onClick}>${label}</button>
    ${detail && html`<span class="lv-row-detail">${detail}</span>`}
  </div>`;
}

function SlotDrawer({ slots, onPick, onClose }) {
  return html`<${Drawer} title="add a sprite" hint="every slot of the catalog that has a sheet; it stays a pointer to the slot"
    label="add a sprite" onClose=${onClose}>
    ${slots.length === 0
      ? html`<p class="hint">No slot has a sheet yet. A pack or animate save of a slot's frame set gives it one, or assign a
          library sheet to it in the catalog.</p>`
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

function SpriteInspector({ sprite, slot, slots, onChange, onRemove }) {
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

function MarkerInspector({ marker, onChange, onRemove }) {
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

function LayerInspector({ layer, onChange }) {
  return html`<div class="lv-inspect">
    <div class="lv-inspect-head"><b>${layer.name}</b>
      <span class="hint">${layer.type}${layer.variant ? ` · ${layer.variant}` : ""} · ${STATUS_WORDS[layer.status] || layer.status}</span></div>
    ${!layer.image && html`<p class="hint warn">No picture yet: link one to this background in catalog › Backgrounds.</p>`}
    ${layer.drawn && html`<${NumberField} label="scroll" unit="× camera" min=${0} max=${4} step=${0.05}
      value=${layer.scroll === null ? "" : String(layer.scroll)} placeholder=${String(layer.suggested)}
      onInput=${(e) => { const n = typed(e.currentTarget.value); if (n !== null || e.currentTarget.value === "") onChange({ scroll: n }); }} />
      <p class="hint">1 moves with the ground, 0 stays put; blank uses ${layer.suggested}, from its place in the stack.</p>
      <${Switch} label="repeat across" checked=${layer.tileable} onChange=${(e) => onChange({ tileable: e.currentTarget.checked })} />`}
  </div>`;
}

function LevelInspector({ level, onChange }) {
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

export function LevelEditor({ areaId, version, onBack }) {
  const showBanner = useBanner();
  const [data] = useAnswer(() => api.levels.level(areaId), [areaId, version], { onError: (e) => showBanner(e, true) });
  const [level, setLevel] = useState(null);
  const [layers, setLayers] = useState([]);
  const [selection, setSelection] = useState(null); // {kind: sprite|marker|layer, index | id}
  const [hidden, setHidden] = useState(() => new Set());
  const [cameraX, setCameraX] = useState(0);
  const [zoomMode, setZoomMode] = useState("fit");
  const [grid, setGrid] = useState(true);
  const [snap, setSnap] = useState(true);
  const [animate, setAnimate] = useState(true);
  const [adding, setAdding] = useState(false);
  const [saved, setSaved] = useState("saved");
  const viewRef = useRef(null);
  // The level as it is now, for a save after a drag (whose moves only set state).
  const latest = useRef(null);
  latest.current = level;

  useEffect(() => {
    if (!data) return;
    setLevel({ ...data.level, sprites: plain(data.level.sprites) });
    setLayers(data.layers);
  }, [data]);

  const slots = data ? data.slots : [];
  const known = new Map(slots.map((s) => [s.id, s]));
  for (const sprite of data ? data.level.sprites : []) if (sprite.slot && !known.has(sprite.slot.id)) known.set(sprite.slot.id, sprite.slot);
  const slotOf = (id) => (id ? known.get(id) || null : null);

  const fit = useFitZoom(viewRef, level ? level.w : 1);
  const zoom = zoomMode === "fit" ? fit : Number(zoomMode);

  const store = useDebounced((next) => {
    const { id, area_id, created, updated, tiles, ...rest } = next;
    api.levels.save({ area_id: areaId, ...rest })
      .then(() => setSaved("saved"))
      .catch((error) => { setSaved("not saved"); showBanner(error, true); });
  }, 500);
  const change = (patch) => {
    const next = { ...level, ...patch };
    setLevel(next);
    setSaved("saving…");
    store(next);
  };
  const storeLayer = useDebounced((id, patch) => {
    api.catalog.backgrounds.save({ id, ...patch }).catch((error) => showBanner(error, true));
  }, 400);
  const changeLayer = (id, patch) => {
    setLayers(layers.map((l) => (l.id === id ? { ...l, ...patch } : l)));
    storeLayer(id, patch);
  };

  const at = () => ({ x: Math.round(cameraX + level.view_w / 2), y: Math.max(0, level.h - level.tile * 2) });
  const addSprite = (slot) => {
    const sprites = [...level.sprites, { animation_id: slot.id, name: "", ...at(), scale: 1, flip: false }];
    change({ sprites });
    setSelection({ kind: "sprite", index: sprites.length - 1 });
    setAdding(false);
  };
  const addMarker = () => {
    const taken = new Set(level.markers.map((m) => m.name));
    const name = !taken.has("spawn") ? "spawn" : !taken.has("exit") ? "exit" : `marker ${level.markers.length + 1}`;
    const markers = [...level.markers, { name, ...at() }];
    change({ markers });
    setSelection({ kind: "marker", index: markers.length - 1 });
  };
  const listOf = (kind) => (kind === "sprite" ? "sprites" : "markers");
  const patchItem = (kind, index, patch) => {
    const key = listOf(kind);
    change({ [key]: level[key].map((item, i) => (i === index ? { ...item, ...patch } : item)) });
  };
  const removeItem = (kind, index) => {
    const key = listOf(kind);
    change({ [key]: level[key].filter((_, i) => i !== index) });
    setSelection(null);
  };
  const toggle = (key) => {
    const next = new Set(hidden);
    if (next.has(key)) next.delete(key); else next.add(key);
    setHidden(next);
  };

  useKeys((event, key) => {
    if (!level || adding) return false;
    if (key === "escape" && selection) { setSelection(null); return true; }
    const item = selection && selection.kind !== "layer" ? level[listOf(selection.kind)][selection.index] : null;
    if (!item) return false;
    if (key === "delete" || key === "backspace") { removeItem(selection.kind, selection.index); return true; }
    const step = event.shiftKey ? level.tile : 1;
    const moves = { arrowleft: [-step, 0], arrowright: [step, 0], arrowup: [0, -step], arrowdown: [0, step] };
    if (!moves[key]) return false;
    event.preventDefault();
    patchItem(selection.kind, selection.index, { x: Math.max(0, item.x + moves[key][0]), y: Math.max(0, item.y + moves[key][1]) });
    return true;
  }, { active: !!level });

  if (!data || !level) return html`<div class="stage"><${Loading} /></div>`;

  const selected = selection && selection.kind !== "layer" ? level[listOf(selection.kind)][selection.index] : null;
  const selectedLayer = selection?.kind === "layer" ? layers.find((l) => l.id === selection.id) : null;
  const screens = Math.ceil(level.w / level.view_w);
  return html`<div class="stage lv-editor">
    <div class="lv-head">
      <button type="button" class="btn text small" onClick=${onBack}><${IconChevronLeft} size=${14} /> levels</button>
      <h1 class="lv-title">${data.area.name}</h1>
      <span class="hint">${data.area.kind} · ${level.w} × ${level.h} · ${plural(screens, "screen")} · ${level.tile} px tiles</span>
      <span class=${"hint lv-saved" + (saved === "not saved" ? " warn" : "")} role="status">${saved}</span>
    </div>
    <div class="lv-body">
      <div class="lv-side" aria-label="what is in the level">
        <div class="lv-sec">
          <div class="lv-sec-head"><span class="cap">layers · ${layers.length}</span></div>
          ${layers.length === 0 && html`<p class="hint">No backgrounds yet: add them to this area in catalog › Backgrounds.</p>`}
          ${[...layers].reverse().map((l) => html`<${Row} key=${l.id} label=${l.name}
            on=${selection?.kind === "layer" && selection.id === l.id}
            detail=${!l.image ? "no picture" : l.drawn ? `${(l.scroll ?? l.suggested).toFixed(2)}` : l.type}
            hidden=${hidden.has(l.id)} onToggle=${l.drawn ? () => toggle(l.id) : null}
            onClick=${() => setSelection({ kind: "layer", id: l.id })} />`)}
        </div>
        <div class="lv-sec">
          <div class="lv-sec-head"><span class="cap">sprites · ${level.sprites.length}</span>
            <button type="button" class="btn text small" onClick=${() => setAdding(true)}><${IconPlus} size=${12} /> sprite</button></div>
          ${level.sprites.map((s, i) => {
            const slot = slotOf(s.animation_id);
            return html`<${Row} key=${i} label=${s.name || slot?.owner || "gone"} detail=${slot ? slot.animation : "slot gone"}
              on=${selection?.kind === "sprite" && selection.index === i} onClick=${() => setSelection({ kind: "sprite", index: i })} />`;
          })}
        </div>
        <div class="lv-sec">
          <div class="lv-sec-head"><span class="cap">markers · ${level.markers.length}</span>
            <button type="button" class="btn text small" onClick=${addMarker}><${IconPlus} size=${12} /> marker</button></div>
          ${level.markers.map((m, i) => html`<${Row} key=${i} label=${m.name} detail=${`${m.x}, ${m.y}`}
            on=${selection?.kind === "marker" && selection.index === i} onClick=${() => setSelection({ kind: "marker", index: i })} />`)}
        </div>
      </div>
      <div class="lv-main">
        <div class="lv-tools">
          <${Switch} label="grid" checked=${grid} onChange=${(e) => setGrid(e.currentTarget.checked)} />
          <${Switch} label="snap to tiles" checked=${snap} onChange=${(e) => setSnap(e.currentTarget.checked)} />
          <${Switch} label="animate" checked=${animate} onChange=${(e) => setAnimate(e.currentTarget.checked)} />
          <span class="grow"></span>
          <${Segmented} label="zoom" value=${zoomMode} options=${[["fit", "fit"], ["1", "1×"], ["2", "2×"], ["4", "4×"]]} onChange=${setZoomMode} />
        </div>
        <div class="lv-view" ref=${viewRef}>
          <${LevelCanvas} level=${level} layers=${layers} hidden=${hidden} slotOf=${slotOf} selection=${selection}
            onSelect=${setSelection} zoom=${zoom} cameraX=${cameraX} grid=${grid} snap=${snap} animate=${animate}
            onMove=${(kind, index, x, y) => {
              const key = listOf(kind);
              setLevel((now) => ({ ...now, [key]: now[key].map((item, i) => (i === index ? { ...item, x, y } : item)) }));
            }}
            onDone=${() => { setSaved("saving…"); store(latest.current); }} />
        </div>
        <div class="lv-strip-row">
          <span class="cap">camera</span>
          <${ScreenStrip} level=${level} layers=${layers} cameraX=${cameraX} onCamera=${setCameraX} />
          <span class="hint mono">${cameraX} px</span>
        </div>
        <${KeyHints} keys=${[["drag", "move"], ["← → ↑ ↓", "nudge, shift a tile"], ["del", "remove"], ["esc", "deselect"]]} />
      </div>
      <div class="lv-side right" aria-label="inspector">
        ${selection?.kind === "sprite" && selected
          ? html`<${SpriteInspector} sprite=${selected} slot=${slotOf(selected.animation_id)} slots=${slots}
              onChange=${(patch) => patchItem("sprite", selection.index, patch)} onRemove=${() => removeItem("sprite", selection.index)} />`
          : selection?.kind === "marker" && selected
          ? html`<${MarkerInspector} marker=${selected}
              onChange=${(patch) => patchItem("marker", selection.index, patch)} onRemove=${() => removeItem("marker", selection.index)} />`
          : selectedLayer
          ? html`<${LayerInspector} layer=${selectedLayer} onChange=${(patch) => changeLayer(selectedLayer.id, patch)} />`
          : html`<${LevelInspector} level=${level} onChange=${change} />`}
      </div>
    </div>
    ${adding && html`<${SlotDrawer} slots=${slots} onPick=${addSprite} onClose=${() => setAdding(false)} />`}
  </div>`;
}
